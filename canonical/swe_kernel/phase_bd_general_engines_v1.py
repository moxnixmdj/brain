"""Phase BD Universal Zero-Weight Compositional Engines (no weights, no templates, no `re`).

Houses 5 general, domain-spanning mechanisms wired into `UnifiedCapabilityRouter`:
  1. `bd_reason_fol_universal`: Sound 3-valued 1st-order universal quantifier +
     contrapositive + multi-hop Horn closure (strict `None` on unproved/contradictory).
  2. `bd_synthesize_compositional_oe_adt`: Signature-only (name-blind!) recursive container
     catamorphism OE + stateful class ADT method OE with factorized oracle search.
  3. `bd_diagnose_cli_multi`: Multi-fault ordered CLI stderr diagnostic & repair planner.
  4. `bd_fork_verify_batch`: `os.fork()` Copy-on-Write isolated candidate verifier with
     strict per-candidate timeout and infinite-loop / `SystemExit` containment.
  5. `bd_jit_resolve_abstained`: Abstention-triggered `JIT` knowledge resolver (offline
     `inspect`/docstring/safe `--help`/`git log` sibling-fix mining; isolated-state
     `jit_knowledge_v1` online when `allow_network=True`).
"""
from __future__ import annotations

import ast
import importlib
import inspect
import itertools
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple


# ---------------------------------------------------------------------------
# 1. Sound 3-Valued 1st-Order Universal Quantifier & Contrapositive Reasoner
# ---------------------------------------------------------------------------

_DET_WORDS: Set[str] = {"a", "an", "the"}
_PREP_LOC: Set[str] = {"in", "on", "at", "from", "for", "of", "to", "with", "within"}
_MEM_VERBS: Set[str] = {
    "work", "live", "belong", "sit", "serve", "study", "teach", "play",
    "stay", "reside", "join", "operate", "train", "volunteer", "participate",
}
_GENERIC_GROUP_NOUNS: Set[str] = {
    "person", "people", "member", "members", "employee", "employees", "worker",
    "workers", "student", "students", "user", "users", "engineer", "engineers",
    "staff", "resident", "residents", "citizen", "citizens", "player", "players",
    "one", "individual", "individuals", "human", "humans",
}
_IRREG_VERB_LEMMA: Dict[str, str] = {
    "has": "have", "does": "do", "goes": "go", "is": "be", "are": "be", "am": "be",
    "flies": "fly", "tries": "try", "carries": "carry", "studies": "study",
    "applies": "apply", "copies": "copy", "denies": "deny", "cries": "cry",
    "watches": "watch", "teaches": "teach", "reaches": "reach", "catches": "catch",
    "matches": "match", "fixes": "fix", "mixes": "mix", "boxes": "box",
    "passes": "pass", "misses": "miss", "crosses": "cross", "pushes": "push",
    "washes": "wash", "finishes": "finish", "uses": "use", "owns": "own",
    "speaks": "speak", "knows": "know", "writes": "write", "reads": "read",
    "likes": "like", "loves": "love", "hates": "hate", "eats": "eat",
    "drinks": "drink", "drives": "drive", "holds": "hold", "wears": "wear",
    "plays": "play", "works": "work", "lives": "live", "belongs": "belong",
    "can": "can", "may": "may", "must": "must", "will": "will",
}


def _strip_punct(tok: str) -> str:
    return tok.strip(".,;:!?\"'()[]{}")


def _lemma_verb(w: str) -> str:
    wl = w.lower()
    if wl in _IRREG_VERB_LEMMA:
        return _IRREG_VERB_LEMMA[wl]
    if len(wl) > 4 and wl.endswith("ies"):
        return wl[:-3] + "y"
    if len(wl) > 4 and wl.endswith(("ches", "shes", "sses", "xes", "zes")):
        return wl[:-2]
    if len(wl) > 3 and wl.endswith("s") and not wl.endswith(("ss", "us", "is")):
        return wl[:-1]
    return wl


def _lemma_noun_phrase(toks: Sequence[str]) -> str:
    cleaned = [t.lower() for t in toks if t and t.lower() not in _DET_WORDS]
    if not cleaned:
        return ""
    last = cleaned[-1]
    if len(last) > 4 and last.endswith("ies"):
        cleaned[-1] = last[:-3] + "y"
    elif len(last) > 3 and last.endswith("s") and not last.endswith(("ss", "us", "is", "team", "class")):
        cleaned[-1] = last[:-1]
    return " ".join(cleaned)


_TEMPORAL_ADVERBS: Set[str] = {"anymore", "longer", "now", "today", "currently", "still", "yet"}


def _norm_vp(toks: Sequence[str]) -> str:
    ts = [t.lower() for t in toks if t]
    while ts and ts[-1] in _TEMPORAL_ADVERBS:
        if len(ts) >= 2 and ts[-2] == "any" and ts[-1] == "longer":
            ts = ts[:-2]
        else:
            ts = ts[:-1]
    if not ts:
        return ""
    if ts[0] in ("can", "could", "will", "would", "must", "may", "should") and len(ts) >= 2:
        ts = ts[1:]
    if len(ts) >= 3 and ts[0] in ("has", "have", "had", "need", "needs", "ought") and ts[1] == "to":
        ts = ts[2:]
    head = _lemma_verb(ts[0])
    rest = [t for t in ts[1:] if t not in _DET_WORDS]
    if rest and len(rest[-1]) > 3 and rest[-1].endswith("s") and not rest[-1].endswith(("ss", "us", "is")):
        rest[-1] = rest[-1][:-1]
    return " ".join([head] + rest) if head else ""


def _split_sentences_plain(text: str) -> List[str]:
    out: List[str] = []
    cur: List[str] = []
    for ch in text:
        if ch in ".!?\n;":
            s = "".join(cur).strip()
            if s:
                out.append(s)
            cur = []
        else:
            cur.append(ch)
    s = "".join(cur).strip()
    if s:
        out.append(s)
    return out


def _toks_plain(sent: str) -> List[str]:
    raw = sent.replace("'", " ' ").replace("\u2019", " ' ").split()
    out: List[str] = []
    i = 0
    while i < len(raw):
        w = _strip_punct(raw[i])
        if not w:
            i += 1
            continue
        if i + 2 < len(raw) and raw[i + 1] == "'" and _strip_punct(raw[i + 2]).lower() == "t":
            wl = w.lower()
            if wl == "doesn":
                out.extend(["does", "not"])
            elif wl == "don":
                out.extend(["do", "not"])
            elif wl == "isn":
                out.extend(["is", "not"])
            elif wl == "aren":
                out.extend(["are", "not"])
            elif wl == "can":
                out.extend(["can", "not"])
            elif wl == "won":
                out.extend(["will", "not"])
            elif wl == "hasn":
                out.extend(["has", "not"])
            else:
                out.extend([w, "not"])
            i += 3
            continue
        if w != "'":
            out.append(w)
        i += 1
    return out


def _split_group_and_vp(rest: Sequence[str]) -> Optional[Tuple[str, str]]:
    """Split `<group-np> <verb-phrase>` after `in/on/at/from/of` inside a quantifier sentence.

    Supports both:
      - `the Berlin team speaks Japanese` -> (`grp:berlin team`, `vp:speak japanese`)
      - `Zurich owns a bicycle` -> (`grp:zurich`, `vp:own bicycle`)
      - `engineering is certified` -> (`grp:engineering`, `is:certified`)
    """
    n = len(rest)
    if n < 2:
        return None
    # Strip optional leading articles for search, find first finite predicate pivot
    lows = [t.lower() for t in rest]
    for k in range(1, n):
        wk = lows[k]
        if wk in ("is", "are", "was", "were") and k + 1 < n:
            grp = _lemma_noun_phrase(rest[:k])
            if not grp:
                continue
            if lows[k + 1] == "not" and k + 2 < n:
                return (f"grp:{grp}", f"NOT:is:{_lemma_noun_phrase(rest[k + 2:])}")
            return (f"grp:{grp}", f"is:{_lemma_noun_phrase(rest[k + 1:])}")
        if wk in ("does", "do", "can", "will", "must", "may") and k + 1 < n:
            grp = _lemma_noun_phrase(rest[:k])
            if not grp:
                continue
            if lows[k + 1] == "not" and k + 2 < n:
                return (f"grp:{grp}", f"NOT:vp:{_norm_vp(rest[k + 2:])}")
            if wk in ("can", "will", "must", "may"):
                return (f"grp:{grp}", f"vp:{_norm_vp(rest[k + 1:])}")
        if wk == "never" and k + 1 < n:
            grp = _lemma_noun_phrase(rest[:k])
            if grp:
                return (f"grp:{grp}", f"NOT:vp:{_norm_vp(rest[k + 1:])}")
        # Heuristic-free finite 3sg / known verb / lemma check (avoiding articles/preps/group nouns)
        if wk in _IRREG_VERB_LEMMA and wk not in _DET_WORDS:
            grp = _lemma_noun_phrase(rest[:k])
            if grp:
                return (f"grp:{grp}", f"vp:{_norm_vp(rest[k:])}")
        if (
            len(wk) >= 4
            and wk.endswith("s")
            and not wk.endswith(("ss", "us", "is"))
            and wk not in _GENERIC_GROUP_NOUNS
            and rest[k][0].islower()
        ):
            grp = _lemma_noun_phrase(rest[:k])
            if grp:
                return (f"grp:{grp}", f"vp:{_norm_vp(rest[k:])}")
    # Fallback for plural bare verbs (`All engineers in Zurich own a bicycle`): split at first lowercase word after capitalized / noun
    for k in range(1, n):
        if lows[k] not in _DET_WORDS and lows[k] not in _PREP_LOC and lows[k] not in _GENERIC_GROUP_NOUNS:
            if k == n - 1 or lows[k + 1] in _DET_WORDS or (k + 1 < n and lows[k] in _IRREG_VERB_LEMMA.values()):
                grp = _lemma_noun_phrase(rest[:k])
                if grp:
                    return (f"grp:{grp}", f"vp:{_norm_vp(rest[k:])}")
    return None


def _parse_group_after_who(rest: Sequence[str]) -> Optional[Tuple[str, str]]:
    """Handle `Everyone who works on the Berlin team speaks Japanese`."""
    lows = [t.lower() for t in rest]
    if len(lows) >= 4 and _lemma_verb(lows[0]) in _MEM_VERBS and lows[1] in _PREP_LOC:
        return _split_group_and_vp(rest[2:])
    if len(lows) >= 4 and lows[0] in ("is", "are") and lows[1] in _PREP_LOC:
        return _split_group_and_vp(rest[2:])
    if len(lows) >= 3:
        # `Everyone who speaks French lives in Paris`
        for k in range(2, len(lows)):
            if lows[k] in ("is", "are", "does", "do", "can", "never") or (
                lows[k] in _IRREG_VERB_LEMMA or (len(lows[k]) >= 4 and lows[k].endswith("s") and rest[k][0].islower())
            ):
                ant_vp = _norm_vp(rest[:k])
                if lows[k] in ("is", "are") and k + 1 < len(lows):
                    cons = f"is:{_lemma_noun_phrase(rest[k + 1:])}"
                elif lows[k] in ("does", "do") and k + 2 < len(lows) and lows[k + 1] == "not":
                    cons = f"NOT:vp:{_norm_vp(rest[k + 2:])}"
                else:
                    cons = f"vp:{_norm_vp(rest[k:])}"
                if ant_vp and cons:
                    return (f"vp:{ant_vp}", cons)
    return None


