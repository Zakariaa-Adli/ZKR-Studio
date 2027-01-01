"""Versioned ZKR Studio capability manifest — single contract for CLI, API and MCP (ADR-008)."""
from __future__ import annotations

import jsonschema

MANIFEST_VERSION = "1.0.0"
PROTOCOL_VERSION = "2025-06-18"
API_VERSION = "v1"
ERROR_CODES = ("E_SCHEMA", "E_PERMISSION", "E_NOT_FOUND", "E_LOCKED",
               "E_JOB_ACTIVE", "E_PATH", "E_MEDIA", "E_CONTRACT", "E_INTERNAL")


def obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [],
            "additionalProperties": False}


S_STR = {"type": "string", "minLength": 1}
S_OPT_STR = {"type": ["string", "null"]}
S_NUM = {"type": "number", "minimum": 0}
S_INT = {"type": "integer", "minimum": 0}
S_BOOL = {"type": "boolean"}
S_DICT = {"type": "object"}
S_LIST = {"type": "array"}
PID = {"type": "string", "pattern": "^[a-z0-9]+(?:-[a-z0-9]+)*$"}

COMMON_ERRORS = list(ERROR_CODES)
READ_ERRORS = ["E_SCHEMA", "E_NOT_FOUND", "E_PATH", "E_INTERNAL"]


def _cap(cid: str, title: str, permission: str, resource: str, inp: dict, out: dict | None = None,
         errors: list[str] | None = None, timeout_s: int = 60, formats: list[str] | None = None) -> dict:
    return {
        "id": cid, "title": title, "permission": permission, "resource": resource,
        "input_schema": inp, "output_schema": out or obj({}),
        "error_codes": errors or (READ_ERRORS if permission == "read" else COMMON_ERRORS),
        "timeout_s": timeout_s, "supported_formats": formats or [],
    }


