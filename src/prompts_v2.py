"""Prompts of the second study (PROTOCOL_V2 5.2, 5.4). ``prompts.user_prompt`` is never changed:
every v2 prompt is built FROM its output by one exactly-located insertion or removal.

- B_C0 / B_C1 / B_C3 and S_ZERO / S_ONE / S_WIDE / S_STYLE: ``user_prompt(shown, summary, eb, ef)``
  with the halves of 5.2 (B_*: the first study's C1 / C3 evidence; S_*: ``scope_halves``).
- B_NT: the neutral block ``Here is some text:\\n--- text ---\\n{text}\\n`` inserted where the
  evidence block goes (right after the first line).
- B_KEEP: the line ``Keep as much of the original code as possible.`` inserted on its own line just
  before ``Return the complete corrected program``.
- B_C0_MUST / B_C3_MUST (Stage 3): the B_C0 / B_C3 prompt with the line ``The program definitely
  contains a bug. You must change it.`` inserted on its own line just before ``Return the complete
  corrected program`` (the same place as the B_KEEP line).
- A_C0 / A_C3: ``Failing test summary:\\n{summary}\\n\\n`` removed; nothing else changes. Correct
  targets show the reference program and are otherwise worded identically.

Token lengths use the pinned Qwen2.5-Coder ``tokenizer.json`` (byte-identical for the 1.5B and the
7B-AWQ revisions in config.yaml), counted on the block text alone, without special tokens.
Neutral text for a program: the sentences of data/neutral_text.txt from a seeded start sentence
(``random.Random(stable_seed(42, program, "|NT"))``), wrapping around, cut at the word count whose
block length is closest to the program's C3 block (first such count); |difference| <= 3 asserted.
"""
from __future__ import annotations

import hashlib
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.common import ROOT, stable_seed
from src.prompts import _EVIDENCE, _HEAD, user_prompt

TOKENIZER_PATH = ROOT / "data" / "tokenizers" / "qwen2.5-coder" / "tokenizer.json"
TOKENIZER_SHA256 = "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539"
TOKENIZER_SOURCE = ("Qwen/Qwen2.5-Coder-1.5B-Instruct", "2e1fd397ee46e1388853d2af2c993145b0f1098a")
NEUTRAL_PATH = ROOT / "data" / "neutral_text.txt"
NEUTRAL_BLOCK = "Here is some text:\n--- text ---\n{text}\n"
NEUTRAL_BANNED = ("bug", "fix", "error", "wrong", "correct", "change", "keep", "small", "large")
KEEP_SENTENCE = "Keep as much of the original code as possible."
MUST_SENTENCE = "The program definitely contains a bug. You must change it."
RETURN_LINE = "Return the complete corrected program"
MATCH_TOLERANCE = 3
NT_SEED = 42

B_CONDITIONS = ("B_C0", "B_C1", "B_C3", "B_NT", "B_KEEP")
S_CONDITIONS = ("S_ZERO", "S_ONE", "S_WIDE", "S_STYLE", "S_MID")
A_CONDITIONS = ("A_C0", "A_C3")
MUST_CONDITIONS = ("B_C0_MUST", "B_C3_MUST")


# =========================================================================== tokens

@lru_cache(maxsize=1)
def tokenizer():
    """The pinned tokenizer (downloaded once into data/tokenizers/ if missing; sha256 checked)."""
    from tokenizers import Tokenizer
    if not TOKENIZER_PATH.exists():
        import shutil
        from huggingface_hub import hf_hub_download
        repo, rev = TOKENIZER_SOURCE
        got = hf_hub_download(repo, "tokenizer.json", revision=rev)
        TOKENIZER_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(got, TOKENIZER_PATH)
    digest = hashlib.sha256(TOKENIZER_PATH.read_bytes()).hexdigest()
    if digest != TOKENIZER_SHA256:
        raise SystemExit(f"{TOKENIZER_PATH}: sha256 {digest}, pinned {TOKENIZER_SHA256}")
    return Tokenizer.from_file(str(TOKENIZER_PATH))


def token_len(text: str) -> int:
    """Number of tokens of ``text`` under the pinned tokenizer, no special tokens."""
    return len(tokenizer().encode(text, add_special_tokens=False).ids)


# =========================================================================== blocks