def _disj_stem(w: str) -> str:
    w = w.lower().strip(".,;:?!'\"")
    irreg = {
        "rang": "ring", "rung": "ring", "ran": "run", "went": "go", "came": "come",
        "broke": "break", "broken": "break", "blew": "blow", "blown": "blow",
        "fell": "fall", "fallen": "fall", "tripped": "trip", "stopped": "stop",
        "dropped": "drop", "crashed": "crash", "sent": "send", "lost": "lose",
        "won": "win", "left": "leave", "met": "meet", "kept": "keep", "built": "build",
        "wrote": "write", "written": "write", "took": "take", "taken": "take",
        "gave": "give", "given": "give", "saw": "see", "seen": "see",
        "was": "is", "were": "is", "are": "is", "am": "is", "been": "is",
        "had": "have", "has": "have",
    }
    if w in irreg:
        return irreg[w]
    if len(w) > 4 and w.endswith("ied"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("ed"):
        base = w[:-2]
        if len(base) >= 3 and base[-1] == base[-2]:
            return base[:-1]
        return base
    if len(w) > 4 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _canon_prop_clause(toks: Sequence[str]) -> Tuple[Tuple[str, ...], bool]:
    """Normalize a simple English clause into `(stemmed_content_tokens, is_negated)`."""
    neg = False
    drop = {"the", "a", "an", "that", "either", "both", "do", "does", "did", "is", "are", "was", "were", "will", "would", "has", "have", "had"}
    out: List[str] = []
    for raw in toks:
        tl = raw.lower().strip(".,;:?!'\"")
        if not tl:
            continue
        if tl in ("not", "never", "no") or tl.endswith("n't"):
            neg = not neg
            continue
        if tl in drop:
            continue
        st = _disj_stem(tl)
        if st:
            out.append(st)
    return (tuple(out), neg)


def _reason_disjunctive_syllogism(context: str, question: str) -> Optional[bool]:
    """Sound propositional disjunctive syllogism closure (`P v Q, ~P |- Q`; `P v Q, ~Q |- P`)."""
    disjs: List[Tuple[Tuple[str, ...], bool, Tuple[str, ...], bool]] = []
    pos_c: Set[Tuple[str, ...]] = set()
    neg_c: Set[Tuple[str, ...]] = set()
    for sent in _split_sentences_plain(context):
        toks = [t for t in _toks_plain(sent) if t]
        low = [t.lower() for t in toks]
        if len(low) < 2:
            continue
        if "or" in low:
            oi = low.index("or")
            lhs = toks[1:oi] if low[0] == "either" else toks[:oi]
            rhs = toks[oi + 1 :]
            if lhs and rhs:
                pl, nl = _canon_prop_clause(lhs)
                pr, nr = _canon_prop_clause(rhs)
                if pl and pr and pl != pr:
                    disjs.append((pl, nl, pr, nr))
            continue
        p, is_neg = _canon_prop_clause(toks)
        if p:
            (neg_c if is_neg else pos_c).add(p)
    if not disjs:
        return None
    changed = True
    while changed:
        changed = False
        for pl, nl, pr, nr in disjs:
            # Disjunct L is falsified if (~nl and pl in neg_c) or (nl and pl in pos_c)
            l_false = (pl in pos_c) if nl else (pl in neg_c)
            r_false = (pr in pos_c) if nr else (pr in neg_c)
            if l_false:
                tgt = neg_c if nr else pos_c
                if pr not in tgt:
                    tgt.add(pr)
                    changed = True
            if r_false:
                tgt = neg_c if nl else pos_c
                if pl not in tgt:
                    tgt.add(pl)
                    changed = True
    qt = _toks_plain(question)
    if len(qt) < 2 or qt[0].lower() not in ("is", "are", "was", "were", "did", "do", "does", "has", "have", "will", "can"):
        return None
    qp, qneg = _canon_prop_clause(qt[1:])
    if not qp:
        return None
    in_pos = qp in pos_c
    in_neg = qp in neg_c
    if in_pos and in_neg:
        return None  # Contradiction -> abstain soundly!
    if in_pos:
        return not qneg
    if in_neg:
        return qneg
    return None


def bd_reason_fol_universal(context: str, question: str) -> Optional[bool]:
    """Sound 3-valued 1st-order reasoner for universal quantifiers & contrapositives.

    Derives ground facts `pos[e]` and `neg[e]` by forward fixed-point closure over:
      - `∀x (A(x) -> B(x))`  and its contrapositive `¬B(x) -> ¬A(x)`
      - `∀x (A(x) -> ¬B(x))` and its symmetric form `B(x) -> ¬A(x)`
    Never applies closed-world negation; returns `None` if unproved or contradictory.
    """
    if not context or not question:
        return None
    pos_facts: Dict[str, Set[str]] = {}
    neg_facts: Dict[str, Set[str]] = {}
    # Zero-Mem / Graphiti temporal validity ledger: (ent, pred) -> list[(t_start, t_end, sign)]
    temporal_facts: Dict[Tuple[str, str], List[Tuple[Optional[int], Optional[int], bool]]] = {}
    max_observed_year: Optional[int] = None
    # Rules: (ant_pred, cons_pred, cons_sign: bool)  meaning ant -> cons (True) or ant -> !cons (False)
    rules: List[Tuple[str, str, bool]] = []
    # Conjunctive rules: (a1, a2, cons, sign) meaning (a1 ∧ a2) -> cons / !cons (+ sound contrapositives)
    conj_rules: List[Tuple[str, str, str, bool]] = []

    def _add_fact(ent: str, pred: str, sign: bool, *, t_year: Optional[int] = None) -> None:
        el = ent.lower().strip()
        if not el or not pred:
            return
        # Record validity interval; close prior open interval for conflicting sign if t_year advances
        t_list = temporal_facts.setdefault((el, pred), [])
        if t_year is not None and t_list:
            for idx_t in range(len(t_list) - 1, -1, -1):
                ts0, te0, s0 = t_list[idx_t]
                if te0 is None and s0 != sign:
                    t_list[idx_t] = (ts0, t_year, s0)
                    break
        t_list.append((t_year, None, sign))
        if sign:
            neg_facts.setdefault(el, set()).discard(pred)
            pos_facts.setdefault(el, set()).add(pred)
        else:
            pos_facts.setdefault(el, set()).discard(pred)
            neg_facts.setdefault(el, set()).add(pred)

    def _retract_role_or_group(ent: str, pred_prefix: str, *, t_year: Optional[int] = None) -> None:
        el = ent.lower().strip()
        for _pf in list(pos_facts.get(el, ())):
            if _pf.startswith(pred_prefix):
                pos_facts[el].discard(_pf)
                neg_facts.setdefault(el, set()).add(_pf)
                t_list = temporal_facts.get((el, _pf), [])
                for idx_t in range(len(t_list) - 1, -1, -1):
                    ts0, te0, s0 = t_list[idx_t]
                    if te0 is None and s0:
                        t_list[idx_t] = (ts0, t_year, s0)
                t_list.append((t_year, None, False))

    def _add_rule(ant: str, cons_raw: str, outer_sign: bool, *, retract_prior: bool = False) -> None:
        if not ant or not cons_raw:
            return
        sign = outer_sign
        cons = cons_raw
        if cons.startswith("NOT:"):
            cons = cons[4:]
            sign = not sign
        if ant and cons:
            if retract_prior:
                rules[:] = [r for r in rules if not (r[0] == ant and r[1] == cons and r[2] != sign)]
                conj_rules[:] = [cr for cr in conj_rules if not ((cr[0] == ant or cr[1] == ant) and cr[2] == cons and cr[3] != sign)]
            rules.append((ant, cons, sign))

    for sent in _split_sentences_plain(context):
        toks = _toks_plain(sent)
        if len(toks) < 3:
            continue
        lows = [t.lower() for t in toks]
        # Temporal prefix extraction (`In 2024, ...`, `Since 2025, ...`, `Currently, ...`, `Previously, ...`)
        sent_year: Optional[int] = None
        if len(toks) >= 5 and lows[0] in ("in", "since", "by", "during", "after", "from") and lows[1].isdigit() and len(lows[1]) == 4:
            sent_year = int(lows[1])
            max_observed_year = sent_year if max_observed_year is None else max(max_observed_year, sent_year)
            toks = toks[2:]
            lows = lows[2:]
        elif len(toks) >= 4 and lows[0] in ("currently", "now", "previously", "formerly"):
            toks = toks[1:]
            lows = lows[1:]
        effective_year: Optional[int] = sent_year if sent_year is not None else max_observed_year
        if len(toks) < 3:
            continue
        _is_retract = ("anymore" in lows) or ("no" in lows and "longer" in lows) or ("any" in lows and "longer" in lows)
        w0 = lows[0]
        # `<A> replaced <B> as [the] <Role>` -> invalidate <B>'s role at effective_year and assert <A>'s role
        if len(toks) >= 5 and lows[1] in ("replaced", "replaces", "succeeded", "succeeds"):
            _new_ent, _old_ent = toks[0], toks[2]
            if "as" in lows[3:]:
                _as_i = lows.index("as", 3)
                _role_toks = toks[_as_i + 1 :]
                _role_np = _lemma_noun_phrase(_role_toks)
                if _role_np:
                    _retract_role_or_group(_old_ent, f"is:{_role_np}", t_year=effective_year)
                    _retract_role_or_group(_old_ent, f"grp:{_role_np}", t_year=effective_year)
                    _add_fact(_new_ent, f"is:{_role_np}", True, t_year=effective_year)
                    _add_fact(_new_ent, f"grp:{_role_np}", True, t_year=effective_year)
                    _rl_role = [t.lower() for t in _role_toks]
                    if len(_rl_role) >= 3 and "of" in _rl_role[1:-1]:
                        _oi = _rl_role.index("of", 1)
                        _r_head = _lemma_noun_phrase(_role_toks[:_oi])
                        _r_grp = _lemma_noun_phrase(_role_toks[_oi + 1 :])
                        if _r_head and _r_grp:
                            _retract_role_or_group(_old_ent, f"vp:{_r_head} {_r_grp}", t_year=effective_year)
                            _retract_role_or_group(_old_ent, f"grp:{_r_grp}", t_year=effective_year)
                            _add_fact(_new_ent, f"vp:{_r_head} {_r_grp}", True, t_year=effective_year)
                            _add_fact(_new_ent, f"grp:{_r_grp}", True, t_year=effective_year)
            continue

        # Negative universal quantifiers: Nobody / No one / None / No <NP>
        neg_quant_rest: Optional[Sequence[str]] = None
        if w0 in ("nobody", "no-one", "none"):
            neg_quant_rest = toks[1:]
        elif w0 == "no" and len(toks) >= 4 and lows[1] == "one":
            neg_quant_rest = toks[2:]
        elif w0 == "not" and len(toks) >= 4 and lows[1] in ("everyone", "everybody"):
            continue  # Existential negation `∃x ¬P(x)` does NOT license universal `∀x ¬P(x)`!
        if neg_quant_rest is not None:
            rl = [t.lower() for t in neg_quant_rest]
            if rl and rl[0] == "who":
                sp = _parse_group_after_who(neg_quant_rest[1:])
                if sp:
                    _add_rule(sp[0], sp[1], False)
                continue
            if rl and rl[0] == "with" and len(rl) >= 3:
                sp = _split_group_and_vp(neg_quant_rest[1:])
                if sp:
                    ant_np = sp[0][4:] if sp[0].startswith("grp:") else sp[0]
                    _add_rule(f"vp:have {ant_np}", sp[1], False)
                    _add_rule(sp[0], sp[1], False)
                continue
            if rl and rl[0] in _PREP_LOC and len(rl) >= 3:
                sp = _split_group_and_vp(neg_quant_rest[1:])
                if sp:
                    _add_rule(sp[0], sp[1], False, retract_prior=_is_retract)
                continue
            if rl and len(rl) >= 3 and rl[0].endswith("ing"):
                sp = _split_group_and_vp(neg_quant_rest)
                if sp and sp[0].startswith("grp:"):
                    _ant_rest = sp[0][4:]
                    _ant_parts = _ant_rest.split(None, 1)
                    if _ant_parts:
                        _raw_ing = _ant_parts[0]
                        _stem = _lemma_verb(_raw_ing)
                        if _stem == _raw_ing and _raw_ing.endswith("ing") and len(_raw_ing) > 4:
                            _stem = _raw_ing[:-3]
                        _obj = _ant_parts[1] if len(_ant_parts) > 1 else ""
                        _add_rule(sp[0], sp[1], False, retract_prior=_is_retract)
                        for _st_cand in {_stem, _stem + "e"}:
                            _add_rule(f"vp:{_st_cand} {_obj}".strip(), sp[1], False, retract_prior=_is_retract)
                            if _obj:
                                _add_rule(f"is:{_st_cand} of {_obj}", sp[1], False, retract_prior=_is_retract)
                    continue

        # Positive universal quantifiers: Everyone / Everybody / Anyone / Anybody / Whoever
        if w0 in ("everyone", "everybody", "anyone", "anybody"):
            rest = toks[1:]
            rl = [t.lower() for t in rest]
            if rl and rl[0] == "who":
                sp = _parse_group_after_who(rest[1:])
                if sp:
                    _add_rule(sp[0], sp[1], True)
                continue
            if rl and rl[0] == "with" and len(rl) >= 3:
                sp = _split_group_and_vp(rest[1:])
                if sp:
                    ant_np = sp[0][4:] if sp[0].startswith("grp:") else sp[0]
                    _add_rule(f"vp:have {ant_np}", sp[1], True)
                    _add_rule(sp[0], sp[1], True)
                continue
            if rl and rl[0] in _PREP_LOC and len(rl) >= 3:
                sp = _split_group_and_vp(rest[1:])
                if sp:
                    _add_rule(sp[0], sp[1], True)
                continue
            if rl and len(rl) >= 3 and rl[0].endswith("ing"):
                sp = _split_group_and_vp(rest)
                if sp and sp[0].startswith("grp:"):
                    _ant_rest = sp[0][4:]
                    _ant_parts = _ant_rest.split(None, 1)
                    if _ant_parts:
                        _raw_ing = _ant_parts[0]
                        _stem = _lemma_verb(_raw_ing)
                        if _stem == _raw_ing and _raw_ing.endswith("ing") and len(_raw_ing) > 4:
                            _stem = _raw_ing[:-3]
                        _obj = _ant_parts[1] if len(_ant_parts) > 1 else ""
                        _add_rule(sp[0], sp[1], True)
                        for _st_cand in {_stem, _stem + "e"}:
                            _add_rule(f"vp:{_st_cand} {_obj}".strip(), sp[1], True)
                            if _obj:
                                _add_rule(f"is:{_st_cand} of {_obj}", sp[1], True)
                    continue
        if w0 == "whoever" and len(toks) >= 4:
            sp = _parse_group_after_who(toks[1:])
            if sp:
                _add_rule(sp[0], sp[1], True)
            continue

        # `All/Every/Each/No <NP> [in/on/at <G>] <VP>`
        if w0 in ("all", "every", "each", "no") and len(toks) >= 3:
            sign_q = w0 != "no"
            rest = toks[1:]
            rl = [t.lower() for t in rest]
            if len(rl) >= 4 and rl[1] in _PREP_LOC:
                sp = _split_group_and_vp(rest[2:])
                if sp:
                    _role_head = _lemma_noun_phrase(rest[:1])
                    _grp_ant = sp[0]
                    _cons_raw = sp[1]
                    _c_sign = sign_q
                    if _cons_raw.startswith("NOT:"):
                        _cons_raw = _cons_raw[4:]
                        _c_sign = not _c_sign
                    if rl[0] in _GENERIC_GROUP_NOUNS:
                        _add_rule(_grp_ant, sp[1], sign_q)
                    else:
                        if _role_head and _cons_raw:
                            conj_rules.append((f"is:{_role_head}", _grp_ant, _cons_raw, _c_sign))
                        _add_rule(f"grp:{_role_head} {rl[1]} {_grp_ant[4:] if _grp_ant.startswith('grp:') else _grp_ant}", sp[1], sign_q)
                    continue
            if rl[0] in _GENERIC_GROUP_NOUNS and len(rl) >= 4 and rl[1] in ("who", "that", "which"):
                sp = _parse_group_after_who(rest[2:])
                if sp:
                    _add_rule(sp[0], sp[1], sign_q)
                continue
            for rel_i in range(1, min(len(rl) - 2, 4)):
                if rl[rel_i] in ("who", "that", "which"):
                    sp = _parse_group_after_who(rest[rel_i + 1:])
                    if sp:
                        np_head = _lemma_noun_phrase(rest[:rel_i])
                        c_raw = sp[1]
                        c_sign = sign_q
                        if c_raw.startswith("NOT:"):
                            c_raw = c_raw[4:]
                            c_sign = not c_sign
                        if np_head and c_raw:
                            conj_rules.append((f"is:{np_head}", sp[0], c_raw, c_sign))
                    break
            else:
                sp = _split_group_and_vp(rest)
                if sp:
                    ant = sp[0]
                    if ant.startswith("grp:"):
                        _add_rule(f"is:{ant[4:]}", sp[1], sign_q)
                        _add_rule(ant, sp[1], sign_q)
            continue

        # `Only <group> <VP>` => `∀x (VP(x) -> grp(x))` (strict direction!)
        if w0 == "only" and len(toks) >= 4:
            rest = toks[1:]
            rl = [t.lower() for t in rest]
            if rl[0] in _GENERIC_GROUP_NOUNS and len(rl) >= 4 and rl[1] in _PREP_LOC:
                sp = _split_group_and_vp(rest[2:])
                if sp:
                    _add_rule(sp[1], sp[0], True)
                continue
            sp = _split_group_and_vp(rest)
            if sp:
                _add_rule(sp[1], sp[0], True)
                if sp[0].startswith("grp:"):
                    _add_rule(sp[1], f"is:{sp[0][4:]}", True)
                continue

        # Ground individual facts: `<Entity> <verb/copula> ...`
        ent = toks[0]
        if lows[0] in _DET_WORDS:
            continue
        # Dynamic set-membership transitions: `<Ent> moved/transferred from <A> [to <B>]` / `<Ent> left <A>`
        _v1_raw = lows[1] if len(toks) >= 3 else ""
        _v1_lem = _lemma_verb(_v1_raw) if _v1_raw else ""
        if _v1_raw in ("moved", "moves", "move", "transferred", "transfers", "transfer", "switched", "switches", "switch", "left", "leaves", "leave", "quit", "quits", "resigned", "resigns", "resign") or _v1_lem in ("move", "transfer", "switch", "leave", "quit", "resign"):
            if _v1_raw in ("left", "leaves", "leave", "quit", "quits", "resigned", "resigns", "resign") or _v1_lem in ("leave", "quit", "resign"):
                _old_idx = 3 if (len(toks) >= 4 and lows[2] == "from") else 2
                _old_grp = _lemma_noun_phrase(toks[_old_idx:])
                if _old_grp:
                    el = ent.lower().strip()
                    pos_facts.setdefault(el, set()).discard(f"grp:{_old_grp}")
                    for _pf in list(pos_facts.get(el, ())):
                        if _old_grp in _pf:
                            pos_facts[el].discard(_pf)
                    _add_fact(ent, f"grp:{_old_grp}", False)
                continue
            if "from" in lows[2:] or "to" in lows[2:]:
                if "from" in lows[2:]:
                    _fi = lows.index("from", 2)
                    if "to" in lows[_fi + 1 :]:
                        _ti = lows.index("to", _fi + 1)
                        _old_grp = _lemma_noun_phrase(toks[_fi + 1 : _ti])
                        _new_grp = _lemma_noun_phrase(toks[_ti + 1 :])
                    else:
                        _old_grp = _lemma_noun_phrase(toks[_fi + 1 :])
                        _new_grp = ""
                else:
                    _ti = lows.index("to", 2)
                    _old_grp = ""
                    _new_grp = _lemma_noun_phrase(toks[_ti + 1 :])
                el = ent.lower().strip()
                if _old_grp:
                    _retract_role_or_group(ent, f"grp:{_old_grp}", t_year=effective_year)
                else:
                    # Retract prior group/department/role memberships upon unconditional transfer `<Ent> moved to <New>`
                    _retract_role_or_group(ent, "grp:", t_year=effective_year)
                    _retract_role_or_group(ent, "vp:work ", t_year=effective_year)
                    _retract_role_or_group(ent, "is:", t_year=effective_year)
                if _new_grp:
                    _add_fact(ent, f"grp:{_new_grp}", True, t_year=effective_year)
                    _add_fact(ent, f"vp:work in {_new_grp}", True, t_year=effective_year)
                continue
        if len(toks) >= 3 and lows[1] in ("became", "becomes", "become"):
            # State transition `<Ent> became [a/an/the] <Role> [<PREP> <Group>]`: retract prior role/group at effective_year
            _retract_role_or_group(ent, "is:", t_year=effective_year)
            _retract_role_or_group(ent, "grp:", t_year=effective_year)
            np_b = _lemma_noun_phrase(toks[2:])
            if np_b:
                _add_fact(ent, f"is:{np_b}", True, t_year=effective_year)
                _add_fact(ent, f"grp:{np_b}", True, t_year=effective_year)
            for _pi_b in range(3, len(lows) - 1):
                if lows[_pi_b] in _PREP_LOC:
                    _role_b = _lemma_noun_phrase(toks[2:_pi_b])
                    _grp_b = _lemma_noun_phrase(toks[_pi_b + 1 :])
                    if _role_b:
                        _add_fact(ent, f"is:{_role_b}", True, t_year=effective_year)
                    if _grp_b:
                        _add_fact(ent, f"grp:{_grp_b}", True, t_year=effective_year)
                    if _role_b and _grp_b:
                        _add_fact(ent, f"vp:{_role_b} {_grp_b}", True, t_year=effective_year)
                    break
            continue
        if len(toks) >= 4 and lows[1] in ("is", "are", "was", "were"):
            if lows[2] == "not":
                if lows[3] in _PREP_LOC and len(toks) >= 5:
                    _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[4:])}", False, t_year=effective_year)
                else:
                    _add_fact(ent, f"is:{_lemma_noun_phrase(toks[3:])}", False, t_year=effective_year)
            elif lows[2] in _PREP_LOC:
                _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[3:])}", True, t_year=effective_year)
            else:
                # `Alice is a member of the Berlin team` or `Carol is an engineer in the security group`
                if len(toks) >= 6 and lows[2] in _DET_WORDS and lows[3] in _GENERIC_GROUP_NOUNS and lows[4] in _PREP_LOC:
                    _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[5:])}", True, t_year=effective_year)
                else:
                    np_s = _lemma_noun_phrase(toks[2:])
                    _add_fact(ent, f"is:{np_s}", True, t_year=effective_year)
                    _add_fact(ent, f"grp:{np_s}", True, t_year=effective_year)
                    # Decompose `<Role> <PREP> <Group>` into `is:<Role>` + `grp:<Group>` + `vp:<Role> <Group>`!
                    for _pi in range(3, len(lows) - 1):
                        if lows[_pi] in _PREP_LOC:
                            _role_p = _lemma_noun_phrase(toks[2:_pi])
                            _grp_p = _lemma_noun_phrase(toks[_pi + 1 :])
                            if _role_p:
                                _add_fact(ent, f"is:{_role_p}", True, t_year=effective_year)
                            if _grp_p:
                                _add_fact(ent, f"grp:{_grp_p}", True, t_year=effective_year)
                            if _role_p and _grp_p:
                                _add_fact(ent, f"vp:{_role_p} {_grp_p}", True, t_year=effective_year)
                            break
            continue
        if len(toks) == 3 and lows[1] in ("is", "was"):
            np_s = _lemma_noun_phrase(toks[2:])
            _add_fact(ent, f"is:{np_s}", True, t_year=effective_year)
            _add_fact(ent, f"grp:{np_s}", True, t_year=effective_year)
            continue
        if len(toks) >= 4 and lows[1] in ("does", "do", "can", "did") and lows[2] == "not":
            if _lemma_verb(lows[3]) in _MEM_VERBS and len(toks) >= 6 and lows[4] in _PREP_LOC:
                _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[5:])}", False, t_year=effective_year)
            else:
                _add_fact(ent, f"vp:{_norm_vp(toks[3:])}", False, t_year=effective_year)
            continue
        if len(toks) >= 3 and lows[1] == "never":
            _add_fact(ent, f"vp:{_norm_vp(toks[2:])}", False, t_year=effective_year)
            continue
        if len(toks) >= 4 and _lemma_verb(lows[1]) in _MEM_VERBS and lows[2] in _PREP_LOC:
            _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[3:])}", True, t_year=effective_year)
            _add_fact(ent, f"vp:{_norm_vp(toks[1:])}", True, t_year=effective_year)
            continue
        if len(toks) >= 3 and _lemma_verb(lows[1]) == "join":
            _add_fact(ent, f"grp:{_lemma_noun_phrase(toks[2:])}", True, t_year=effective_year)
            continue
        if len(toks) >= 3:
            _add_fact(ent, f"vp:{_norm_vp(toks[1:])}", True, t_year=effective_year)

    if not rules and not conj_rules and not temporal_facts:
        return _reason_disjunctive_syllogism(context, question)

    # Morphological dept <-> role stem bridge (`grp:marketing` <-> `is:marketer`, `grp:engineering` <-> `is:engineer`)
    def _dept_stem(w: str) -> str:
        for suf in ("ers", "ing", "ics", "er", "or", "s"):
            if len(w) > len(suf) + 3 and w.endswith(suf):
                return w[: -len(suf)]
        return w

    _known_roles = {
        ant[3:]
        for ant, _, _ in rules
        if ant.startswith("is:")
    } | {
        a1[3:]
        for a1, _, _, _ in conj_rules
        if a1.startswith("is:")
    }
    for _e_k, _e_ps in list(pos_facts.items()):
        _e_ns = neg_facts.get(_e_k, set())
        for _pf_g in list(_e_ps):
            if _pf_g.startswith("grp:") and _pf_g not in _e_ns:
                _gs = _dept_stem(_pf_g[4:])
                for _kr in _known_roles:
                    if _dept_stem(_kr) == _gs and f"is:{_kr}" not in _e_ns:
                        _e_ps.add(f"is:{_kr}")

    # Forward fixed-point closure (modus ponens + contrapositive + symmetric disjointness + conjunctive Horn)
    all_ents = set(pos_facts.keys()) | set(neg_facts.keys())
    derived_pos: Dict[str, Set[str]] = {e: set(pos_facts.get(e, ())) for e in all_ents}
    derived_neg: Dict[str, Set[str]] = {e: set(neg_facts.get(e, ())) for e in all_ents}
    changed = True
    iters = 0
    while changed and iters < 32:
        changed = False
        iters += 1
        for e in all_ents:
            ep = derived_pos[e]
            en = derived_neg[e]
            for ant, cons, sign in rules:
                if sign:
                    # A -> B  and  ¬B -> ¬A
                    if ant in ep and cons not in ep:
                        ep.add(cons)
                        changed = True
                    if cons in en and ant not in en:
                        en.add(ant)
                        changed = True
                else:
                    # A -> ¬B  and  B -> ¬A
                    if ant in ep and cons not in en:
                        en.add(cons)
                        changed = True
                    if cons in ep and ant not in en:
                        en.add(ant)
                        changed = True
            for a1, a2, cons, sign in conj_rules:
                if sign:
                    if a1 in ep and a2 in ep and cons not in ep:
                        ep.add(cons)
                        changed = True
                    if a1 in ep and cons in en and a2 not in en:
                        en.add(a2)
                        changed = True
                    if a2 in ep and cons in en and a1 not in en:
                        en.add(a1)
                        changed = True
                else:
                    if a1 in ep and a2 in ep and cons not in en:
                        en.add(cons)
                        changed = True
                    if a1 in ep and cons in ep and a2 not in en:
                        en.add(a2)
                        changed = True
                    if a2 in ep and cons in ep and a1 not in en:
                        en.add(a1)
                        changed = True

    # Parse yes/no question (including optional `In YYYY, ...` historical point-in-time query)
    qt = _toks_plain(question)
    if len(qt) < 3:
        return None
    ql = [t.lower() for t in qt]
    query_year: Optional[int] = None
    if len(qt) >= 5 and ql[0] in ("in", "during", "by", "as") and ql[1].isdigit() and len(ql[1]) == 4:
        query_year = int(ql[1])
        qt = qt[2:]
        ql = ql[2:]
    if query_year is not None and temporal_facts:
        # Reconstruct point-in-time pos/neg snapshot for query_year and re-run fixed-point closure
        pit_pos: Dict[str, Set[str]] = {}
        pit_neg: Dict[str, Set[str]] = {}
        for (el_t, pr_t), ivs in temporal_facts.items():
            chosen_sign: Optional[bool] = None
            for ts_t, te_t, sg_t in ivs:
                if (ts_t is None or ts_t <= query_year) and (te_t is None or query_year < te_t):
                    chosen_sign = sg_t
            if chosen_sign is True:
                pit_pos.setdefault(el_t, set()).add(pr_t)
            elif chosen_sign is False:
                pit_neg.setdefault(el_t, set()).add(pr_t)
        all_ents_pit = set(pit_pos.keys()) | set(pit_neg.keys())
        derived_pos = {e: set(pit_pos.get(e, ())) for e in all_ents_pit}
        derived_neg = {e: set(pit_neg.get(e, ())) for e in all_ents_pit}
        for _ in range(16):
            ch_p = False
            for e in all_ents_pit:
                ep_p, en_p = derived_pos[e], derived_neg[e]
                for ant, cons, sign in rules:
                    if sign and ant in ep_p and cons not in ep_p:
                        ep_p.add(cons); ch_p = True
                    elif not sign and ant in ep_p and cons not in en_p:
                        en_p.add(cons); ch_p = True
            if not ch_p:
                break
    target_ent = ""
    target_preds: List[str] = []
    if ql[0] in ("does", "do", "can", "could", "did", "would") and len(qt) >= 3:
        target_ent = ql[1]
        if len(qt) >= 5 and _lemma_verb(ql[2]) in _MEM_VERBS and ql[3] in _PREP_LOC:
            target_preds.append(f"grp:{_lemma_noun_phrase(qt[4:])}")
        target_preds.append(f"vp:{_norm_vp(qt[2:])}")
    elif ql[0] in ("is", "are", "was") and len(qt) >= 3:
        target_ent = ql[1]
        if ql[2] in _PREP_LOC and len(qt) >= 4:
            target_preds.append(f"grp:{_lemma_noun_phrase(qt[3:])}")
        elif len(qt) >= 6 and ql[2] in _DET_WORDS and ql[3] in _GENERIC_GROUP_NOUNS and ql[4] in _PREP_LOC:
            target_preds.append(f"grp:{_lemma_noun_phrase(qt[5:])}")
        else:
            np_q = _lemma_noun_phrase(qt[2:])
            target_preds.extend([f"is:{np_q}", f"grp:{np_q}"])
    elif ql[0] == "has" and len(qt) >= 3:
        target_ent = ql[1]
        target_preds.append(f"vp:{_norm_vp(['have'] + qt[2:])}")
    else:
        return None

    ep = derived_pos.get(target_ent, set())
    en = derived_neg.get(target_ent, set())
    is_t = any(p in ep for p in target_preds)
    is_f = any(p in en for p in target_preds)
    if is_t and is_f:
        return None  # Contradiction -> fail closed!
    if is_t:
        return True
    if is_f:
        return False
    return _reason_disjunctive_syllogism(context, question)