CAPABILITIES: dict[str, dict] = {
    # --- read-only default surface ---
    "health": _cap("health", "Local service health", "read", "instant", obj({}),
                   obj({"status": S_STR, "offline": S_BOOL, "workspace": S_STR}), timeout_s=10),
    "capabilities": _cap("capabilities", "Capability manifest", "read", "instant", obj({}),
                         obj({"manifest_version": S_STR, "capabilities": S_LIST}), timeout_s=10),
    "licences": _cap("licences", "Licence registry", "read", "instant", obj({}),
                     obj({"registry": S_STR, "model_manifest": S_STR}), timeout_s=10),
    "projects_list": _cap("projects_list", "List projects", "read", "instant", obj({}),
                          obj({"projects": S_LIST}), timeout_s=15),
    "project_get": _cap("project_get", "Project document", "read", "instant",
                        obj({"project_id": PID}, ["project_id"]),
                        obj({"project": S_DICT}), timeout_s=15),
    "project_state": _cap("project_state", "Aggregated project state", "read", "instant",
                          obj({"project_id": PID}, ["project_id"]),
                          obj({"state": S_DICT}), timeout_s=20),
    "captions_get": _cap("captions_get", "Caption cards", "read", "instant",
                         obj({"project_id": PID}, ["project_id"]),
                         obj({"captions": S_DICT}), timeout_s=15),
    "job_status": _cap("job_status", "Job status and ownership", "read", "instant",
                       obj({"project_id": PID, "job_id": S_STR}, ["project_id"]),
                       obj({"job": S_DICT}), timeout_s=15),
    "qa_get": _cap("qa_get", "Latest QA report", "read", "instant",
                   obj({"project_id": PID}, ["project_id"]),
                   obj({"qa": S_DICT}), timeout_s=15),
    "lock_status": _cap("lock_status", "Project lock holder and expiry", "read", "instant",
                        obj({"project_id": PID}, ["project_id"]),
                        obj({"lock": S_DICT}), timeout_s=10),

    # --- explicit write surface (requires permission opt-in) ---
    "project_create": _cap("project_create", "Create project", "write", "instant",
                           obj({"name": S_STR, "aspect": S_STR, "language": S_STR,
                                "style": S_STR, "safe_zone": S_STR}, ["name"]),
                           obj({"project": S_DICT, "path": S_STR}), timeout_s=30),
    "project_patch": _cap("project_patch", "Update project settings", "write", "instant",
                          obj({"project_id": PID, "name": S_STR, "language": S_STR,
                               "style": S_STR, "safe_zone": S_STR,
                               "initial_prompt": {"type": ["string", "null"]}}, ["project_id"]),
                          obj({"project": S_DICT}), timeout_s=30),
    "media_import": _cap("media_import", "Import local media into a project", "write", "instant",
                         obj({"project_id": PID, "path": S_STR}, ["project_id", "path"]),
                         obj({"source": S_DICT}), timeout_s=300,
                         formats=[".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v",
                                  ".wav", ".mp3", ".m4a", ".flac", ".ogg"]),
    "probe": _cap("probe", "Probe media streams", "write", "job",
                  obj({"project_id": PID}, ["project_id"]), obj({"probe": S_DICT}), timeout_s=120),
    "plan_cut": _cap("plan_cut", "Detect silence and build cut plan", "write", "job",
                     obj({"project_id": PID, "threshold_db": {"type": "number"},
                          "min_silence_s": {"type": "number", "minimum": 0.05}}, ["project_id"]),
                     obj({"cut_plan": S_DICT}), timeout_s=180),
    "extract_audio": _cap("extract_audio", "Extract cut-timeline audio", "write", "job",
                          obj({"project_id": PID}, ["project_id"]),
                          obj({"wav": S_STR}), timeout_s=180),
    "proxy": _cap("proxy", "Build low-resolution proxy", "write", "job",
                  obj({"project_id": PID}, ["project_id"]), obj({"proxy": S_STR}), timeout_s=300),
    "transcribe": _cap("transcribe", "Offline ASR transcription", "write", "job",
                       obj({"project_id": PID, "engine": S_STR, "model": S_STR,
                            "language": S_STR, "initial_prompt": S_OPT_STR}, ["project_id"]),
                       obj({"transcript": S_DICT}), timeout_s=1800),
    "captions_build": _cap("captions_build", "Generate caption cards", "write", "job",
                           obj({"project_id": PID, "max_words": S_INT,
                                "max_chars": S_INT, "max_gap_s": S_NUM}, ["project_id"]),
                           obj({"captions": S_DICT}), timeout_s=120),
    "caption_add": _cap("caption_add", "Add a caption card", "write", "instant",
                        obj({"project_id": PID, "s": S_NUM, "e": S_NUM, "text": S_STR},
                            ["project_id", "s", "e", "text"]),
                        obj({"captions": S_DICT}), timeout_s=30),
    "caption_edit": _cap("caption_edit", "Edit caption text and timing", "write", "instant",
                         obj({"project_id": PID, "card_id": S_STR, "text": S_STR,
                              "s": S_NUM, "e": S_NUM}, ["project_id", "card_id"]),
                         obj({"captions": S_DICT}), timeout_s=30),
    "caption_delete": _cap("caption_delete", "Delete a caption card", "write", "instant",
                           obj({"project_id": PID, "card_id": S_STR}, ["project_id", "card_id"]),
                           obj({"captions": S_DICT}), timeout_s=30),
    "caption_split": _cap("caption_split", "Split a caption card", "write", "instant",
                          obj({"project_id": PID, "card_id": S_STR,
                               "fraction": {"type": "number", "minimum": 0.1, "maximum": 0.9}},
                              ["project_id", "card_id"]),
                          obj({"captions": S_DICT}), timeout_s=30),
    "caption_merge": _cap("caption_merge", "Merge with next caption", "write", "instant",
                          obj({"project_id": PID, "card_id": S_STR}, ["project_id", "card_id"]),
                          obj({"captions": S_DICT}), timeout_s=30),
    "captions_undo": _cap("captions_undo", "Undo caption edit", "write", "instant",
                          obj({"project_id": PID}, ["project_id"]),
                          obj({"undone": S_BOOL}), timeout_s=30),
    "captions_redo": _cap("captions_redo", "Redo caption edit", "write", "instant",
                          obj({"project_id": PID}, ["project_id"]),
                          obj({"redone": S_BOOL}), timeout_s=30),
    "style_set": _cap("style_set", "Set caption style, safe zone and position", "write", "instant",
                      obj({"project_id": PID, "style": S_STR, "safe_zone": S_STR,
                           "position": obj({"margin_x": S_NUM, "bottom": S_NUM})}, ["project_id"]),
                      obj({"captions": S_DICT, "project": S_DICT}), timeout_s=30),
    "audio_master": _cap("audio_master", "Audio cleanup and loudness master", "write", "job",
                         obj({"project_id": PID}, ["project_id"]),
                         obj({"audio_report": S_DICT}), timeout_s=600),
    "preview_render": _cap("preview_render", "Render preview contact sheet", "write", "job",
                           obj({"project_id": PID, "samples": S_INT}, ["project_id"]),
                           obj({"preview": S_DICT}), timeout_s=600),
    "render_final": _cap("render_final", "Render final 1080x1920 MP4", "write", "job",
                         obj({"project_id": PID, "width": S_INT, "height": S_INT,
                              "fps": S_INT, "preset": S_STR, "crf": S_INT}, ["project_id"]),
                         obj({"render": S_DICT}), timeout_s=3600),
    "export_subtitles": _cap("export_subtitles", "Export SRT and TXT", "write", "instant",
                             obj({"project_id": PID}, ["project_id"]),
                             obj({"srt": S_STR, "txt": S_STR}), timeout_s=60),
    "qa_run": _cap("qa_run", "Run final MP4 QA", "write", "instant",
                   obj({"project_id": PID}, ["project_id"]),
                   obj({"qa": S_DICT}), timeout_s=300),
    "pipeline_run": _cap("pipeline_run", "Run full offline pipeline", "write", "job",
                         obj({"project_id": PID, "engine": S_STR, "model": S_STR,
                              "language": S_STR, "width": S_INT, "height": S_INT,
                              "fps": S_INT, "preset": S_STR, "crf": S_INT}, ["project_id"]),
                         obj({"qa": S_DICT, "exports": S_DICT}), timeout_s=3600),
    "lock_release": _cap("lock_release", "Recover stale project lock", "write", "instant",
                         obj({"project_id": PID, "force": S_BOOL}, ["project_id"]),
                         obj({"released": S_BOOL}), timeout_s=15),

    # --- M5 creative video intelligence ---
    "styles_list": _cap("styles_list", "Original style presets, motion presets and OFL fonts",
                        "read", "instant", obj({}),
                        obj({"styles": S_LIST, "builtins": S_DICT, "motion_presets": S_DICT,
                             "fonts": S_LIST}), timeout_s=10),
    "presets_list": _cap("presets_list", "Custom style presets", "read", "instant",
                         obj({"project_id": PID}, ["project_id"]),
                         obj({"presets": S_LIST, "active_style": S_STR}), timeout_s=10),
    "reframe_get": _cap("reframe_get", "Face-aware crop path and warnings", "read", "instant",
                        obj({"project_id": PID}, ["project_id"]),
                        obj({"reframe": S_DICT}), timeout_s=15),
    "motion_get": _cap("motion_get", "Motion configuration", "read", "instant",
                       obj({"project_id": PID}, ["project_id"]),
                       obj({"motion": S_DICT}), timeout_s=10),
    "style_apply": _cap("style_apply", "Apply a style or custom preset", "write", "instant",
                        obj({"project_id": PID, "style": S_STR, "safe_zone": S_STR,
                             "position": obj({"margin_x": S_NUM, "bottom": S_NUM})}, ["project_id", "style"]),
                        obj({"project": S_DICT, "captions": S_DICT}), timeout_s=30),
    "preset_create": _cap("preset_create", "Create custom style preset", "write", "instant",
                          obj({"project_id": PID, "name": S_STR, "base_style": S_STR,
                               "overrides": S_DICT}, ["project_id", "name", "base_style"]),
                          obj({"preset": S_DICT, "presets": S_LIST}), timeout_s=15),
    "preset_update": _cap("preset_update", "Update custom style preset", "write", "instant",
                          obj({"project_id": PID, "preset_id": S_STR, "overrides": S_DICT},
                              ["project_id", "preset_id"]),
                          obj({"preset": S_DICT, "presets": S_LIST}), timeout_s=15),
    "preset_duplicate": _cap("preset_duplicate", "Duplicate a style preset", "write", "instant",
                             obj({"project_id": PID, "preset_id": S_STR, "name": S_STR},
                                 ["project_id", "preset_id", "name"]),
                             obj({"preset": S_DICT, "presets": S_LIST}), timeout_s=15),
    "preset_reset": _cap("preset_reset", "Reset custom presets", "write", "instant",
                         obj({"project_id": PID, "preset_id": S_STR}, ["project_id"]),
                         obj({"presets": S_LIST, "active_style": S_STR}), timeout_s=15),
    "reframe_plan": _cap("reframe_plan", "Plan face-aware 9:16 crop path", "write", "job",
                         obj({"project_id": PID, "enabled": S_BOOL, "sample_interval_s": S_NUM,
                              "subject_index": {"type": ["integer", "null"], "minimum": 0},
                              "framing_bias": S_NUM, "smoothing": S_NUM,
                              "confidence_threshold": S_NUM, "max_zoom": S_NUM, "max_dim": S_INT},
                             ["project_id"]),
                         obj({"reframe": S_DICT}), timeout_s=600),
    "reframe_override": _cap("reframe_override", "Manually override a crop keyframe", "write", "instant",
                             obj({"project_id": PID, "t": S_NUM, "x": S_NUM, "y": S_NUM},
                                 ["project_id", "t", "x", "y"]),
                             obj({"reframe": S_DICT}), timeout_s=15),
    "motion_set": _cap("motion_set", "Set deterministic motion preset", "write", "instant",
                       obj({"project_id": PID, "preset": S_STR, "reduced_motion": S_BOOL,
                            "entrance_ms": S_INT, "exit_ms": S_INT}, ["project_id", "preset"]),
                       obj({"motion": S_DICT}), timeout_s=15),

    # --- M6 audio intelligence ---
    "denoise_presets": _cap("denoise_presets", "Denoise presets and engine availability",
                            "read", "instant", obj({}),
                            obj({"presets": S_DICT, "deepfilter_available": S_BOOL}), timeout_s=10),
    "tts_voices": _cap("tts_voices", "Local TTS providers, languages and voices",
                       "read", "instant", obj({}),
                       obj({"providers": S_LIST, "darija_note": S_STR}), timeout_s=10),
    "denoise_report_get": _cap("denoise_report_get", "Latest denoise report", "read", "instant",
                               obj({"project_id": PID}, ["project_id"]),
                               obj({"report": S_DICT}), timeout_s=10),
    "tts_segments_get": _cap("tts_segments_get", "Generated TTS segments", "read", "instant",
                             obj({"project_id": PID}, ["project_id"]),
                             obj({"segments": S_LIST}), timeout_s=10),
    "voice_profiles_list": _cap("voice_profiles_list", "Local voice profile metadata only",
                                "read", "instant", obj({}),
                                obj({"profiles": S_LIST, "cloning_synthesis_bundled": S_BOOL}), timeout_s=10),
    "denoise_apply": _cap("denoise_apply", "Apply optional denoising to a copy of the audio",
                          "write", "job",
                          obj({"project_id": PID, "preset": S_STR, "engine": S_STR,
                               "makeup": S_BOOL}, ["project_id"]),
                          obj({"report": S_DICT}), timeout_s=900),
    "tts_generate": _cap("tts_generate", "Generate offline speech (AI-generated)", "write", "job",
                         obj({"project_id": PID, "text": S_STR, "language": S_STR,
                              "voice": S_OPT_STR, "speed": S_NUM, "provider": S_OPT_STR,
                              "segment_id": S_OPT_STR}, ["project_id", "text"]),
                         obj({"segment": S_DICT}), timeout_s=900),
    "tts_insert": _cap("tts_insert", "Insert generated speech into project timeline", "write", "instant",
                       obj({"project_id": PID, "segment_id": S_STR, "start_s": S_NUM},
                           ["project_id", "segment_id", "start_s"]),
                       obj({"segments": S_LIST}), timeout_s=15),
    "voice_profile_create": _cap("voice_profile_create", "Create consent-gated local voice profile",
                                 "write", "instant",
                                 obj({"name": S_STR, "consent_confirmed": S_BOOL,
                                      "consent_statement": S_STR, "purpose": S_STR,
                                      "provider": S_STR, "model": S_STR, "licence": S_STR},
                                     ["name", "consent_confirmed", "consent_statement", "purpose"]),
                                 obj({"profile": S_DICT}), timeout_s=15),
    "voice_profile_rename": _cap("voice_profile_rename", "Rename local voice profile", "write", "instant",
                                 obj({"profile_id": S_STR, "name": S_STR}, ["profile_id", "name"]),
                                 obj({"profile": S_DICT}), timeout_s=15),
    "voice_profile_delete": _cap("voice_profile_delete", "Delete local voice profile", "write", "instant",
                                 obj({"profile_id": S_STR}, ["profile_id"]),
                                 obj({"deleted": S_BOOL}), timeout_s=15),
}

