"""Caption generation, Arabic/Darija-aware chunking, first-class manual editing and SRT/TXT export."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from .contracts import SCHEMA_VERSION, srt_timestamp, validate_captions
from .project import append_provenance, push_undo, read_json, redo, set_status, undo, write_json

ARABIC = re.compile(r"[\u0600-\u06ff]")


def _rtl_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(1 for c in letters if ARABIC.match(c)) / max(1, len(letters))


def chunk_words(words: list[dict], max_words: int = 7, max_chars: int = 48,
                max_gap_s: float = 0.55) -> list[dict]:
    """Group timed words into readable caption cards using timing gaps and length limits."""
    cards, cur = [], []
    for w in words:
        text = w.get("word", "").strip()
        if not text:
            continue
        if cur:
            gap = max(0.0, float(w["start"]) - float(cur[-1]["end"]))
            candidate = " ".join(x["word"].strip() for x in cur + [w])
            too_long = len(candidate) > max_chars or len(cur) + 1 > max_words
            script_switch = (bool(ARABIC.search(cur[-1]["word"])) != bool(ARABIC.search(text))
                             and any(c.isalpha() for c in cur[-1]["word"]) and any(c.isalpha() for c in text))
            if too_long or gap > max_gap_s or script_switch or re.search(r"[.!?؟]$", cur[-1]["word"].strip()):
                cards.append(cur)
                cur = []
        cur.append(w)
    if cur:
        cards.append(cur)
    return [{"s": round(float(g[0]["start"]), 3),
             "e": round(float(g[-1]["end"]), 3),
             "text": " ".join(x["word"].strip() for x in g)} for g in cards]


def chunk_segments(segments: list[dict], max_words: int = 7, max_chars: int = 48) -> list[dict]:
    """Segment-level fallback for engines without word timestamps (whisper.cpp)."""
    cards = []
    for seg in segments:
        text = seg["text"].strip()
        if not text:
            continue
        words = text.split()
        groups, cur = [], []
        for w in words:
            if cur and (len(cur) + 1 > max_words or len(" ".join(cur + [w])) > max_chars):
                groups.append(" ".join(cur))
                cur = []
            cur.append(w)
        if cur:
            groups.append(" ".join(cur))
        dur = max(0.05, float(seg["end"]) - float(seg["start"]))
        step = dur / max(1, len(groups))
        for i, g in enumerate(groups):
            cards.append({"s": round(float(seg["start"]) + step * i, 3),
                          "e": round(float(seg["start"]) + step * (i + 1), 3), "text": g})
    return cards


def build_captions(pdir: Path, max_words: int = 7, max_chars: int = 48,
                   max_gap_s: float = 0.55) -> dict:
    pdir = Path(pdir)
    project = read_json(pdir / "project.json")
    tr = read_json(pdir / "analysis" / "transcript.json")
    if not tr.get("segments") and not tr.get("words"):
        raise ValueError("ASR produced no speech segments; lower --threshold-db, check source audio, or edit captions manually")
    if tr["word_timestamps"] and tr.get("words"):
        raw = chunk_words(tr["words"], max_words, max_chars, max_gap_s)
    else:
        raw = chunk_segments(tr["segments"], max_words, max_chars)
    cards = []
    for i, c in enumerate(raw, 1):
        c["id"] = f"c{i}"
        c["rtl"] = _rtl_ratio(c["text"]) >= 0.4
        c["source"] = "auto"
        cards.append(c)
    doc = {
        "schemaVersion": SCHEMA_VERSION, "version": 1, "edited": False,
        "style": project["style"], "safe_zone": project["safe_zone"],
        "language": project["language"],
        "transcript_engine": tr["engine"], "word_timestamps": tr["word_timestamps"],
        "cards": cards,
    }
    validate_captions(doc)
    write_json(pdir / "edit" / "captions.json", doc)
    append_provenance(pdir, {"stage": "captions.build", "result": "ok",
                             "inputs": {"transcript": "analysis/transcript.json",
                                        "word_timestamps": tr["word_timestamps"]},
                             "outputs": ["edit/captions.json"]})
    set_status(pdir, "captions")
    return doc


def _load(pdir: Path) -> dict:
    return validate_captions(read_json(Path(pdir) / "edit" / "captions.json"))


def _save(pdir: Path, doc: dict, op: str, detail: dict) -> dict:
    doc["version"] = int(doc["version"]) + 1
    doc["edited"] = True
    validate_captions(doc)
    write_json(Path(pdir) / "edit" / "captions.json", doc)
    append_provenance(pdir, {"stage": f"captions.{op}", "result": "ok",
                             "inputs": detail, "outputs": ["edit/captions.json"]})
    return doc


def _mutate(pdir: Path, op: str, detail: dict, fn) -> dict:
    pdir = Path(pdir)
    doc = _load(pdir)
    push_undo(pdir, "edit/captions.json", doc)
    fn(doc)
    return _save(pdir, doc, op, detail)


def _index(doc: dict, card_id: str) -> int:
    for i, c in enumerate(doc["cards"]):
        if c["id"] == card_id:
            return i
    raise KeyError(f"Unknown caption card: {card_id}")


def edit_text(pdir: Path, card_id: str, text: str) -> dict:
    text = text.strip()
    if not text:
        raise ValueError("Caption text must not be empty")
    return _mutate(pdir, "edit_text", {"card": card_id},
                   lambda d: d["cards"][_index(d, card_id)].update(
                       {"text": text, "rtl": _rtl_ratio(text) >= 0.4, "source": "manual"}))


def shift(pdir: Path, card_id: str, delta_s: float) -> dict:
    def apply(d):
        c = d["cards"][_index(d, card_id)]
        c["s"] = round(max(0.0, c["s"] + delta_s), 3)
        c["e"] = round(max(c["s"] + 0.05, c["e"] + delta_s), 3)
        c["source"] = "manual"
    return _mutate(pdir, "shift", {"card": card_id, "delta_s": delta_s}, apply)


def split(pdir: Path, card_id: str, fraction: float = 0.5) -> dict:
    if not (0.1 <= fraction <= 0.9):
        raise ValueError("fraction must be between 0.1 and 0.9")

    def apply(d):
        i = _index(d, card_id)
        c = d["cards"][i]
        words = c["text"].split()
        if len(words) < 2:
            raise ValueError("Cannot split a single-word caption")
        k = max(1, min(len(words) - 1, round(len(words) * fraction)))
        t = round(c["s"] + (c["e"] - c["s"]) * fraction, 3)
        left = {"id": c["id"], "s": c["s"], "e": t, "text": " ".join(words[:k]),
                "rtl": c.get("rtl", False), "source": "manual"}
        right = {"id": f"{c['id']}b", "s": t, "e": c["e"], "text": " ".join(words[k:]),
                 "rtl": c.get("rtl", False), "source": "manual"}
        d["cards"][i:i + 1] = [left, right]
    return _mutate(pdir, "split", {"card": card_id, "fraction": fraction}, apply)


def merge(pdir: Path, card_id: str) -> dict:
    def apply(d):
        i = _index(d, card_id)
        if i + 1 >= len(d["cards"]):
            raise ValueError("No following card to merge")
        a, b = d["cards"][i], d["cards"][i + 1]
        a["e"] = b["e"]
        a["text"] = f"{a['text']} {b['text']}".strip()
        a["rtl"] = _rtl_ratio(a["text"]) >= 0.4
        a["source"] = "manual"
        del d["cards"][i + 1]
    return _mutate(pdir, "merge", {"card": card_id}, apply)


def drop(pdir: Path, card_ids: list[str]) -> dict:
    ids = set(card_ids)
    if not ids:
        raise ValueError("Provide at least one card id")
    return _mutate(pdir, "drop", {"cards": card_ids},
                   lambda d: d["cards"].__setitem__(slice(None), [c for c in d["cards"] if c["id"] not in ids]))


def keep(pdir: Path, card_ids: list[str]) -> dict:
    ids = set(card_ids)
    if not ids:
        raise ValueError("Provide at least one card id")
    return _mutate(pdir, "keep", {"cards": card_ids},
                   lambda d: d["cards"].__setitem__(slice(None), [c for c in d["cards"] if c["id"] in ids]))


def undo_captions(pdir: Path) -> bool:
    return undo(Path(pdir), "edit/captions.json")


def export_srt(pdir: Path) -> Path:
    pdir = Path(pdir)
    doc = _load(pdir)
    lines = []
    for i, c in enumerate(doc["cards"], 1):
        lines.append(f"{i}\n{srt_timestamp(c['s'])} --> {srt_timestamp(c['e'])}\n{c['text']}\n")
    dst = pdir / "exports" / "subtitles.srt"
    dst.write_text("\n".join(lines), encoding="utf-8")
    append_provenance(pdir, {"stage": "export.srt", "result": "ok",
                             "inputs": {"version": doc["version"]}, "outputs": ["exports/subtitles.srt"]})
    return dst


def export_txt(pdir: Path) -> Path:
    pdir = Path(pdir)
    doc = _load(pdir)
    dst = pdir / "exports" / "transcript.txt"
    dst.write_text("\n".join(c["text"] for c in doc["cards"]) + "\n", encoding="utf-8")
    append_provenance(pdir, {"stage": "export.txt", "result": "ok",
                             "inputs": {"version": doc["version"]}, "outputs": ["exports/transcript.txt"]})
    return dst