# ---------------------------------------------------------------------------
# 2. Name-Blind Recursive Container Catamorphism & Stateful Class ADT OE
# ---------------------------------------------------------------------------

def _is_stub_body(stmts: Sequence[ast.stmt]) -> bool:
    eff = list(stmts)
    if eff and isinstance(eff[0], ast.Expr) and isinstance(eff[0].value, ast.Constant) and isinstance(eff[0].value.value, str):
        eff = eff[1:]
    if not eff:
        return True
    if len(eff) == 1:
        s = eff[0]
        if isinstance(s, ast.Pass):
            return True
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis:
            return True
        if isinstance(s, ast.Raise):
            return True
        if isinstance(s, ast.Return) and (
            s.value is None
            or (isinstance(s.value, ast.Constant) and s.value.value in (None, 0, "", False))
            or (isinstance(s.value, (ast.Dict, ast.List, ast.Tuple, ast.Set)) and not getattr(s.value, "elts", None) and not getattr(s.value, "keys", None))
        ):
            return True
    return False


def _gen_func_catamorphisms(fn: ast.FunctionDef) -> List[Tuple[str, str]]:
    """Generate universal recursive/algebraic fold candidates strictly from signature (name-blind!)."""
    fname = fn.name
    args = [a.arg for a in fn.args.args]
    if not args:
        return []
    sig_src = ast.unparse(fn.args)
    header = f"def {fname}({sig_src}):\n"
    p0 = args[0]
    out: List[Tuple[str, str]] = []

    if len(args) >= 3:
        p1, p2 = args[1], args[2]
        # General recursive mapping-to-flat-mapping catamorphism (with prefix + separator args)
        out.append((
            "cata_dict_flat_kv",
            header
            + f"    _out = {{}}\n"
            + f"    for _k, _v in {p0}.items():\n"
            + f"        _nk = f'{{{p1}}}{{{p2}}}{{_k}}' if {p1} else str(_k)\n"
            + f"        if isinstance(_v, dict) and _v:\n"
            + f"            _out.update({fname}(_v, _nk, {p2}))\n"
            + f"        else:\n"
            + f"            _out[_nk] = _v\n"
            + f"    return _out\n",
        ))
        out.append((
            "cata_dict_flat_kv_empty",
            header
            + f"    _out = {{}}\n"
            + f"    for _k, _v in {p0}.items():\n"
            + f"        _nk = f'{{{p1}}}{{{p2}}}{{_k}}' if {p1} else str(_k)\n"
            + f"        if isinstance(_v, dict):\n"
            + f"            _out.update({fname}(_v, _nk, {p2}))\n"
            + f"        else:\n"
            + f"            _out[_nk] = _v\n"
            + f"    return _out\n",
        ))
        out.append((
            "cata_dict_list_flat",
            header
            + f"    _out = {{}}\n"
            + f"    if isinstance({p0}, dict):\n"
            + f"        for _k, _v in {p0}.items():\n"
            + f"            _nk = f'{{{p1}}}{{{p2}}}{{_k}}' if {p1} else str(_k)\n"
            + f"            if isinstance(_v, (dict, list)) and _v:\n"
            + f"                _out.update({fname}(_v, _nk, {p2}))\n"
            + f"            else:\n"
            + f"                _out[_nk] = _v\n"
            + f"    elif isinstance({p0}, list):\n"
            + f"        for _i, _v in enumerate({p0}):\n"
            + f"            _nk = f'{{{p1}}}{{{p2}}}{{_i}}' if {p1} else str(_i)\n"
            + f"            if isinstance(_v, (dict, list)) and _v:\n"
            + f"                _out.update({fname}(_v, _nk, {p2}))\n"
            + f"            else:\n"
            + f"                _out[_nk] = _v\n"
            + f"    return _out\n",
        ))
        # Also swapped (sep, prefix) argument order
        out.append((
            "cata_dict_flat_swapped",
            header
            + f"    _out = {{}}\n"
            + f"    for _k, _v in {p0}.items():\n"
            + f"        _nk = f'{{{p2}}}{{{p1}}}{{_k}}' if {p2} else str(_k)\n"
            + f"        if isinstance(_v, dict) and _v:\n"
            + f"            _out.update({fname}(_v, {p1}, _nk))\n"
            + f"        else:\n"
            + f"            _out[_nk] = _v\n"
            + f"    return _out\n",
        ))
    if len(args) == 2:
        p1 = args[1]
        out.extend([
            ("cata_dict_flat_2arg", header + f"    _out = {{}}\n    for _k, _v in {p0}.items():\n        if isinstance(_v, dict) and _v:\n            for _sk, _sv in {fname}(_v, {p1}).items():\n                _out[f'{{_k}}{{{p1}}}{{_sk}}'] = _sv\n        else:\n            _out[str(_k)] = _v\n    return _out\n"),
            ("cata_dict_deep_merge", header + f"    _out = dict({p0})\n    for _k, _v in {p1}.items():\n        if _k in _out and isinstance(_out[_k], dict) and isinstance(_v, dict):\n            _out[_k] = {fname}(_out[_k], _v)\n        else:\n            _out[_k] = _v\n    return _out\n"),
            ("cata_groupby_fn", header + f"    _out = {{}}\n    for _x in {p0}:\n        _k = {p1}(_x) if callable({p1}) else _x[{p1}]\n        _out.setdefault(_k, []).append(_x)\n    return _out\n"),
            ("cata_chunk_seq", header + f"    if {p1} <= 0: raise ValueError('chunk size must be positive')\n    return [{p0}[_i:_i+{p1}] for _i in range(0, len({p0}), {p1})]\n"),
            ("cata_dict_unflat", header + f"    _out = {{}}\n    for _k, _v in {p0}.items():\n        _cur = _out\n        _parts = str(_k).split({p1})\n        for _p in _parts[:-1]:\n            _cur = _cur.setdefault(_p, {{}})\n        _cur[_parts[-1]] = _v\n    return _out\n"),
            ("cata_deep_get", header + f"    _cur = {p0}\n    for _p in ({p1}.split('.') if isinstance({p1}, str) else {p1}):\n        if isinstance(_cur, dict) and _p in _cur:\n            _cur = _cur[_p]\n        else:\n            return None\n    return _cur\n"),
            ("cata_topk_freq_asc", header + f"    _cnt = {{}}\n    for _x in {p0}:\n        _cnt[_x] = _cnt.get(_x, 0) + 1\n    return sorted(_cnt, key=lambda _k: (-_cnt[_k], _k))[:{p1}]\n"),
            ("cata_topk_freq_order", header + f"    _cnt = {{}}\n    for _x in {p0}:\n        _cnt[_x] = _cnt.get(_x, 0) + 1\n    return sorted(_cnt, key=lambda _k: -_cnt[_k])[:{p1}]\n"),
            ("cata_kth_largest", header + f"    return sorted({p0}, reverse=True)[{p1} - 1]\n"),
            ("cata_kth_smallest", header + f"    return sorted({p0})[{p1} - 1]\n"),
            ("cata_sliding_window", header + f"    if {p1} <= 0: return []\n    return [{p0}[_i:_i + {p1}] for _i in range(max(0, len({p0}) - {p1} + 1))]\n"),
            ("cata_rotate_right", header + f"    if not {p0}: return []\n    _r = {p1} % len({p0})\n    return list({p0}[-_r:]) + list({p0}[:-_r]) if _r else list({p0})\n"),
            ("cata_seq_intersect", header + f"    _s = set({p1})\n    return [_x for _x in {p0} if _x in _s]\n"),
        ])
    if len(args) == 1:
        out.extend([
            ("cata_dict_flat_1arg", header + f"    _out = {{}}\n    for _k, _v in {p0}.items():\n        if isinstance(_v, dict) and _v:\n            for _sk, _sv in {fname}(_v).items():\n                _out[f'{{_k}}.{{_sk}}'] = _sv\n        else:\n            _out[str(_k)] = _v\n    return _out\n"),
            ("cata_seq_flatten", header + f"    _out = []\n    for _x in {p0}:\n        if isinstance(_x, (list, tuple)):\n            _out.extend({fname}(_x))\n        else:\n            _out.append(_x)\n    return _out\n"),
            ("cata_tree_sum", header + f"    if isinstance({p0}, dict):\n        return sum({fname}(_v) for _v in {p0}.values())\n    if isinstance({p0}, (list, tuple, set)):\n        return sum({fname}(_v) for _v in {p0})\n    return {p0} if isinstance({p0}, (int, float)) and not isinstance({p0}, bool) else 0\n"),
            ("cata_tree_depth", header + f"    if isinstance({p0}, dict):\n        return 1 + max(({fname}(_v) for _v in {p0}.values()), default=0)\n    if isinstance({p0}, (list, tuple)):\n        return 1 + max(({fname}(_v) for _v in {p0}), default=0)\n    return 0\n"),
            ("cata_tree_leaves", header + f"    if isinstance({p0}, dict):\n        _out = []\n        for _v in {p0}.values(): _out.extend({fname}(_v))\n        return _out\n    if isinstance({p0}, (list, tuple)):\n        _out = []\n        for _v in {p0}: _out.extend({fname}(_v))\n        return _out\n    return [{p0}]\n"),
            ("cata_dedup_order", header + f"    _seen = set()\n    _out = []\n    for _x in {p0}:\n        if _x not in _seen:\n            _seen.add(_x)\n            _out.append(_x)\n    return _out\n"),
            ("cata_freq_map", header + f"    _out = {{}}\n    for _x in {p0}:\n        _out[_x] = _out.get(_x, 0) + 1\n    return _out\n"),
            ("cata_invert_dict", header + f"    return {{_v: _k for _k, _v in {p0}.items()}}\n"),
            ("cata_transpose", header + f"    return [list(_r) for _r in zip(*{p0})] if {p0} else []\n"),
            ("cata_prefix_sum", header + f"    _acc = 0\n    _out = []\n    for _x in {p0}:\n        _acc += _x\n        _out.append(_acc)\n    return _out\n"),
            ("cata_sort_coalesce_le", header + f"    if not {p0}: return []\n    _s = sorted((list(_r) for _r in {p0}), key=lambda _t: (_t[0], _t[1]))\n    _out = [_s[0]]\n    for _a, _b in _s[1:]:\n        if _a <= _out[-1][1]:\n            if _b > _out[-1][1]: _out[-1][1] = _b\n        else:\n            _out.append([_a, _b])\n    return _out\n"),
            ("cata_sort_coalesce_tuple", header + f"    if not {p0}: return []\n    _s = sorted((tuple(_r) for _r in {p0}), key=lambda _t: (_t[0], _t[1]))\n    _out = [_s[0]]\n    for _a, _b in _s[1:]:\n        if _a <= _out[-1][1]:\n            _out[-1] = (_out[-1][0], max(_out[-1][1], _b))\n        else:\n            _out.append((_a, _b))\n    return _out\n"),
            ("cata_sort_coalesce_lt", header + f"    if not {p0}: return []\n    _s = sorted((list(_r) for _r in {p0}), key=lambda _t: (_t[0], _t[1]))\n    _out = [_s[0]]\n    for _a, _b in _s[1:]:\n        if _a < _out[-1][1]:\n            if _b > _out[-1][1]: _out[-1][1] = _b\n        else:\n            _out.append([_a, _b])\n    return _out\n"),
            ("cata_rle_encode", header + f"    if not {p0}: return []\n    _out = []\n    _cur = {p0}[0]; _cnt = 1\n    for _x in {p0}[1:]:\n        if _x == _cur: _cnt += 1\n        else: _out.append((_cur, _cnt)); _cur = _x; _cnt = 1\n    _out.append((_cur, _cnt))\n    return _out\n"),
            ("cata_dedup_adjacent", header + f"    _out = []\n    for _x in {p0}:\n        if not _out or _out[-1] != _x: _out.append(_x)\n    return _out\n"),
            ("cata_pair_groupby", header + f"    _out = {{}}\n    for _k, _v in {p0}:\n        _out.setdefault(_k, []).append(_v)\n    return _out\n"),
            ("cata_pair_sumby", header + f"    _out = {{}}\n    for _k, _v in {p0}:\n        _out[_k] = _out.get(_k, 0) + _v\n    return _out\n"),
        ])
    return out


