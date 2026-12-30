"""Project workspace, single-writer lock, undo history and provenance log."""
from __future__ import annotations

import contextlib
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .contracts import SCHEMA_VERSION, slugify, validate_project, validate_source

DEFAULT_WORKSPACE = Path.home() / "Documents" / "ZKR Studio Projects"
FORBIDDEN_PARENTS = ("My Videos", "ZKR-Studio-research")


def workspace_root(workspace: str | Path | None = None) -> Path:
    raw = Path(workspace or os.environ.get("ZKR_STUDIO_HOME", DEFAULT_WORKSPACE)).expanduser().resolve()
    parts = {p.lower() for p in raw.parts}
    for bad in FORBIDDEN_PARENTS:
        if bad.lower() in parts:
            raise ValueError(f"Refusing to use workspace inside protected directory: {raw}")
    return raw


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    tmp.write_text(text, encoding="utf-8")
    # Windows file scanners/handles can briefly block os.replace; retry, then fall back.
    for attempt in range(5):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            time.sleep(0.04 * (attempt + 1))
    path.write_text(text, encoding="utf-8")
    tmp.unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def short_id() -> str:
    return uuid.uuid4().hex[:8]


def create_project(name: str, workspace: str | Path | None = None, source: str | Path | None = None,
                   aspect: str = "9:16", language: str = "auto", style: str = "zkr-bold-ar",
                   safe_zone: str = "reels") -> Path:
    root = workspace_root(workspace)
    root.mkdir(parents=True, exist_ok=True)
    pdir = root / f"{slugify(name)}-{short_id()}"
    for sub in ("analysis", "edit", "edit/history", "design", "audio", "gates", "render", "exports", "cache"):
        (pdir / sub).mkdir(parents=True, exist_ok=True)
    now = utc_now()
    doc = {
        "schemaVersion": SCHEMA_VERSION, "id": pdir.name, "name": name,
        "created_at": now, "updated_at": now, "status": "created",
        "aspect": aspect, "language": language, "style": style, "safe_zone": safe_zone,
        "initial_prompt": None,
    }
    validate_project(doc)
    write_json(pdir / "project.json", doc)
    append_provenance(pdir, {"stage": "project.create", "result": "ok", "inputs": {}, "outputs": ["project.json"]})
    if source:
        src = Path(source).expanduser().resolve()
        if not src.is_file():
            raise FileNotFoundError(src)
        src_doc = {"schemaVersion": SCHEMA_VERSION, "path": str(src), "name": src.name,
                   "size_bytes": src.stat().st_size, "sha256": sha256_file(src), "imported_at": now}
        validate_source(src_doc)
        write_json(pdir / "source.json", src_doc)
        append_provenance(pdir, {"stage": "source.import", "result": "ok",
                                 "inputs": {"sha256": src_doc["sha256"]}, "outputs": ["source.json"]})
        set_status(pdir, "imported")
    return pdir


def open_project(path: str | Path) -> Path:
    pdir = Path(path).expanduser().resolve()
    doc = validate_project(read_json(pdir / "project.json"))
    if doc["schemaVersion"] != SCHEMA_VERSION:
        raise ValueError(f"Run schema migration for {pdir}")
    return pdir


def list_projects(workspace: str | Path | None = None) -> list[dict]:
    root = workspace_root(workspace)
    if not root.exists():
        return []
    out = []
    for p in sorted(root.iterdir()):
        if (p / "project.json").is_file():
            try:
                doc = validate_project(read_json(p / "project.json"))
                out.append({"path": str(p), "id": doc["id"], "name": doc["name"],
                            "status": doc["status"], "updated_at": doc["updated_at"]})
            except (ValueError, OSError):
                continue
    return out


def set_status(pdir: Path, status: str) -> None:
    doc = validate_project(read_json(pdir / "project.json"))
    doc["status"] = status
    doc["updated_at"] = utc_now()
    validate_project(doc)
    write_json(pdir / "project.json", doc)


def append_provenance(pdir: Path, event: dict) -> None:
    entry = {"at": utc_now(), "provider": "local", "cost": 0.0, "offline": True, **event}
    with (pdir / "provenance.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


@contextlib.contextmanager
def project_lock(pdir: Path, owner: str = "zkr-cli"):
    pdir = Path(pdir).resolve()
    lock = pdir / ".zkr.lock"
    if lock.exists():
        try:
            info = json.loads(lock.read_text(encoding="utf-8"))
            pid = int(info.get("pid", -1))
            alive = _pid_alive(pid)
        except Exception:  # noqa: BLE001
            alive = False
        if alive:
            raise RuntimeError(f"Project is locked by {info.get('owner', 'unknown')} (PID {pid})")
        lock.unlink(missing_ok=True)
    lock.write_text(json.dumps({"pid": os.getpid(), "owner": owner, "at": utc_now()}), encoding="utf-8")
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        import psutil
        return psutil.pid_exists(pid)
    except Exception:  # noqa: BLE001
        return False


def _history_key(rel_path: str) -> str:
    return rel_path.replace("/", "_").replace("\\", "_").replace(".json", "")


def push_undo(pdir: Path, rel_path: str, data: dict) -> None:
    """Snapshot a document before mutating it; max 50 snapshots per document."""
    history = pdir / "edit" / "history"
    history.mkdir(parents=True, exist_ok=True)
    key = _history_key(rel_path)
    stack = history / f"{key}.json"
    items = json.loads(stack.read_text(encoding="utf-8")) if stack.exists() else []
    items.append({"at": utc_now(), "path": rel_path, "data": data})
    write_json(stack, items[-50:])
    # A new edit invalidates any redo branch
    redo = history / f"{key}.redo.json"
    if redo.exists():
        redo.unlink()


def undo(pdir: Path, rel_path: str) -> bool:
    history = pdir / "edit" / "history"
    key = _history_key(rel_path)
    stack = history / f"{key}.json"
    if not stack.exists():
        return False
    items = json.loads(stack.read_text(encoding="utf-8"))
    if not items:
        return False
    target = pdir / rel_path
    current = read_json(target) if target.is_file() else None
    last = items.pop()
    if items:
        write_json(stack, items)
    else:
        stack.unlink()
    if current is not None:
        redo = history / f"{key}.redo.json"
        ritems = json.loads(redo.read_text(encoding="utf-8")) if redo.exists() else []
        ritems.append({"at": utc_now(), "path": rel_path, "data": current})
        write_json(redo, ritems[-50:])
    write_json(target, last["data"])
    append_provenance(pdir, {"stage": "undo", "result": "ok", "inputs": {}, "outputs": [rel_path]})
    return True


def redo(pdir: Path, rel_path: str) -> bool:
    history = pdir / "edit" / "history"
    key = _history_key(rel_path)
    redo_file = history / f"{key}.redo.json"
    if not redo_file.exists():
        return False
    ritems = json.loads(redo_file.read_text(encoding="utf-8"))
    if not ritems:
        return False
    target = pdir / rel_path
    current = read_json(target) if target.is_file() else None
    nxt = ritems.pop()
    if ritems:
        write_json(redo_file, ritems)
    else:
        redo_file.unlink()
    if current is not None:
        stack = history / f"{key}.json"
        items = json.loads(stack.read_text(encoding="utf-8")) if stack.exists() else []
        items.append({"at": utc_now(), "path": rel_path, "data": current})
        write_json(stack, items[-50:])
    write_json(target, nxt["data"])
    append_provenance(pdir, {"stage": "redo", "result": "ok", "inputs": {}, "outputs": [rel_path]})
    return True
