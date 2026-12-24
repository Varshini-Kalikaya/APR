"""Evidence selection (PROTOCOL 5.4).

- Pool: all programs that passed sanity, ``original`` variant only, NORMALISED code (5.1).
- Retriever: ``TfidfVectorizer(token_pattern=TOKEN_PATTERN)``, other settings default, fitted on the
  pool's buggy programs; similarity = cosine. Candidates for a target are all OTHER pool programs,
  ranked by similarity (descending), ties broken by program name (ascending).
- C1 matched: best-ranked program with the SAME reference primary fix type as the target.
- C2 random: uniformly random other program, from ``random.Random(seed)`` with
  ``seed = stable_seed(base_seed, program, "|C2")``, choosing from the others sorted by name.
- C3 mismatched: best-ranked program with a DIFFERENT reference primary fix type.
- Evidence is chosen ONCE per program from its original buggy code and reused for the renamed
  variant. ``is_top1`` = the evidence program is the overall top-1 of the ranking.
- If C1 or C3 does not exist for a program, the program is marked unavailable and skipped.
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.common import stable_seed

TOKEN_PATTERN = r"[A-Za-z_][A-Za-z_0-9]*|[^\sA-Za-z_0-9]"
CONDITIONS = ("C0", "C1", "C2", "C3")


@dataclass
class Evidence:
    """One evidence choice for a target program and condition."""
    condition: str
    program: str
    similarity: float
    is_top1: bool
    fixtype: str


def similarity_matrix(names: List[str], buggy_codes: List[str]) -> np.ndarray:
    """Cosine similarity between the TF-IDF vectors of the pool's buggy programs."""
    vec = TfidfVectorizer(token_pattern=TOKEN_PATTERN)
    X = vec.fit_transform(buggy_codes)  # rows are L2-normalised (default norm='l2')
    from sklearn.metrics.pairwise import cosine_similarity
    return cosine_similarity(X)


def ranking(target: str, names: List[str], sims: np.ndarray) -> List[Tuple[str, float]]:
    """Other programs ranked by similarity to ``target`` (desc), ties by name (asc)."""
    i = names.index(target)
    others = [(n, float(sims[i, j])) for j, n in enumerate(names) if n != target]
    return sorted(others, key=lambda t: (-round(t[1], 12), t[0]))


def choose_evidence(names: List[str], buggy_codes: List[str], fixtypes: Dict[str, str],
                    base_seed: int) -> Tuple[Dict[str, Dict[str, Evidence]], List[str]]:
    """Evidence per program and condition (C1-C3), plus the list of unavailable programs."""
    sims = similarity_matrix(names, buggy_codes)
    out: Dict[str, Dict[str, Evidence]] = {}
    unavailable: List[str] = []
    for t in names:
        ranked = ranking(t, names, sims)
        top1 = ranked[0][0]
        same = next(((n, s) for n, s in ranked if fixtypes[n] == fixtypes[t]), None)
        diff = next(((n, s) for n, s in ranked if fixtypes[n] != fixtypes[t]), None)
        if same is None or diff is None:
            unavailable.append(t)
            continue
        others = sorted(n for n in names if n != t)
        rnd = random.Random(stable_seed(base_seed, t, "|C2")).choice(others)
        sim = dict(ranked)
        choice = {"C1": same[0], "C2": rnd, "C3": diff[0]}
        out[t] = {c: Evidence(c, p, sim[p], p == top1, fixtypes[p]) for c, p in choice.items()}
        # Protocol assertions (5.4).
        assert all(e.program != t for e in out[t].values()), f"leave-one-out violated for {t}"
        assert out[t]["C1"].fixtype == fixtypes[t] and out[t]["C3"].fixtype != fixtypes[t]
        assert out[t]["C1"].program != out[t]["C3"].program
        assert out[t]["C1"].is_top1 != out[t]["C3"].is_top1, f"top-1 must be C1 xor C3 for {t}"
    return out, unavailable


def evidence_table(ev: Dict[str, Dict[str, Evidence]]) -> List[Dict[str, object]]:
    """Flat rows (program + Evidence fields) for logging and JSON output."""
    return [{"target": t, **asdict(e)} for t, conds in ev.items() for e in conds.values()]