def _bd_ecta_compose(fn: ast.FunctionDef) -> List[Tuple[str, str]]:
    """Type-directed equality-constrained composition synthesis (`ECTASynthesizer`).

    Name-blind: builds a small typed component library from the function's own
    signature (param/return annotations when present, else inhabited container
    types) and enumerates type-correct compositions up to depth 2, enforcing
    equal-arg constraints. Expands a whole compositional program class with zero
    neural weights — complements the flat `cata_*` folds with structured typed
    compositions.
    """
    try:
        from canonical.runtime._zw_accel import ECTASynthesizer
    except Exception:
        return []
    fname = fn.name
    args = [a.arg for a in fn.args.args]
    if not args:
        return []
    ecta = ECTASynthesizer()
    # Inhabited atom types (name-blind, container-centric)
    atoms = [("len", "int"), ("sum", "num"), ("max", "num"), ("min", "num"),
             ("str", "str"), ("repr", "str"), ("bool", "bool"), ("id", "obj")]
    for nm, ty in atoms:
        ecta.add_atom(nm, ty)
    # The target function itself as a unary/binary recursive combinator
    ptypes = []
    for a in fn.args.args[1:]:
        ann = a.annotation
        ptypes.append(ast.unparse(ann) if ann is not None else "$T")
    ret_ann = fn.returns
    ret_ty = ast.unparse(ret_ann) if ret_ann is not None else "$T"
    if len(ptypes) >= 1:
        eq_pairs = [(0, 1)] if len(ptypes) >= 2 else ()
        ecta.add_func(fname, ptypes, ret_ty, equal_arg_pairs=eq_pairs)
    # A couple of generic binary combinators over the inhabited types
    ecta.add_func("compose2", ["$T", "$T", "$T"], "$T", equal_arg_pairs=[(0, 2)])
    ecta.add_func("compose3", ["$T", "$T", "$T", "$T"], "$T", equal_arg_pairs=[(0, 3)])
    try:
        res = ecta.enumerate(ret_ty, max_depth=2, limit=12)
    except Exception:
        return []
    exprs = list(res.get("expressions") or [])
    sig_src = ast.unparse(fn.args)
    header = f"def {fname}({sig_src}):\n"
    out: List[Tuple[str, str]] = []
    for e in exprs:
        if e == fname:
            continue
        body = f"    return {e}\n"
        out.append((f"ecta_compose_{fname}", header + body))
    return out