CAPABILITY_MANIFEST = {
    "manifest_version": MANIFEST_VERSION,
    "protocol_version": PROTOCOL_VERSION,
    "api_version": API_VERSION,
    "transport": "stdio",
    "read_only_by_default": True,
    "destructive_tools_exposed": False,
    "error_codes": list(ERROR_CODES),
    "capabilities": CAPABILITIES,
}


def validate_manifest(manifest: dict = CAPABILITY_MANIFEST) -> dict:
    """Validate manifest structure and every capability's JSON Schema."""
    assert manifest["manifest_version"] == MANIFEST_VERSION
    assert manifest["protocol_version"] == PROTOCOL_VERSION
    for cid, cap in manifest["capabilities"].items():
        assert cap["id"] == cid
        assert cap["permission"] in ("read", "write")
        assert cap["resource"] in ("instant", "job")
        assert cap["timeout_s"] > 0
        jsonschema.Draft202012Validator.check_schema(cap["input_schema"])
        jsonschema.Draft202012Validator.check_schema(cap["output_schema"])
        for code in cap["error_codes"]:
            assert code in ERROR_CODES
    return manifest


def validate_input(capability_id: str, args: dict) -> dict:
    cap = CAPABILITIES.get(capability_id)
    if not cap:
        raise KeyError(capability_id)
    jsonschema.validate(args, cap["input_schema"])
    return args


def validate_output(capability_id: str, result: dict) -> dict:
    cap = CAPABILITIES[capability_id]
    jsonschema.validate(result, cap["output_schema"])
    return result
