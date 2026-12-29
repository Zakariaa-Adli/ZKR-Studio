#!/usr/bin/env python3
"""Automated, reproducible M1 verification suite.

Run: .venv/Scripts/python.exe -m pytest -q m1/tests/test_m1.py
All assertions operate on generated M1 evidence under m1/results/ and m1/fixtures/.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "m1" / "results"
FIX = ROOT / "m1" / "fixtures"


def load(path: Path):
    assert path.exists(), f"Missing evidence: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


# --- Batch 1: runtime compatibility ---
def test_runtime_report():
    d = load(RES / "runtime_report.json")
    assert d["python_runtime"]["version"].startswith("3.12."), "isolated Python 3.12 required"
    assert d["python_runtime"]["isolated_venv"].endswith(".venv")
    assert all(d["ffmpeg"]["filters_present"].values()), d["ffmpeg"]["filters_present"]
    assert all(d["ffmpeg"]["encoders_present"].values()), d["ffmpeg"]["encoders_present"]
    assert d["desktop_shell_prerequisites"]["chrome_exists"]
    assert d["desktop_shell_prerequisites"]["webview2_runtime"]
    assert d["node"]["puppeteer_core"]


# --- Batch 2: licence-clean fixtures ---
def test_fixture_manifest_and_hashes():
    m = load(FIX / "fixture_manifest.json")
    assert len(m["speech"]) >= 8, "expected FLEURS ar/fr/en + Darija fixtures"
    langs = {e["language"] for e in m["speech"]}
    assert {"ar", "fr", "en", "ary"}.issubset(langs)
    for e in m["speech"]:
        p = ROOT / e["path"]
        assert p.exists() and sha256(p) == e["sha256"], e["id"]
        if e["transcript_kind"] == "exact":
            assert e["transcript"].strip(), e["id"]
    assert len(m["videos"]) == 2
    for v in m["videos"]:
        p = ROOT / v["path"]
        assert p.exists() and sha256(p) == v["sha256"]
        assert abs(ffprobe_duration(p) - v["duration_s"]) < 0.2
    assert len(m["known_silence_windows_s"]) >= 5


# --- Batch 3: audio and encode ---
def test_audio_bench():
    d = load(RES / "audio_bench.json")
    assert all(d["assertions"].values()), d["assertions"]
    assert abs(d["master_ebur128"]["integrated_lufs"] + 14.0) <= 1.0
    assert d["master_ebur128"]["true_peak_dbfs"] <= -1.0
    for key in ("cleanup", "loudnorm_pass1_measure", "loudnorm_pass2",
                "encode_draft_720x1280_veryfast_crf23", "encode_final_1080x1920_medium_crf18"):
        assert d["stages"][key]["returncode"] == 0


# --- Batch 4: Chrome frame capture ---
def test_frame_bench():
    d = load(RES / "frame_bench.json")
    assert all(d["assertions"].values()), d["assertions"]
    assert d["determinism"]["all_match"] is True
    for p in d["profiles"].values():
        assert p["fps"] > 0
    assert d["profiles"]["final_1080x1920"]["predicted_60s_render_min"] <= 8.0
    assert d["process"]["peak_rss_mb"] < 2048


# --- Batch 5: ASR bake-off ---
def test_asr_bakeoff():
    d = load(RES / "asr" / "asr_bench.json")
    assert d["environment"]["offline_env"] is True
    runs = [r for r in d["runs"] if "error" not in r]
    assert len(runs) >= 9, f"expected 9+ successful ASR runs, got {len(runs)}"
    engines = {r["engine"] for r in runs}
    assert len(engines) >= 1
    langs = {r["language"] for r in runs}
    assert {"ar", "fr", "en"}.issubset(langs)
    for r in runs:
        assert r["inference_s"] > 0
        assert r["scores"]["wer"] is not None and 0 <= r["scores"]["wer"] <= 2.5
        assert r["scores"]["cer"] is not None and 0 <= r["scores"]["cer"] <= 2.5
    errors = [r for r in d["runs"] if "error" in r]
    assert not errors, errors[:2]


# --- Batch 6: offline chain + ADRs + licences + clean room ---
def test_offline_chain():
    d = load(RES / "chain" / "chain_summary.json")
    assert all(d["assertions"].values()), d["assertions"]
    qa = d["qa"]
    assert qa["video"] == {"codec": "h264", "width": 1080, "height": 1920, "pix_fmt": "yuv420p"} or (
        qa["video"]["codec"] == "h264" and qa["video"]["width"] == 1080 and qa["video"]["height"] == 1920)
    assert qa["audio"]["codec"] == "aac"
    assert abs(qa["integrated_lufs"] + 14.0) <= 1.0
    assert qa["true_peak_dbfs"] <= -1.0
    assert qa["safe_zone"]["pass"] is True
    assert (RES / "chain" / "subtitles.srt").stat().st_size > 0
    assert d["peak_stage_rss_mb"] < 4096


@pytest.mark.parametrize("name", [
    "ADR-001-runtime-and-dependency-policy.md",
    "ADR-002-transcription-engine-and-default-models.md",
    "ADR-003-renderer-path.md",
    "ADR-004-storage-cache-and-resource-budgets.md",
    "ADR-005-desktop-shell-decision.md",
])
def test_adr_exists(name):
    p = ROOT / "docs" / "decisions" / name
    assert p.exists() and p.stat().st_size > 500


def test_licence_registry():
    d = load(ROOT / "m1" / "licences" / "registry.json")
    assert d["policy"]["no_gpl_aglpl_linked_in_core"] is True
    entries = d["entries"]
    assert len(entries) >= 12
    for e in entries:
        assert e.get("name") and e.get("licence") and e.get("source_url") and e.get("verified_date")


def test_clean_room_scan():
    forbidden = re.compile(r"hibai|hibssssi|majed alzaabi|compose\.REFERENCE\.html|00_onboard\.py", re.I)
    scan_roots = [ROOT / "m1" / "scripts", ROOT / "m1" / "bench-render", ROOT / "docs" / "decisions"]
    hits = []
    for base in scan_roots:
        for p in base.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".js", ".html", ".md", ".json"):
                text = p.read_text(encoding="utf-8", errors="ignore")
                if forbidden.search(text):
                    hits.append(str(p.relative_to(ROOT)))
    assert not hits, f"Restricted reference identifiers found in: {hits}"