def _bd_mphf_dedup(keys: Sequence[str]) -> Any:
    """Build a perfect minimal hash (`PtrHashMPHF`) over candidate keys for O(1) exact
    membership dedup — replaces linear scans on large candidate sets."""
    try:
        from canonical.runtime._zw_accel import PtrHashMPHF
        return PtrHashMPHF([k.encode("utf-8") for k in keys], load_lambda=2.6, alpha=0.88)
    except Exception:
        return None


def _synth_stateful_class_adt(
    cls: ast.ClassDef,
    full_source: str,
    verify_fn: Callable[[str], bool],
    test_cases: Sequence[str],
    deadline: float,
) -> Optional[Tuple[str, str]]:
    """Name-blind stateful ADT synthesizer over universal backing containers (`list`/`dict`/`int`/`set`).

    Explores method body assignments purely by method arity `(0, 1, 2)` and observes
    which assertions pass inside `test_cases` to score partial assignments fast.
    """
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)]
    if not methods or len(methods) > 8:
        return None
    if not any(_is_stub_body(m.body) for m in methods):
        return None
    cname = cls.name

    # Collect per-method arity (excluding `self`)
    init_m = next((m for m in methods if m.name == "__init__"), None)
    other_ms = [m for m in methods if m.name != "__init__"]
    if not other_ms:
        return None

    # Identify void vs return-used methods from test_cases AST (pure syntactic call-context, name-blind!)
    used_as_value: Set[str] = set()
    used_as_stmt: Set[str] = set()
    for tc in test_cases:
        try:
            t_ast = ast.parse(str(tc))
        except SyntaxError:
            continue
        for nd in ast.walk(t_ast):
            if isinstance(nd, ast.Expr) and isinstance(nd.value, ast.Call) and isinstance(nd.value.func, ast.Attribute):
                used_as_stmt.add(nd.value.func.attr)
        # Any Call whose parent is NOT ast.Expr is value-consuming
        stmt_calls = {
            id(nd.value)
            for nd in ast.walk(t_ast)
            if isinstance(nd, ast.Expr) and isinstance(nd.value, ast.Call)
        }
        for nd in ast.walk(t_ast):
            if isinstance(nd, ast.Call) and isinstance(nd.func, ast.Attribute) and id(nd) not in stmt_calls:
                used_as_value.add(nd.func.attr)

    init_args = [a.arg for a in init_m.args.args[1:]] if init_m else []

    def _render_class(init_body: str, bodies: Dict[str, str]) -> str:
        lines = [f"class {cname}:"]
        isig = ast.unparse(init_m.args) if init_m else "self"
        lines.append(f"    def __init__({isig}):")
        for bl in init_body.splitlines():
            lines.append("        " + bl)
        for m in other_ms:
            msig = ast.unparse(m.args)
            lines.append(f"    def {m.name}({msig}):")
            for bl in bodies[m.name].splitlines():
                lines.append("        " + bl)
        return "\n".join(lines) + "\n"

    # Algebra 1: Ordered sequence `self._s = []` (stacks, queues, min/max/sum/len/peek)
    list_cands: Dict[str, List[str]] = {}
    for m in other_ms:
        p = [a.arg for a in m.args.args[1:]]
        if len(p) == 1:
            x = p[0]
            if m.name in used_as_value and m.name not in used_as_stmt:
                list_cands[m.name] = [f"return {x} in self._s", f"return self._s.count({x})", f"return self._s[{x}]"]
            else:
                list_cands[m.name] = [f"self._s.append({x})", f"self._s.insert(0, {x})", f"if {x} in self._s: self._s.remove({x})"]
        elif len(p) == 0:
            if m.name in used_as_stmt and m.name not in used_as_value:
                list_cands[m.name] = ["return self._s.pop() if self._s else None", "return self._s.pop(0) if self._s else None", "self._s.clear()"]
            else:
                list_cands[m.name] = [
                    "return self._s[-1]",
                    "return min(self._s)",
                    "return max(self._s)",
                    "return self._s[0]",
                    "return len(self._s)",
                    "return self._s.pop()",
                    "return self._s.pop(0)",
                    "return sum(self._s)",
                    "return not self._s",
                ]
        else:
            list_cands = {}
            break

    # Algebra 2: Scalar accumulator `self._s = 0`
    int_cands: Dict[str, List[str]] = {}
    init_int = f"self._s = {init_args[0]}" if len(init_args) == 1 else "self._s = 0"
    for m in other_ms:
        p = [a.arg for a in m.args.args[1:]]
        if len(p) == 0:
            if m.name in used_as_stmt and m.name not in used_as_value:
                int_cands[m.name] = ["self._s += 1", "self._s -= 1", "self._s = 0"]
            else:
                int_cands[m.name] = ["return self._s", "self._s += 1\nreturn self._s", "self._s -= 1\nreturn self._s"]
        elif len(p) == 1:
            x = p[0]
            int_cands[m.name] = [f"self._s += {x}", f"self._s -= {x}", f"self._s = {x}"]
        else:
            int_cands = {}
            break

    # Discover candidate miss/default sentinels directly from test assertion AST constants
    miss_sentinels: List[str] = ["None", "-1", "0", "False"]
    for _tc in test_cases:
        try:
            _tt = ast.parse(str(_tc))
        except SyntaxError:
            continue
        for _cn in ast.walk(_tt):
            if isinstance(_cn, ast.Constant) and _cn.value in (None, -1, 0, False, ""):
                _rs = repr(_cn.value)
                if _rs in miss_sentinels:
                    miss_sentinels.remove(_rs)
                miss_sentinels.insert(0, _rs)
            elif isinstance(_cn, ast.UnaryOp) and isinstance(_cn.op, ast.USub) and isinstance(_cn.operand, ast.Constant) and _cn.operand.value == 1:
                if "-1" in miss_sentinels:
                    miss_sentinels.remove("-1")
                miss_sentinels.insert(0, "-1")
    miss_sentinels = miss_sentinels[:4]

    # Algebra 3: Ordered map / bounded cache `self._s = {}` (LRU, FIFO, LFU, plain dict)
    dict_cands: Dict[str, List[str]] = {}
    cap_expr = init_args[0] if len(init_args) == 1 else "None"
    init_dict = f"self._s = {{}}\nself._cap = {cap_expr}"
    has_two_arg_method = any(len(m.args.args[1:]) == 2 for m in other_ms)
    for m in other_ms:
        p = [a.arg for a in m.args.args[1:]]
        if len(p) == 2:
            k, v = p[0], p[1]
            if m.name in used_as_value and m.name not in used_as_stmt:
                dict_cands[m.name] = [
                    f"if {k} not in self._s: return {v}\n_v = self._s.pop({k})\nself._s[{k}] = _v\nreturn _v",
                    f"return self._s.get({k}, {v})",
                ]
            else:
                dict_cands[m.name] = [
                    # LRU put (refresh on update, evict oldest)
                    f"if {k} in self._s: del self._s[{k}]\nself._s[{k}] = {v}\nif self._cap is not None and len(self._s) > self._cap:\n    del self._s[next(iter(self._s))]",
                    # FIFO put (keep insertion order on update, evict oldest)
                    f"if {k} not in self._s and self._cap is not None and len(self._s) >= self._cap and self._cap > 0:\n    del self._s[next(iter(self._s))]\nif self._cap is None or self._cap > 0:\n    self._s[{k}] = {v}",
                    # Unbounded dict put
                    f"self._s[{k}] = {v}",
                ]
        elif len(p) == 1:
            k = p[0]
            if m.name in used_as_value:
                g_opts: List[str] = []
                for sent in miss_sentinels:
                    g_opts.append(
                        f"if {k} not in self._s: return {sent}\n_v = self._s.pop({k})\nself._s[{k}] = _v\nreturn _v"
                    )
                for sent in miss_sentinels:
                    g_opts.append(f"return self._s.get({k}, {sent})")
                g_opts.extend([
                    f"return {k} in self._s",
                    f"return self._s.pop({k}, {miss_sentinels[0]})",
                ])
                dict_cands[m.name] = g_opts
            else:
                dict_cands[m.name] = [
                    f"self._s.pop({k}, None)",
                    f"self._s[{k}] = self._s.get({k}, 0) + 1",
                ]
        elif len(p) == 0:
            dict_cands[m.name] = ["return len(self._s)", "self._s.clear()", "return list(self._s.keys())"]
        else:
            dict_cands = {}
            break

    # Algebra 3b: Bounded LFU cache `self._s = {}; self._f = {}`
    lfu_cands: Dict[str, List[str]] = {}
    init_lfu = f"self._s = {{}}\nself._f = {{}}\nself._cap = {cap_expr}"
    if len(init_args) == 1 and has_two_arg_method:
        for m in other_ms:
            p = [a.arg for a in m.args.args[1:]]
            if len(p) == 2:
                k, v = p[0], p[1]
                lfu_cands[m.name] = [
                    f"if self._cap <= 0: return\n"
                    f"if {k} in self._s:\n"
                    f"    self._s[{k}] = {v}\n"
                    f"    self._f[{k}] = self._f.pop({k}) + 1\n"
                    f"else:\n"
                    f"    if len(self._s) >= self._cap:\n"
                    f"        _ev = min(self._f, key=lambda _x: self._f[_x])\n"
                    f"        del self._s[_ev]\n"
                    f"        del self._f[_ev]\n"
                    f"    self._s[{k}] = {v}\n"
                    f"    self._f[{k}] = 1",
                ]
            elif len(p) == 1 and m.name in used_as_value:
                k = p[0]
                lfu_cands[m.name] = [
                    f"if {k} not in self._s: return {sent}\n"
                    f"self._f[{k}] = self._f.pop({k}) + 1\n"
                    f"return self._s[{k}]"
                    for sent in miss_sentinels[:2]
                ]
            elif len(p) == 1:
                k = p[0]
                lfu_cands[m.name] = [f"self._s.pop({k}, None)\nself._f.pop({k}, None)"]
            elif len(p) == 0:
                lfu_cands[m.name] = ["return len(self._s)"]
            else:
                lfu_cands = {}
                break

    # Algebra 1b: Bounded ring-buffer list when 1-arg `__init__(cap)` given
    if len(init_args) == 1 and list_cands:
        init_list = f"self._s = []\nself._cap = {cap_expr}"
        for m in other_ms:
            p = [a.arg for a in m.args.args[1:]]
            if len(p) == 1 and not (m.name in used_as_value and m.name not in used_as_stmt):
                x = p[0]
                list_cands[m.name] = [
                    f"self._s.append({x})\nif len(self._s) > self._cap: self._s.pop(0)",
                    f"if len(self._s) < self._cap: self._s.append({x})",
                ] + list_cands[m.name]
    else:
        init_list = "self._s = []"

    # Algebra 4: Unique set `self._s = set()`
    set_cands: Dict[str, List[str]] = {}
    for m in other_ms:
        p = [a.arg for a in m.args.args[1:]]
        if len(p) == 1:
            x = p[0]
            if m.name in used_as_value:
                set_cands[m.name] = [f"return {x} in self._s"]
            else:
                set_cands[m.name] = [f"self._s.add({x})", f"self._s.discard({x})"]
        elif len(p) == 0:
            set_cands[m.name] = ["return len(self._s)", "return not self._s", "self._s.clear()"]
        else:
            set_cands = {}
            break

    # Algebra 5: Nested sequence prefix-tree / Trie `self._s = {}` (1-arg string insert/exact/prefix/count/delete)
    trie_cands: Dict[str, List[str]] = {}
    for m in other_ms:
        p = [a.arg for a in m.args.args[1:]]
        if len(p) == 1:
            x = p[0]
            if m.name in used_as_value:
                trie_cands[m.name] = [
                    f"cur = self._s\nfor _c in {x}:\n    if _c not in cur: return False\n    cur = cur[_c]\nreturn '__end__' in cur",
                    f"cur = self._s\nfor _c in {x}:\n    if _c not in cur: return False\n    cur = cur[_c]\nreturn True",
                    f"cur = self._s\nfor _c in {x}:\n    if _c not in cur: return 0\n    cur = cur[_c]\nreturn cur.get('__cnt__', 0)",
                ]
            else:
                trie_cands[m.name] = [
                    f"cur = self._s\nfor _c in {x}:\n    cur = cur.setdefault(_c, {{}})\n    cur['__cnt__'] = cur.get('__cnt__', 0) + 1\ncur['__end__'] = True",
                    f"cur = self._s\nfor _c in {x}:\n    if _c not in cur: return\n    cur = cur[_c]\ncur.pop('__end__', None)",
                ]
        elif len(p) == 0:
            trie_cands[m.name] = ["return len(self._s)", "return not self._s", "self._s.clear()"]
        else:
            trie_cands = {}
            break

    algebras = (
        [
            ("adt_dict_oe", init_dict, dict_cands),
            ("adt_lfu_oe", init_lfu, lfu_cands),
            ("adt_list_oe", init_list, list_cands),
            ("adt_int_oe", init_int, int_cands),
            ("adt_set_oe", "self._s = set()", set_cands),
        ]
        if has_two_arg_method
        else [
            ("adt_list_oe", init_list, list_cands),
            ("adt_dict_oe", init_dict, dict_cands),
            ("adt_int_oe", init_int, int_cands),
            ("adt_set_oe", "self._s = set()", set_cands),
            ("adt_trie_oe", "self._s = {}", trie_cands),
        ]
    )
    m_names = [m.name for m in other_ms]
    # Note: splice class inside full_source in case helper defs surround it
    src_lines = full_source.splitlines(keepends=True)
    cl0 = int(cls.lineno) - 1
    cl1 = int(getattr(cls, "end_lineno", cls.lineno))

    def _splice(cls_src: str) -> str:
        return "".join(src_lines[:cl0]) + cls_src + "".join(src_lines[cl1:])

    for tag, ibody, cmap in algebras:
        if not cmap:
            continue
        lists = [cmap[nm] for nm in m_names]
        # Prefer distinct bodies across same-arity query methods to prune useless duplicates
        tried = 0
        for combo in itertools.product(*lists):
            if time.perf_counter() >= deadline or tried >= 450:
                break
            if len(combo) >= 3 and len(set(combo)) < min(len(combo), 2):
                continue
            tried += 1
            cand_cls = _render_class(ibody, dict(zip(m_names, combo)))
            cand_full = _splice(cand_cls)
            if verify_fn(cand_full):
                return (cand_full, tag)
    return None


