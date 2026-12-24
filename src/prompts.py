"""Prompt construction (PROTOCOL 5.5).

The user message is identical across conditions except for the evidence block, which is present
only for C1-C3. The [ONLY] and [END ONLY] markers of the protocol are never sent. The system
message is fixed. The chat template is applied by the tokenizer at generation time
(``chat_messages`` gives the message list).
"""
from __future__ import annotations

import ast
import re
from typing import Dict, List, Optional

SYSTEM_MESSAGE = "You are a helpful coding assistant."
FENCE = "```"

_HEAD = "You are fixing a bug in a Python program.\n"
_EVIDENCE = (
    "Here is an example of a bug fix from another program:\n"
    "--- buggy ---\n"
    "{evidence_buggy}\n"
    "--- fixed ---\n"
    "{evidence_fixed}\n"
)
_TAIL = (
    "Program to fix:\n"
    "{buggy_code}\n"
    "\n"
    "Failing test summary:\n"
    "{test_summary}\n"
    "\n"
    "Return the complete corrected program in a single " + FENCE + "python block. No explanation."
)


def user_prompt(buggy_code: str, test_summary: str, evidence_buggy: Optional[str] = None,
                evidence_fixed: Optional[str] = None) -> str:
    """5.5 user message. Pass both evidence fields for C1-C3, neither for C0."""
    if (evidence_buggy is None) != (evidence_fixed is None):
        raise ValueError("give both evidence_buggy and evidence_fixed, or neither")
    text = _HEAD
    if evidence_buggy is not None:
        text += _EVIDENCE.format(evidence_buggy=evidence_buggy, evidence_fixed=evidence_fixed)
    return text + _TAIL.format(buggy_code=buggy_code, test_summary=test_summary)


_FENCED_PY = re.compile(r"```python[ \t]*\r?\n(.*?)```", re.DOTALL)


def extract_code(raw_text: str) -> str:
    """5.6: the content of the LAST complete ```python fenced block; the whole text if none.

    The opening fence must be exactly ```python (lower case) followed by a newline, and the block
    must be closed. An unclosed block (e.g. cut off by max_new_tokens) is not a block, so the whole
    text is returned, and it will normally fail to parse.
    """
    blocks = _FENCED_PY.findall(raw_text or "")
    return blocks[-1] if blocks else (raw_text or "")


def parse_ok(code: str) -> bool:
    """5.6: ``ast.parse`` succeeds."""
    try:
        ast.parse(code)
        return True
    except (SyntaxError, ValueError):
        return False


def chat_messages(user_text: str) -> List[Dict[str, str]]:
    """Messages for ``tokenizer.apply_chat_template``: fixed system message + user message."""
    return [{"role": "system", "content": SYSTEM_MESSAGE}, {"role": "user", "content": user_text}]