def evidence_block(evidence_buggy: str, evidence_fixed: str) -> str:
    """The first study's example block (5.5), exactly as ``user_prompt`` inserts it."""
    return _EVIDENCE.format(evidence_buggy=evidence_buggy, evidence_fixed=evidence_fixed)


def scope_halves(cond: str, donor: Dict[str, str], vers: Dict[str, Any]) -> Tuple[str, str]:
    """("buggy" half, "fixed" half) of an S condition (5.2) for one donor.
    ``donor``: buggy / fixed normalised code; ``vers``: style_buggy / wide_fixed / mid_fixed
    (src.donors). S_MID (N1, descriptive only) = donor's buggy -> fixed with rule 1 alone."""
    if cond == "S_ZERO":
        return donor["fixed"], donor["fixed"]
    if cond == "S_ONE":
        return donor["buggy"], donor["fixed"]
    if cond == "S_WIDE":
        return donor["buggy"], vers["wide_fixed"]
    if cond == "S_STYLE":
        return vers["style_buggy"], vers["wide_fixed"]
    if cond == "S_MID":
        return donor["buggy"], vers["mid_fixed"]
    raise ValueError(cond)


@lru_cache(maxsize=1)
def neutral_words() -> Tuple[Tuple[str, ...], ...]:
    """Sentences of data/neutral_text.txt, each a tuple of words (whitespace split)."""
    text = NEUTRAL_PATH.read_text(encoding="utf-8")
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if s]
    return tuple(tuple(s.split()) for s in sentences)


def neutral_text(program: str, target_tokens: int) -> Tuple[str, int, int]:
    """(text, start sentence, block tokens): the neutral text of ``program`` whose block length is
    closest to ``target_tokens`` (see module docstring)."""
    sents = neutral_words()
    start = random.Random(stable_seed(NT_SEED, program, "|NT")).randrange(len(sents))
    words: List[str] = []
    i = start
    while len(words) < 4 * target_tokens + 50:  # always far more words than needed
        words.extend(sents[i % len(sents)])
        i += 1
    best: Optional[Tuple[int, int]] = None  # (|diff|, k)
    for k in range(1, len(words) + 1):
        n = token_len(NEUTRAL_BLOCK.format(text=" ".join(words[:k])))
        if best is None or abs(n - target_tokens) < best[0]:
            best = (abs(n - target_tokens), k)
        if n > target_tokens + MATCH_TOLERANCE:
            break
    assert best is not None and best[0] <= MATCH_TOLERANCE, f"{program}: no neutral text within 3 tokens"
    text = " ".join(words[:best[1]])
    return text, start, token_len(NEUTRAL_BLOCK.format(text=text))


# =========================================================================== prompts

def _insert_once(text: str, anchor: str, insert: str) -> str:
    """Insert ``insert`` right before the single occurrence of ``anchor``."""
    assert text.count(anchor) == 1, f"anchor {anchor!r} must occur exactly once"
    i = text.index(anchor)
    return text[:i] + insert + text[i:]


def v2_prompt(cond: str, shown_code: str, test_summary: str, evidence_buggy: Optional[str] = None,
              evidence_fixed: Optional[str] = None, neutral: Optional[str] = None) -> str:
    """The user message of one v2 condition (module docstring)."""
    if cond in ("B_C0", "A_C0", "B_KEEP", "B_NT", "B_C0_MUST"):
        assert evidence_buggy is None and evidence_fixed is None
    elif cond in ("B_C1", "B_C3", "A_C3", "B_C3_MUST") + S_CONDITIONS:
        assert evidence_buggy is not None and evidence_fixed is not None
    else:
        raise ValueError(f"unknown condition {cond}")
    base = user_prompt(shown_code, test_summary, evidence_buggy, evidence_fixed)
    if cond == "B_NT":
        assert neutral is not None and base.startswith(_HEAD)
        return _HEAD + NEUTRAL_BLOCK.format(text=neutral) + base[len(_HEAD):]
    if cond == "B_KEEP":
        return _insert_once(base, RETURN_LINE, KEEP_SENTENCE + "\n")
    if cond in MUST_CONDITIONS:
        return _insert_once(base, RETURN_LINE, MUST_SENTENCE + "\n")
    if cond in A_CONDITIONS:
        part = "Failing test summary:\n" + test_summary + "\n\n"
        assert base.count(part) == 1
        return base.replace(part, "", 1)
    return base