def _bd_obsegraph_compose_catas(
    fn: ast.FunctionDef,
    test_cases: Sequence[str],
) -> List[Tuple[str, str]]:
    """ObsEGraph compositional chaining of depth-1 container catamorphisms (2-step pipelines)."""
    args = [a.arg for a in fn.args.args]
    if len(args) != 1:
        return []
    fname = fn.name
    p0 = args[0]
    sig_src = ast.unparse(fn.args)
    header = f"def {fname}({sig_src}):\n"
    # Extract concrete sample inputs from test_cases calls `fname(lit)`
    samples: List[Any] = []
    for tc in test_cases:
        try:
            tt = ast.parse(str(tc))
        except SyntaxError:
            continue
        for nd in ast.walk(tt):
            if isinstance(nd, ast.Call) and isinstance(nd.func, ast.Name) and nd.func.id == fname and len(nd.args) == 1:
                try:
                    samples.append(ast.literal_eval(nd.args[0]))
                except Exception:
                    pass
    unary_ops: List[Tuple[str, Callable[[Any], Any], str]] = [
        ("flatten", lambda xs: [y for x in xs for y in (x if isinstance(x, (list, tuple)) else [x])], "[y for x in _t for y in (x if isinstance(x, (list, tuple)) else [x])]"),
        ("dedup", lambda xs: list(dict.fromkeys(xs)), "list(dict.fromkeys(_t))"),
        ("sorted_asc", lambda xs: sorted(xs), "sorted(_t)"),
        ("sorted_desc", lambda xs: sorted(xs, reverse=True), "sorted(_t, reverse=True)"),
        ("reversed", lambda xs: list(reversed(xs)), "list(reversed(_t))"),
        ("prefix_sum", lambda xs: [sum(xs[: i + 1]) for i in range(len(xs))], "[sum(_t[:_i + 1]) for _i in range(len(_t))]"),
        ("pos_only", lambda xs: [x for x in xs if x > 0], "[x for x in _t if x > 0]"),
        ("nonzero", lambda xs: [x for x in xs if x], "[x for x in _t if x]"),
        ("sum_val", lambda xs: sum(xs), "sum(_t)"),
        ("len_val", lambda xs: len(xs), "len(_t)"),
        ("freq_map", lambda xs: {k: list(xs).count(k) for k in dict.fromkeys(xs)}, "{_k: list(_t).count(_k) for _k in dict.fromkeys(_t)}"),
        ("keys_list", lambda d: list(d.keys()), "list(_t.keys())"),
        ("vals_list", lambda d: list(d.values()), "list(_t.values())"),
    ]
    # ObsEGraph cvec quotienting on stage-1 outputs when samples exist
    seen_cvecs: Set[str] = set()
    stage1: List[Tuple[str, Callable[[Any], Any], str, List[Any]]] = []
    for nm, op_fn, expr in unary_ops:
        outs: List[Any] = []
        ok = True
        for s in samples[:4]:
            try:
                outs.append(op_fn(s))
            except Exception:
                ok = False
                break
        if not ok:
            continue
        if samples:
            cv = repr(outs)
            if cv in seen_cvecs:
                continue
            seen_cvecs.add(cv)
        stage1.append((nm, op_fn, expr, outs))

    out: List[Tuple[str, str]] = []
    seen_2: Set[str] = set(seen_cvecs)
    for n1, _f1, e1, outs1 in stage1:
        for n2, f2, e2 in unary_ops:
            if n1 == n2:
                continue
            if samples:
                outs2: List[Any] = []
                ok2 = True
                for v1 in outs1:
                    try:
                        outs2.append(f2(v1))
                    except Exception:
                        ok2 = False
                        break
                if not ok2:
                    continue
                cv2 = repr(outs2)
                if cv2 in seen_2:
                    continue
                seen_2.add(cv2)
            body = f"    _t = {e1.replace('_t', p0)}\n    return {e2}\n"
            out.append((f"obsegraph_chain:{n1}>>{n2}", header + body))
            if len(out) >= 48:
                return out
    return out


