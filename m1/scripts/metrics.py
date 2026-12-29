#!/usr/bin/env python3
"""WER / CER with lightweight Arabic + Latin normalization for M1 ASR bake-off."""
from __future__ import annotations

import re
import unicodedata


def normalize(text: str, lang: str = "en") -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    if lang in ("ar", "ary"):
        # Remove diacritics/tatweel, unify Arabic orthographic variants
        text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
        for ch in ("\u0622", "\u0623", "\u0625", "\u0627"):
            text = text.replace(ch, "\u0627")
        text = text.replace("\u0649", "\u064a").replace("\u0629", "\u0647")
        text = re.sub(r"[\u0600-\u06ff]?", "", text)
        # Keep Arabic letters, digits, Latin letters and whitespace
        text = re.sub(r"[^\u0627-\u064a0-9a-z\s]", " ", text)
    else:
        text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def levenshtein(a: list[str] | str, b: list[str] | str) -> int:
    if a == b:
        return 0
    if len(a) == 0:
        return len(b)
    if len(b) == 0:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def wer_cer(reference: str | None, hypothesis: str, lang: str = "en") -> dict:
    if reference is None:
        return {"wer": None, "cer": None, "note": "no exact reference; qualitative only"}
    r = normalize(reference, lang)
    h = normalize(hypothesis, lang)
    r_words, h_words = r.split(), h.split()
    wer = levenshtein(r_words, h_words) / max(1, len(r_words))
    cer = levenshtein(r, h) / max(1, len(r))
    return {"wer": round(wer, 4), "cer": round(cer, 4),
            "ref_chars": len(r), "hyp_chars": len(h),
            "ref_words": len(r_words), "hyp_words": len(h_words)}
