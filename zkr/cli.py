"""ZKR Studio CLI — the provider-agnostic, offline command surface (M2)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import asr, audio, captions, media, qa, render, services, style
from .capabilities import CAPABILITY_MANIFEST, CAPABILITIES
from .project import create_project, list_projects, lock_status, open_project, project_lock, release_lock

EXIT_OK = 0
EXIT_CONTRACT = 2
EXIT_DEPENDENCY = 3
EXIT_LOCKED = 4
EXIT_QA = 5


def _emit(data: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        for k, v in data.items():
            print(f"{k}: {v if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)}")


def _fail(msg: str, code: int = EXIT_CONTRACT) -> int:
    print(f"zkr: {msg}", file=sys.stderr)
    return code


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zkr", description="ZKR Studio offline video pipeline")
    p.add_argument("--json", action="store_true", help="machine-readable JSON output")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("project")
    cs = c.add_subparsers(dest="action", required=True)
    cnew = cs.add_parser("create")
    cnew.add_argument("name")
    cnew.add_argument("--workspace")
    cnew.add_argument("--source")
    cnew.add_argument("--aspect", default="9:16")
    cnew.add_argument("--language", default="auto")
    cnew.add_argument("--style", default="zkr-bold-ar")
    cnew.add_argument("--safe-zone", default="reels")
    cs.add_parser("list").add_argument("--workspace")

    ci = sub.add_parser("import")
    ci.add_argument("project")
    ci.add_argument("source")

    for name in ("probe", "extract-audio", "proxy", "cut-video"):
        cmd = sub.add_parser(name)
        cmd.add_argument("project")
    pc = sub.add_parser("plan-cut")
    pc.add_argument("project")
    pc.add_argument("--threshold-db", type=float, default=-32.0)
    pc.add_argument("--min-silence-s", type=float, default=0.45)

    ca = sub.add_parser("asr")
    ca.add_argument("project")
    ca.add_argument("--engine", choices=["faster-whisper", "whisper-cpp"], default="faster-whisper")
    ca.add_argument("--model")
    ca.add_argument("--language")
    ca.add_argument("--initial-prompt")

    cb = sub.add_parser("captions")
    cb.add_argument("project")
    cb.add_argument("--max-words", type=int, default=7)
    cb.add_argument("--max-chars", type=int, default=48)
    cb.add_argument("--max-gap-s", type=float, default=0.55)

    cc = sub.add_parser("caption")
    ccs = cc.add_subparsers(dest="action", required=True)
    ccs.add_parser("list").add_argument("project")
    e = ccs.add_parser("edit"); e.add_argument("project"); e.add_argument("card"); e.add_argument("text")
    sp = ccs.add_parser("split"); sp.add_argument("project"); sp.add_argument("card"); sp.add_argument("--fraction", type=float, default=0.5)
    mg = ccs.add_parser("merge"); mg.add_argument("project"); mg.add_argument("card")
    sh = ccs.add_parser("shift"); sh.add_argument("project"); sh.add_argument("card"); sh.add_argument("delta", type=float)
    dp = ccs.add_parser("drop"); dp.add_argument("project"); dp.add_argument("cards", nargs="+")
    kp = ccs.add_parser("keep"); kp.add_argument("project"); kp.add_argument("cards", nargs="+")
    ccs.add_parser("undo").add_argument("project")

    am = sub.add_parser("audio")
    am.add_argument("project")
    am.add_argument("--target-lufs", type=float, default=-14.0)
    am.add_argument("--true-peak", type=float, default=-1.0)
    am.add_argument("--no-denoise", action="store_true")

    st = sub.add_parser("style")
    st.add_argument("--info", action="store_true")

    rp = sub.add_parser("render")
    rps = rp.add_subparsers(dest="action", required=True)
    rprev = rps.add_parser("preview"); rprev.add_argument("project"); rprev.add_argument("--samples", type=int, default=8)
    rfin = rps.add_parser("final")
    rfin.add_argument("project")
    rfin.add_argument("--width", type=int, default=1080)
    rfin.add_argument("--height", type=int, default=1920)
    rfin.add_argument("--fps", type=int, default=30)
    rfin.add_argument("--preset", default="veryfast")
    rfin.add_argument("--crf", type=int, default=23)

    ex = sub.add_parser("export")
    ex.add_argument("project")
    ex.add_argument("format", choices=["srt", "txt"])

    sub.add_parser("qa").add_argument("project")

    cap = sub.add_parser("capabilities")
    cap.add_argument("--id", help="show one capability schema")

    call = sub.add_parser("call")
    call.add_argument("capability")
    call.add_argument("--input", default="{}", help="JSON object of capability arguments")

    ad = sub.add_parser("adapters")
    ad.add_argument("action", choices=["list", "generate"])
    ad.add_argument("agent", nargs="?", choices=["opencode", "claude", "codex", "gemini"])
    ad.add_argument("--python", help="path to the isolated .venv Python executable")
    ad.add_argument("--permissions", choices=["read", "write"], default="read")
    ad.add_argument("--workspace")
    ad.add_argument("--output")

    lk = sub.add_parser("lock")
    lks = lk.add_subparsers(dest="action", required=True)
    lks.add_parser("status").add_argument("project")
    lr = lks.add_parser("release")
    lr.add_argument("project")
    lr.add_argument("--force", action="store_true")

    pipe = sub.add_parser("pipe")
    pipe.add_argument("--name", required=True)
    pipe.add_argument("--source", required=True)
    pipe.add_argument("--workspace")
    pipe.add_argument("--aspect", default="9:16")
    pipe.add_argument("--language", default="auto")
    pipe.add_argument("--engine", choices=["faster-whisper", "whisper-cpp"], default="faster-whisper")
    pipe.add_argument("--model")
    pipe.add_argument("--initial-prompt")
    pipe.add_argument("--width", type=int, default=1080)
    pipe.add_argument("--height", type=int, default=1920)
    pipe.add_argument("--fps", type=int, default=30)
    pipe.add_argument("--preset", default="veryfast")
    pipe.add_argument("--crf", type=int, default=23)
    pipe.add_argument("--skip-qa", action="store_true")
    return p


def run(args: argparse.Namespace) -> int:
    cmd = args.command
    j = args.json
    try:
        if cmd == "capabilities":
            if args.id:
                if args.id not in CAPABILITIES:
                    return _fail(f"Unknown capability: {args.id}")
                _emit(CAPABILITIES[args.id], j)
            else:
                _emit(CAPABILITY_MANIFEST, j)
            return EXIT_OK

        if cmd == "call":
            try:
                payload = json.loads(args.input)
                if not isinstance(payload, dict):
                    raise ValueError("--input must be a JSON object")
                result = services.invoke(args.capability, payload,
                                         owner=f"zkr-cli:{os.getpid()}", permission="write")
                _emit(result, j)
                return EXIT_OK
            except services.CapabilityError as exc:
                _emit(exc.to_dict(), True) if j else None
                return _fail(exc.message, EXIT_CONTRACT if exc.code in ("E_SCHEMA", "E_PERMISSION", "E_PATH") else EXIT_DEPENDENCY)
            except ValueError as exc:
                return _fail(str(exc), EXIT_CONTRACT)

        if cmd == "adapters":
            from . import adapters
            if args.action == "list":
                _emit({"agents": list(adapters.AGENTS), "default_paths": adapters.DEFAULT_PATHS}, j)
                return EXIT_OK
            if not args.agent:
                return _fail("Specify an agent: opencode | claude | codex | gemini")
            text = adapters.generate(args.agent, args.python, args.permissions, args.workspace)
            if args.output:
                dst = Path(args.output).expanduser()
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(text, encoding="utf-8")
                _emit({"agent": args.agent, "path": str(dst), "permissions": args.permissions}, j)
            else:
                print(text, end="")
            return EXIT_OK

        if cmd == "lock":
            pdir = open_project(args.project)
            if args.action == "status":
                _emit({"lock": lock_status(pdir) or {}}, j)
                return EXIT_OK
            try:
                _emit({"released": release_lock(pdir, force=args.force)}, j)
                return EXIT_OK
            except services.ProjectLockedError as exc:
                return _fail(str(exc), EXIT_LOCKED)

        if cmd == "project":
            if args.action == "create":
                pdir = create_project(args.name, args.workspace, args.source,
                                      aspect=args.aspect, language=args.language,
                                      style=args.style, safe_zone=args.safe_zone)
                _emit({"path": str(pdir), "name": args.name,
                       "status": "imported" if args.source else "created"}, j)
            else:
                _emit({"projects": list_projects(args.workspace)}, j)
            return EXIT_OK

        if cmd == "style":
            _emit({"tokens": style.TOKENS, "styles": style.STYLES, "safe_zones": style.SAFE_ZONES}, j)
            return EXIT_OK

        if cmd == "pipe":
            pdir = create_project(args.name, args.workspace, args.source,
                                  aspect=args.aspect, language=args.language)
            with project_lock(pdir, "zkr-pipe"):
                result = {"project": str(pdir)}
                result["probe"] = media.probe(pdir)
                result["cut_plan"] = media.plan_cut(pdir)
                media.extract_cut_audio(pdir)
                result["transcript"] = asr.transcribe_project(
                    pdir, args.engine, args.model, args.language, args.initial_prompt)
                result["captions"] = captions.build_captions(pdir)
                result["audio"] = audio.master_audio(pdir)
                result["render"] = render.render_final(pdir, args.width, args.height, args.fps,
                                                       args.preset, args.crf)
                captions.export_srt(pdir)
                captions.export_txt(pdir)
                if not args.skip_qa:
                    result["qa"] = qa.verify_final(pdir)
                    if not result["qa"]["ok"]:
                        _emit(result, j)
                        return EXIT_QA
                _emit(result, j)
            return EXIT_OK

        # Commands operating on an existing project
        if cmd == "import":
            pdir = open_project(args.project)
            from .project import read_json, set_status, write_json, sha256_file, append_provenance
            from .contracts import validate_source, SCHEMA_VERSION
            src = Path(args.source).expanduser().resolve()
            if not src.is_file():
                return _fail(f"source not found: {src}", EXIT_DEPENDENCY)
            doc = {"schemaVersion": SCHEMA_VERSION, "path": str(src), "name": src.name,
                   "size_bytes": src.stat().st_size, "sha256": sha256_file(src)}
            validate_source(doc)
            write_json(pdir / "source.json", doc)
            append_provenance(pdir, {"stage": "source.import", "result": "ok",
                                     "inputs": {"sha256": doc["sha256"]}, "outputs": ["source.json"]})
            set_status(pdir, "imported")
            _emit({"project": str(pdir), "source": doc}, j)
            return EXIT_OK

        pdir = open_project(args.project)
        with project_lock(pdir, "zkr-" + cmd):
            if cmd == "probe":
                _emit(media.probe(pdir), j)
            elif cmd == "plan-cut":
                _emit(media.plan_cut(pdir, args.threshold_db, args.min_silence_s), j)
            elif cmd == "extract-audio":
                _emit({"wav": str(media.extract_cut_audio(pdir))}, j)
            elif cmd == "proxy":
                _emit({"proxy": str(media.make_proxy(pdir))}, j)
            elif cmd == "cut-video":
                _emit({"cut_video": str(media.cut_video(pdir))}, j)
            elif cmd == "asr":
                _emit(asr.transcribe_project(pdir, args.engine, args.model, args.language, args.initial_prompt), j)
            elif cmd == "captions":
                _emit(captions.build_captions(pdir, args.max_words, args.max_chars, args.max_gap_s), j)
            elif cmd == "caption":
                a = args.action
                if a == "list":
                    _emit(captions._load(pdir), j)
                elif a == "edit":
                    _emit(captions.edit_text(pdir, args.card, args.text), j)
                elif a == "split":
                    _emit(captions.split(pdir, args.card, args.fraction), j)
                elif a == "merge":
                    _emit(captions.merge(pdir, args.card), j)
                elif a == "shift":
                    _emit(captions.shift(pdir, args.card, args.delta), j)
                elif a == "drop":
                    _emit(captions.drop(pdir, args.cards), j)
                elif a == "keep":
                    _emit(captions.keep(pdir, args.cards), j)
                elif a == "undo":
                    _emit({"undone": captions.undo_captions(pdir)}, j)
            elif cmd == "audio":
                _emit(audio.master_audio(pdir, target_lufs=args.target_lufs,
                                         true_peak=args.true_peak, denoise=not args.no_denoise), j)
            elif cmd == "render":
                if args.action == "preview":
                    _emit(render.render_preview(pdir, samples=args.samples), j)
                else:
                    _emit(render.render_final(pdir, args.width, args.height, args.fps,
                                              args.preset, args.crf), j)
            elif cmd == "export":
                dst = captions.export_srt(pdir) if args.format == "srt" else captions.export_txt(pdir)
                _emit({"export": str(dst)}, j)
            elif cmd == "qa":
                result = qa.verify_final(pdir)
                _emit(result, j)
                return EXIT_OK if result["ok"] else EXIT_QA
        return EXIT_OK
    except FileNotFoundError as exc:
        return _fail(str(exc), EXIT_DEPENDENCY)
    except RuntimeError as exc:
        return _fail(str(exc), EXIT_DEPENDENCY)
    except (ValueError, KeyError) as exc:
        return _fail(str(exc), EXIT_CONTRACT)


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))