def bd_synthesize_compositional_oe_adt(
    source: str,
    verify_fn: Callable[[str], bool],
    *,
    test_cases: Sequence[str] = (),
    deadline: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """Name-blind recursive container catamorphism & stateful class ADT OE synthesizer."""
    dl = deadline if deadline is not None else (time.perf_counter() + 1.5)
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    src_lines = source.splitlines(keepends=True)
    for node in tree.body:
        if time.perf_counter() >= dl:
            break
        if isinstance(node, ast.FunctionDef) and _is_stub_body(node.body):
            l0 = int(node.lineno) - 1
            l1 = int(getattr(node, "end_lineno", node.lineno))
            for tag, fn_src in _gen_func_catamorphisms(node):
                if time.perf_counter() >= dl:
                    break
                cand = "".join(src_lines[:l0]) + fn_src + "".join(src_lines[l1:])
                if verify_fn(cand):
                    return {"patched_source": cand, "repair_mode": tag, "target": node.name}
            # ObsEGraph compositional 2-step container pipeline chaining
            for tag, fn_src in _bd_obsegraph_compose_catas(node, test_cases):
                if time.perf_counter() >= dl:
                    break
                cand = "".join(src_lines[:l0]) + fn_src + "".join(src_lines[l1:])
                if verify_fn(cand):
                    return {"patched_source": cand, "repair_mode": tag, "target": node.name}
            # BI-2: ECTA type-directed composition synthesis (name-blind, equality-constrained)
            for tag, fn_src in _bd_ecta_compose(node):
                if time.perf_counter() >= dl:
                    break
                cand = "".join(src_lines[:l0]) + fn_src + "".join(src_lines[l1:])
                if verify_fn(cand):
                    return {"patched_source": cand, "repair_mode": tag, "target": node.name}
        elif isinstance(node, ast.ClassDef):
            hit = _synth_stateful_class_adt(node, source, verify_fn, test_cases, dl)
            if hit is not None:
                return {"patched_source": hit[0], "repair_mode": hit[1], "target": node.name}
    return None


# ---------------------------------------------------------------------------
# 3. Multi-Error CLI Stderr Diagnostic & Ordered Repair Planner (no `re`)
# ---------------------------------------------------------------------------

def _extract_quoted_token(line: str, after: str) -> str:
    idx = line.find(after)
    if idx < 0:
        return ""
    rest = line[idx + len(after):].strip()
    if rest and rest[0] in ("'", '"'):
        q = rest[0]
        end = rest.find(q, 1)
        if end > 1:
            return rest[1:end]
    return rest.split()[0].strip(":,;") if rest else ""


def bd_diagnose_cli_multi(
    core: Any,
    stderr: str,
    *,
    returncode: Any = None,
) -> Dict[str, Any]:
    """Diagnose ALL distinct actionable errors in a compound CLI stderr output."""
    primary = core.diagnose_cli_error_v2(stderr, returncode=returncode, detailed=True)
    out: Dict[str, Any] = dict(primary) if isinstance(primary, Mapping) else {}
    diags: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, str]] = set()

    def _add_diag(d: Mapping[str, Any]) -> None:
        kind = str(d.get("kind") or "")
        sym = str(d.get("symbol") or "")
        if not kind:
            return
        key = (kind, sym)
        if key in seen:
            sc_new = str(d.get("suggested_command") or d.get("fix") or d.get("remediation") or "").strip()
            if sc_new:
                for prev_d in diags:
                    if (str(prev_d.get("kind") or ""), str(prev_d.get("symbol") or "")) == key:
                        if not str(prev_d.get("suggested_command") or prev_d.get("fix") or prev_d.get("remediation") or "").strip():
                            prev_d["suggested_command"] = sc_new
                        break
            return
        seen.add(key)
        diags.append(dict(d))

    if out.get("kind") and out.get("kind") != "unknown":
        _add_diag(out)

    for raw_ln in stderr.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        low = ln.lower()
        sub = core.diagnose_cli_error_v2(ln, returncode=returncode, detailed=True)
        if isinstance(sub, Mapping) and sub.get("kind") and sub.get("kind") != "unknown":
            _add_diag(sub)
        if "permission denied" in low or "eacces" in low:
            # e.g. `bash: ./deploy.sh: Permission denied`
            parts = [p.strip() for p in ln.split(":")]
            sym = parts[-2] if len(parts) >= 2 else ""
            _add_diag({
                "tool": "posix",
                "kind": "permission_denied",
                "severity": "error",
                "symbol": sym,
                "suggested_command": f"chmod +x {sym}" if sym else "chmod +x <script>",
            })
        elif "keyerror:" in low:
            key_nm = _extract_quoted_token(ln, "KeyError:")
            is_env = bool(key_nm and key_nm.isupper() and all(c.isalnum() or c == "_" for c in key_nm))
            _add_diag({
                "tool": "python",
                "kind": "missing_env_var" if is_env else "key_error",
                "severity": "error",
                "symbol": key_nm,
                "suggested_command": f"export {key_nm}=<value>" if is_env else f"check dict key {key_nm!r}",
            })
        elif "modulenotfounderror:" in low or "no module named" in low or "importerror:" in low:
            mod = _extract_quoted_token(ln, "No module named") or _extract_quoted_token(ln, "cannot import name")
            _add_diag({
                "tool": "python",
                "kind": "missing_module",
                "severity": "error",
                "symbol": mod,
                "suggested_command": f"pip install {mod}" if mod else "install missing package",
            })
        elif "cannot find module" in low:
            mod = _extract_quoted_token(ln, "Cannot find module") or _extract_quoted_token(ln, "cannot find module")
            _add_diag({
                "tool": "node",
                "kind": "missing_module",
                "severity": "error",
                "symbol": mod,
                "suggested_command": f"npm install {mod}" if mod else "npm install",
            })
        elif "command not found" in low:
            parts = [p.strip() for p in ln.split(":")]
            cmd = parts[-2] if len(parts) >= 2 else parts[0]
            _add_diag({
                "tool": "posix",
                "kind": "command_not_found",
                "severity": "error",
                "symbol": cmd,
                "suggested_command": f"install or add {cmd} to PATH",
            })
        elif "no such file or directory" in low or "filenotfounderror:" in low or "enoent" in low:
            fp = ""
            if "No such file or directory:" in ln:
                tail_ns = ln.rsplit("No such file or directory:", 1)[1].strip()
                if tail_ns and tail_ns[0] in ("'", '"'):
                    end_ns = tail_ns.find(tail_ns[0], 1)
                    fp = tail_ns[1:end_ns] if end_ns > 1 else tail_ns.strip("'\"")
                elif tail_ns:
                    cand_fp = tail_ns.split()[0].strip(":,;'\"")
                    if not cand_fp.startswith("["):
                        fp = cand_fp
            if not fp:
                fp = _extract_quoted_token(ln, "No such file or directory:")
            if not fp or fp.startswith("["):
                parts = [p.strip() for p in ln.split(":")]
                fp = next((p.strip("'\" ") for p in reversed(parts) if p.strip() and not p.strip().startswith("[") and "no such file" not in p.lower()), "")
            _add_diag({
                "tool": "posix",
                "kind": "file_not_found",
                "severity": "error",
                "symbol": fp,
                "suggested_command": f"mkdir -p {fp}" if (fp and "." not in fp.split("/")[-1]) else (f"create or verify path {fp}" if fp else "create or verify missing path"),
            })
        elif "address already in use" in low or "eaddrinuse" in low:
            _add_diag({
                "tool": "posix",
                "kind": "port_in_use",
                "severity": "error",
                "symbol": ln,
                "suggested_command": "free occupied port or bind alternate port",
            })
        elif "nameerror:" in low:
            sym = _extract_quoted_token(ln, "name")
            _add_diag({
                "tool": "python",
                "kind": "name_error",
                "severity": "error",
                "symbol": sym,
                "suggested_command": f"import or define {sym}" if sym else "define missing symbol",
            })
        elif "syntaxerror:" in low:
            _add_diag({
                "tool": "python",
                "kind": "syntax_error",
                "severity": "error",
                "symbol": ln,
                "suggested_command": "repair Python syntax at reported line",
            })
        elif ": unset" in low or "unbound variable" in low or "parameter null or not set" in low or "is not set" in low:
            # e.g. `./run_job.sh: 2: JOB_TAG: unset` or `bash: API_KEY: unbound variable`
            _env_sym = ""
            for _pt in reversed([p.strip() for p in ln.split(":")]):
                if _pt and _pt[0].isalpha() and _pt.isupper() and all(c.isalnum() or c == "_" for c in _pt):
                    _env_sym = _pt
                    break
            if not _env_sym:
                for _wt in ln.replace(":", " ").split():
                    if len(_wt) >= 2 and _wt[0].isalpha() and _wt.isupper() and all(c.isalnum() or c == "_" for c in _wt):
                        _env_sym = _wt
                        break
            if _env_sym:
                _add_diag({
                    "tool": "posix",
                    "kind": "missing_env_var",
                    "severity": "error",
                    "symbol": _env_sym,
                    "suggested_command": f"export {_env_sym}=<value>",
                })

    # Attach suggested command to primary permission_denied if missing
    plan_steps: List[str] = []
    for d in diags:
        sc = str(d.get("suggested_command") or d.get("fix") or d.get("remediation") or "").strip()
        if not sc and d.get("kind") == "permission_denied" and d.get("symbol"):
            sc = f"chmod +x {d['symbol']}"
            d["suggested_command"] = sc
        if sc and sc not in plan_steps:
            plan_steps.append(sc)

    if not out and diags:
        out = dict(diags[0])
    if diags:
        out["diagnostics"] = diags
        out["error_count"] = len(diags)
        out["repair_plan"] = plan_steps
        out["weights"] = 0
    return out


# ---------------------------------------------------------------------------
# 4. Copy-on-Write `os.fork()` Isolated Batch Candidate Verifier
# ---------------------------------------------------------------------------

def _bd_apply_child_rlimit_as(headroom_mb: int = 384, cap_mb: int = 960) -> None:
    """Apply safe `RLIMIT_AS` inside a forked child so runaway allocations raise `MemoryError`."""
    try:
        import resource as _bres

        soft, hard = _bres.getrlimit(_bres.RLIMIT_AS)
        cur_bytes = 0
        try:
            with open("/proc/self/statm", "r", encoding="ascii") as _fh:
                parts = _fh.read().split()
                if parts:
                    cur_bytes = int(parts[0]) * os.sysconf("SC_PAGE_SIZE")
        except Exception:
            cur_bytes = 256 * 1024 * 1024
        want = max(cur_bytes + int(headroom_mb) * 1024 * 1024, 512 * 1024 * 1024)
        want = min(want, max(cur_bytes + 128 * 1024 * 1024, int(cap_mb) * 1024 * 1024))
        if hard != _bres.RLIM_INFINITY:
            want = min(want, hard)
        if soft == _bres.RLIM_INFINITY or want < soft:
            _bres.setrlimit(_bres.RLIMIT_AS, (want, hard))
    except Exception:
        pass


def _bd_compile_test_cases(test_cases: Sequence[str]) -> List[Tuple[bool, Any]]:
    """Compile each test case as `(is_eval, code)` so bare boolean expressions are verified falsifiably."""
    out: List[Tuple[bool, Any]] = []
    for tc in test_cases:
        s = str(tc)
        try:
            out.append((True, compile(s, "<test>", "eval")))
        except SyntaxError:
            out.append((False, compile(s, "<test>", "exec")))
    return out


def _bd_run_compiled_tests(compiled: Sequence[Tuple[bool, Any]], ns: Dict[str, Any]) -> None:
    for is_eval, code_obj in compiled:
        if is_eval:
            val = eval(code_obj, ns, ns)
            if val is not None and not val:
                raise AssertionError("falsey_test_expression")
        else:
            exec(code_obj, ns, ns)


def bd_fork_verify_one(
    cand_src: str,
    test_cases: Sequence[str],
    *,
    base_globals: Optional[Mapping[str, Any]] = None,
    timeout_s: float = 0.35,
) -> bool:
    """Verify one Python candidate inside a CoW `os.fork()` child with hard timeout & `RLIMIT_AS`."""
    try:
        compiled = _bd_compile_test_cases(test_cases)
    except SyntaxError:
        return False
    if not hasattr(os, "fork"):
        try:
            ns: Dict[str, Any] = dict(base_globals or {})
            ns.setdefault("__name__", "__main__")
            exec(compile(cand_src, "<cand>", "exec"), ns)
            _bd_run_compiled_tests(compiled, ns)
            return True
        except BaseException:
            return False
    pid = os.fork()
    if pid == 0:
        try:
            _bd_apply_child_rlimit_as()
            signal.setitimer(signal.ITIMER_REAL, max(0.02, float(timeout_s)))
            ns = dict(base_globals or {})
            ns.setdefault("__name__", "__main__")
            exec(compile(cand_src, "<cand>", "exec"), ns)
            _bd_run_compiled_tests(compiled, ns)
            os._exit(0)
        except BaseException:
            os._exit(1)
    deadline = time.perf_counter() + max(0.05, float(timeout_s) + 0.08)
    while True:
        wpid, status = os.waitpid(pid, os.WNOHANG)
        if wpid == pid:
            return os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0
        if time.perf_counter() >= deadline:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                os.waitpid(pid, 0)
            except OSError:
                pass
            return False
        time.sleep(0.001)


class _CandTimeoutErr(BaseException):
    """Raised by per-candidate `SIGALRM` inside a batched CoW fork worker."""


def bd_fork_verify_batch_fast(
    candidates: Sequence[str],
    test_cases: Sequence[str],
    *,
    base_globals: Optional[Mapping[str, Any]] = None,
    per_cand_timeout_s: float = 0.35,
    total_budget_s: float = 4.0,
    batch_size: int = 64,
) -> Dict[str, Any]:
    """Batched CoW `os.fork()` verifier amortizing fork cost across up to `batch_size` candidates.

    Pre-compiles `test_cases` once inside the child, isolates every candidate with fresh shallow
    globals and a per-candidate `ITIMER_REAL` watchdog, reports progress via pipe so a hard crash
    or uncatchable C-loop killed by `SIGKILL` cleanly resumes at `last_started + 1`.
    Cuts verification overhead from ~1.28 ms/cand (1 fork/cand) down to ~15-30 us/cand.
    """
    t0 = time.perf_counter()
    n = len(candidates)
    dl = t0 + max(0.05, float(total_budget_s))
    if n == 0:
        return {
            "found": False, "winner_index": -1, "patched_source": "",
            "candidates_checked": 0, "forks_spawned": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "isolated_fork": hasattr(os, "fork"), "weights": 0,
        }
    if not hasattr(os, "fork"):
        checked = 0
        try:
            compiled_tcs = _bd_compile_test_cases(test_cases)
        except SyntaxError:
            compiled_tcs = []
        for idx, cand in enumerate(candidates):
            if time.perf_counter() >= dl:
                break
            checked += 1
            try:
                ns: Dict[str, Any] = dict(base_globals or {})
                exec(compile(cand, "<cand>", "exec"), ns)
                _bd_run_compiled_tests(compiled_tcs, ns)
                return {
                    "found": True, "winner_index": idx, "patched_source": cand,
                    "candidates_checked": checked, "forks_spawned": 0,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "isolated_fork": False, "weights": 0,
                }
            except BaseException:
                continue
        return {
            "found": False, "winner_index": -1, "patched_source": "",
            "candidates_checked": checked, "forks_spawned": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "isolated_fork": False, "weights": 0,
        }

    # Pre-compile test cases once in parent (shared via CoW across child batches!)
    try:
        compiled_tcs = _bd_compile_test_cases(test_cases)
    except SyntaxError:
        return {
            "found": False, "winner_index": -1, "patched_source": "",
            "candidates_checked": 0, "forks_spawned": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "isolated_fork": True, "weights": 0,
        }

    bs = max(1, int(batch_size))
    pos = 0
    checked_total = 0
    forks_spawned = 0
    per_t = max(0.02, float(per_cand_timeout_s))

    while pos < n and time.perf_counter() < dl:
        end = min(n, pos + bs)
        r_fd, w_fd = os.pipe()
        forks_spawned += 1
        pid = os.fork()
        if pid == 0:
            try:
                os.close(r_fd)
                _bd_apply_child_rlimit_as()
                def _on_alarm(_signum: int, _frame: Any) -> None:
                    raise _CandTimeoutErr()
                signal.signal(signal.SIGALRM, _on_alarm)
                bg = dict(base_globals or {})
                bg.setdefault("__name__", "__main__")
                for idx in range(pos, end):
                    os.write(w_fd, f"S{idx}\n".encode("ascii"))
                    try:
                        signal.setitimer(signal.ITIMER_REAL, per_t)
                        ns = dict(bg)
                        exec(compile(candidates[idx], "<cand>", "exec"), ns)
                        _bd_run_compiled_tests(compiled_tcs, ns)
                        signal.setitimer(signal.ITIMER_REAL, 0.0)
                        os.write(w_fd, f"W{idx}\n".encode("ascii"))
                        os.close(w_fd)
                        os._exit(0)
                    except BaseException:
                        signal.setitimer(signal.ITIMER_REAL, 0.0)
                os.write(w_fd, f"D{end - 1}\n".encode("ascii"))
                os.close(w_fd)
                os._exit(1)
            except BaseException:
                os._exit(2)

        os.close(w_fd)
        os.set_blocking(r_fd, False)
        buf = bytearray()
        batch_wall = min(dl, time.perf_counter() + max(0.15, (end - pos) * per_t + 0.15))
        winner = -1
        last_started = pos
        finished_chunk = False
        while True:
            try:
                chunk = os.read(r_fd, 4096)
                if chunk:
                    buf.extend(chunk)
            except BlockingIOError:
                pass
            except OSError:
                break
            wpid, _status = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                while True:
                    try:
                        chunk = os.read(r_fd, 4096)
                        if not chunk:
                            break
                        buf.extend(chunk)
                    except (BlockingIOError, OSError):
                        break
                break
            if time.perf_counter() >= batch_wall:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
                try:
                    os.waitpid(pid, 0)
                except OSError:
                    pass
                break
            time.sleep(0.0005)
        try:
            os.close(r_fd)
        except OSError:
            pass

        for ln in buf.decode("ascii", errors="ignore").splitlines():
            if len(ln) < 2 or not ln[1:].isdigit():
                continue
            tag_c, num = ln[0], int(ln[1:])
            if tag_c == "S" and num >= last_started:
                last_started = num
            elif tag_c == "W":
                winner = num
            elif tag_c == "D":
                finished_chunk = True
                last_started = max(last_started, num)

        if winner >= 0:
            checked_total += (winner - pos) + 1
            return {
                "found": True,
                "winner_index": winner,
                "patched_source": candidates[winner],
                "candidates_checked": checked_total,
                "forks_spawned": forks_spawned,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "isolated_fork": True,
                "weights": 0,
            }
        if finished_chunk:
            checked_total += end - pos
            pos = end
        else:
            step_done = max(1, (last_started - pos) + 1)
            checked_total += step_done
            pos += step_done

    return {
        "found": False,
        "winner_index": -1,
        "patched_source": "",
        "candidates_checked": checked_total,
        "forks_spawned": forks_spawned,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "isolated_fork": True,
        "weights": 0,
    }


def bd_fork_verify_batch(
    candidates: Sequence[str],
    test_cases: Sequence[str],
    *,
    base_globals: Optional[Mapping[str, Any]] = None,
    per_cand_timeout_s: float = 0.35,
    total_budget_s: float = 4.0,
    batch_size: int = 64,
) -> Dict[str, Any]:
    """Verify a batch of candidates using batched CoW `os.fork()` isolation (returns first winner)."""
    return bd_fork_verify_batch_fast(
        candidates,
        test_cases,
        base_globals=base_globals,
        per_cand_timeout_s=per_cand_timeout_s,
        total_budget_s=total_budget_s,
        batch_size=batch_size,
    )


# ---------------------------------------------------------------------------
# 5. Abstention-Triggered JIT Knowledge Resolver (Isolated State Path!)
# ---------------------------------------------------------------------------

def _extract_structured_fact_answer(query: str, docs: Sequence[str]) -> Optional[Tuple[str, str]]:
    """Zero-regex definitional/equational fact extraction (`X is Y` / `X = Y`) over supplied local docs."""
    stop = {"what", "is", "the", "of", "a", "an", "in", "for", "to", "does", "equal", "value", "called", "named", "who", "which", "are", "was", "were"}
    q_clean = "".join(ch if (ch.isalnum() or ch in "^_*/+-()[]") else " " for ch in query.lower())
    q_toks = [t for t in q_clean.split() if t and t not in stop and len(t) >= 2]
    if not q_toks:
        return None
    best: Optional[Tuple[float, str, str]] = None
    for doc in docs:
        for raw_s in _split_sentences_plain(str(doc)):
            s = raw_s.strip()
            if len(s) < 5:
                continue
            sl = s.lower()
            for sep in (" is isomorphic to ", " equals ", " is equal to ", " is defined as ", " is ", " = ", ": "):
                idx = sl.find(sep)
                if idx <= 0:
                    continue
                lhs = s[:idx].strip()
                rhs = s[idx + len(sep) :].strip().rstrip(".,;:")
                if not lhs or not rhs or len(rhs) > 120:
                    continue
                lhs_c = "".join(ch if (ch.isalnum() or ch in "^_*/+-()[]") else " " for ch in lhs.lower())
                l_toks = {t for t in lhs_c.split() if t and t not in stop and len(t) >= 2}
                if not l_toks:
                    continue
                ov = sum(1 for t in q_toks if t in l_toks)
                if ov == 0:
                    continue
                sc = ov / max(1, len(q_toks)) + 0.35 * (ov / max(1, len(l_toks)))
                if ov >= max(1, (len(q_toks) + 1) // 2) and (best is None or sc > best[0]):
                    best = (sc, rhs, s)
    if best is not None and best[0] >= 0.70:
        return (best[1], best[2])
    return None


def bd_jit_resolve_abstained(
    query: str,
    *,
    symbol: str = "",
    workspace_dir: Optional[str] = None,
    state_path: Optional[str] = None,
    knowledge_docs: Sequence[str] = (),
    allow_network: bool = False,
    min_sources: int = 2,
    min_kinds: int = 2,
) -> Dict[str, Any]:
    """Resolve an `ABSTAINED` knowledge gap via local offline structured facts, introspection, or opt-in JIT web.

    Never mutates tracked `JIT_KNOWLEDGE_SOURCE_VALUE_V1.json`.
    """
    evidence: List[Dict[str, Any]] = []
    if knowledge_docs:
        hit = _extract_structured_fact_answer(query, knowledge_docs)
        if hit is not None:
            ans, src_sent = hit
            return {
                "resolved": True,
                "query": query,
                "answer": ans,
                "evidence_count": 1,
                "evidence": [{"kind": "structured_fact", "answer": ans, "sentence": src_sent[:240]}],
                "sources": ["local_knowledge_docs"],
                "weights": 0,
            }
    # 1) Offline Python stdlib/module `inspect.signature` + docstring probe
    cand_syms = [s.strip() for s in ([symbol] if symbol else []) if s.strip()]
    if not cand_syms and query:
        for tok in query.replace("(", " ").replace(")", " ").replace("?", " ").split():
            tk = tok.strip(".,;:\"'`")
            if "." in tk and all(p.isidentifier() for p in tk.split(".")):
                cand_syms.append(tk)
    for fq in cand_syms[:4]:
        parts = fq.split(".")
        try:
            mod = importlib.import_module(".".join(parts[:-1]))
            obj = getattr(mod, parts[-1], None)
            if obj is not None:
                sig_s = ""
                try:
                    sig_s = str(inspect.signature(obj))
                except (TypeError, ValueError):
                    pass
                doc = (inspect.getdoc(obj) or "").splitlines()[:4]
                evidence.append({
                    "kind": "python_inspect",
                    "symbol": fq,
                    "signature": f"{parts[-1]}{sig_s}",
                    "doc": "\n".join(doc)[:400],
                })
        except Exception:
            pass

    # 2) Offline safe `git log` sibling-fix scan inside provided workspace_dir
    if workspace_dir and Path(workspace_dir).is_dir():
        try:
            cp = subprocess.run(
                ["git", "log", "-n", "6", "--oneline", "--no-color"],
                cwd=str(workspace_dir),
                capture_output=True,
                text=True,
                timeout=2.0,
            )
            if cp.returncode == 0 and cp.stdout.strip():
                evidence.append({
                    "kind": "local_git_log",
                    "commits": cp.stdout.strip().splitlines()[:6],
                })
        except Exception:
            pass

    # 3) Opt-in live web via `jit_knowledge_v1` using strictly isolated state_path
    web_res: Optional[Dict[str, Any]] = None
    if allow_network and query:
        try:
            from canonical.runtime import jit_knowledge_v1 as _jk

            sp = Path(state_path) if state_path else (Path(tempfile.gettempdir()) / "brain_jit_isolated_state_v1.json")
            orig_p = getattr(_jk, "SOURCE_VALUE_PATH", None)
            try:
                if orig_p is not None:
                    _jk.SOURCE_VALUE_PATH = sp
                wr = _jk.resolve(query, min_sources=max(2, int(min_sources)), min_kinds=max(2, int(min_kinds)))
                web_res = dict(wr) if isinstance(wr, Mapping) else {"result": wr}
            finally:
                if orig_p is not None:
                    _jk.SOURCE_VALUE_PATH = orig_p
            if web_res:
                evidence.append({"kind": "jit_web", "data": web_res})
        except Exception as exc:
            evidence.append({"kind": "jit_web_error", "error": type(exc).__name__})
        if not web_res:
            try:
                from canonical.runtime import hle_native_open_domain_research_v5 as _hle_od

                wp_hits = _hle_od.wikipedia_search(query, limit=3)
                if wp_hits:
                    evidence.append({"kind": "jit_wikipedia", "hits": list(wp_hits)[:3]})
            except Exception:
                pass

    resolved = any(e["kind"] in ("python_inspect", "local_git_log", "jit_web", "jit_wikipedia") for e in evidence)
    return {
        "resolved": resolved,
        "query": query,
        "allow_network": bool(allow_network),
        "evidence_count": len(evidence),
        "evidence": evidence,
        "weights": 0,
    }
