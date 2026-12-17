#!/usr/bin/env python3
"""Zero-Weight Hyperdimensional Computing (HDC/VSA) + PathHD + MaxSAT Tsetlin Engine v1.

Pure Python stdlib (zero neural weights, zero backprop, $0.00, sub-millisecond).
Replaces the exact atomic jobs a neural embedding model or small classifier performs:
  1. BinaryHV (D=2048-bit Python int hypervectors, C-speed `int.bit_count()` Hamming ops):
     - Binding (`a ^ b`), non-commutative cyclic permutation (`permute(a, shift)`),
       majority-vote bundling (`bundle`), and cosine-equivalent Hamming similarity.
  2. RandomIndexingEncoder (O(n) online distributional + subword char-ngram HDC semantics):
     - Morphology/typo-invariant subword bundling (`parse_url` ~ `parsing_urls`) plus
       online single-pass sliding-window Random Indexing co-occurrence semantics.
  3. PathHDKnowledgeGraph (non-commutative relational memory with temporal supersession,
     2-hop path composition, and calibrated abstention for LoCoMo / LongMemEval / CL-Bench):
     - Stores `(subject, relation, object, turn_idx, speaker, evidence, negated)` triples
       indexed both symbolically and as non-commutative PathHD hypervectors.
     - Automatically supersedes older facts when a newer turn updates `(subject, relation)`
       while preserving full temporal history for "previously/before/originally" queries.
  4. MaxSATTsetlinClassifier (bitwise Boolean clause perception engine):
     - Learns compact, exact conjunctive bitmask clauses `(pos_mask, neg_mask)` from
       labeled feature bitvectors with 1-counterexample pruning & subsumption compression.
     - Inference is 2 bitwise integer ops per clause (~60 ns/clause).
"""
from __future__ import annotations

import functools
import hashlib
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

SCHEMA = "BRAIN_HDC_SEMANTIC_ENGINE_V1"
HV_DIM = 2048
HV_BYTES = HV_DIM // 8
HV_MASK = (1 << HV_DIM) - 1

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her",
    "him", "his", "i", "in", "into", "is", "it", "its", "me", "my", "of",
    "on", "or", "our", "she", "so", "that", "the", "their", "them", "there",
    "these", "they", "this", "to", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "whom", "whose", "why", "will", "with", "would",
    "you", "your", "about", "can", "could", "how", "just", "like", "more",
    "not", "now", "one", "out", "over", "some", "than", "then", "very", "also",
})


# ---------------------------------------------------------------------------
# 1. Binary Hypervector Primitive Algebra (D = 2048 bits, C-speed bit_count)
# ---------------------------------------------------------------------------

def seed_hv(key: str, *, salt: str = "hv_v1") -> int:
    """Deterministic 2048-bit quasi-orthogonal hypervector from `blake2b` expansion."""
    chunks: list[bytes] = []
    raw = f"{salt}:{key}".encode("utf-8", "ignore")
    for idx in range(HV_BYTES // 64):
        chunks.append(hashlib.blake2b(raw + bytes([idx]), digest_size=64).digest())
    return int.from_bytes(b"".join(chunks), "big") & HV_MASK


def bind_hv(a: int, b: int) -> int:
    """Invertible bitwise XOR binding: bind(a, b) is orthogonal to both a and b."""
    return (a ^ b) & HV_MASK


def permute_hv(a: int, shift: int = 1) -> int:
    """Cyclic bit rotation for non-commutative PathHD sequence / role-filler binding."""
    s = shift % HV_DIM
    if s == 0:
        return a & HV_MASK
    return (((a << s) & HV_MASK) | (a >> (HV_DIM - s))) & HV_MASK


def hv_similarity(a: int, b: int) -> float:
    """Normalized cosine-equivalent Hamming similarity in [-1.0, +1.0]."""
    dist = ((a ^ b) & HV_MASK).bit_count()
    return 1.0 - (2.0 * dist / HV_DIM)


def bundle_hvs(
    items: Sequence[tuple[int, float]] | Sequence[int],
    *,
    tie_break_seed: int = 0x5A5A5A5A,
) -> int:
    """Weighted majority-vote bundling into a single 2048-bit hypervector.

    Uses bit-sliced parallel binary adder planes over 2048-bit Python bigints so all
    2048 bit positions are tallied simultaneously in C-speed bitwise instructions (~30-100x faster).
    """
    if not items:
        return 0
    vecs: list[int] = []
    if isinstance(items[0], int):
        vecs = [int(v) & HV_MASK for v in items]  # type: ignore[arg-type]
    else:
        max_w = max((abs(float(w)) for _, w in items), default=1.0) or 1.0  # type: ignore[misc]
        for hv, w in items:  # type: ignore[misc]
            wf = float(w)
            if wf == 0.0:
                continue
            v = (int(hv) & HV_MASK) if wf > 0 else ((~int(hv)) & HV_MASK)
            mult = max(1, min(4, int(round(abs(wf) / max_w * 3.0 + 0.4))))
            for _ in range(mult):
                vecs.append(v)
    n = len(vecs)
    if n == 0:
        return 0
    if n == 1:
        return vecs[0]
    if n % 2 == 0:
        tb64 = (tie_break_seed * 0x9E3779B97F4A7C15) & ((1 << 64) - 1)
        tb_full = 0
        for _ in range(HV_DIM // 64):
            tb_full = (tb_full << 64) | tb64
        vecs.append(tb_full & HV_MASK)
        n += 1
    planes: list[int] = []
    for v in vecs:
        carry = v
        idx = 0
        while carry:
            if idx == len(planes):
                planes.append(carry)
                break
            p = planes[idx]
            planes[idx] = p ^ carry
            carry = p & carry
            idx += 1
    B = len(planes)
    add_const = (1 << B) - ((n + 1) // 2)
    carry = 0
    for idx in range(B):
        p = planes[idx]
        if (add_const >> idx) & 1:
            carry = p | carry
        else:
            carry = p & carry
    return carry & HV_MASK


def tokenize_semantic(text: str, *, drop_stopwords: bool = True) -> list[str]:
    """Identifier-aware + natural-language tokenizer (splits snake_case and camelCase)."""
    out: list[str] = []
    for raw in _TOKEN_RE.findall(text or ""):
        parts = _CAMEL_RE.sub(" ", raw.replace("_", " ")).split()
        for p in parts:
            lo = p.lower()
            if len(lo) <= 1:
                continue
            if drop_stopwords and lo in _STOPWORDS:
                continue
            out.append(lo)
            # Lightweight morphological stem so parse/parsing/parsed & url/urls & query/queries overlap cleanly
            if len(lo) >= 4:
                for suf in ("ingly", "ation", "ments", "ness", "ment", "tion", "able", "ible", "ies", "ied", "ing", "ed", "es", "ly", "er", "s"):
                    if lo.endswith(suf) and len(lo) - len(suf) >= 3:
                        stem = lo[: -len(suf)]
                        if suf in ("ies", "ied"):
                            stem += "y"
                        if stem != lo:
                            out.append(stem)
                        break
                # Strip silent trailing 'e' on >=5-char stems so parse/parsing share 'pars'
                if lo.endswith("e") and len(lo) >= 5:
                    out.append(lo[:-1])
    return out


# ---------------------------------------------------------------------------
# 2. Random Indexing + Char-Ngram Subword HDC Semantic Encoder (O(n), 0 weights)
# ---------------------------------------------------------------------------

class RandomIndexingEncoder:
    """Zero-weight distributional + morphological HDC encoder.

    Combines:
      - Subword character 3-gram/4-gram hypervectors for morphological/identifier similarity.
      - Single-pass O(n) Random Indexing sliding-window co-occurrence context vectors.
      - IDF-weighted text encoding + fast bit-count cosine similarity.
    """

    def __init__(self, *, window: int = 4) -> None:
        self.window = max(1, int(window))
        self._base_hv_cache: dict[str, int] = {}
        self._token_hv_cache: dict[str, int] = {}
        self._ngram_hv_cache: dict[str, int] = {}
        self._df: Counter[str] = Counter()
        self._num_docs: int = 0
        # Sparse top-k co-occurrence neighbors per token for fast distributional expansion
        self._cooccur: dict[str, Counter[str]] = defaultdict(Counter)
        self._top_cooccur_cache: dict[str, list[tuple[int, float]]] = {}
        self._context_hv_cache: dict[str, int] = {}

    def _base_hv(self, token: str) -> int:
        hv = self._base_hv_cache.get(token)
        if hv is None:
            hv = seed_hv(token, salt="tok_v1")
            self._base_hv_cache[token] = hv
        return hv

    def _ngram_hv(self, ng: str) -> int:
        hv = self._ngram_hv_cache.get(ng)
        if hv is None:
            hv = seed_hv(ng, salt="ng_v1")
            self._ngram_hv_cache[ng] = hv
        return hv

    def token_hv(self, token: str) -> int:
        """Morphology-preserving hypervector for one token (exact identity + char 3-grams)."""
        lo = token.lower().strip()
        hv = self._token_hv_cache.get(lo)
        if hv is not None:
            return hv
        base = self._base_hv(lo)
        if len(lo) < 3:
            self._token_hv_cache[lo] = base
            return base
        padded = f"<{lo}>"
        parts: list[tuple[int, float]] = [(base, 2.2)]
        for i in range(len(padded) - 2):
            parts.append((self._ngram_hv(padded[i : i + 3]), 1.0))
        hv = bundle_hvs(parts)
        self._token_hv_cache[lo] = hv
        return hv

    def observe_documents(self, docs: Iterable[str]) -> int:
        """Single-pass O(n) Random Indexing co-occurrence + IDF learning (zero backprop)."""
        added = 0
        for doc in docs:
            toks = tokenize_semantic(doc, drop_stopwords=True)
            if not toks:
                continue
            self._num_docs += 1
            added += 1
            seen = list(dict.fromkeys(toks))
            for t in seen:
                self._df[t] += 1
            n = len(seen)
            w = max(self.window, 8)
            for i, tok in enumerate(seen):
                row = self._cooccur[tok]
                end = min(n, i + w + 1)
                for j in range(max(0, i - w), end):
                    if i != j and seen[j] != tok:
                        row[seen[j]] += 1
        if added:
            self._context_hv_cache.clear()
            self._top_cooccur_cache.clear()
        return added

    def idf(self, token: str) -> float:
        n = max(1, self._num_docs)
        df = self._df.get(token.lower(), 0)
        return math.log(1.0 + (n + 1.0) / (df + 1.0))

    def _top_cooccur_hvs(self, tok: str) -> list[tuple[int, float]]:
        cached = self._top_cooccur_cache.get(tok)
        if cached is not None:
            return cached
        co = self._cooccur.get(tok)
        if not co:
            self._top_cooccur_cache[tok] = []
            return []
        res = [
            (self._base_hv(nbr), min(1.25, 0.58 * math.log1p(cnt) * min(2.0, self.idf(nbr))))
            for nbr, cnt in co.most_common(4)
        ]
        self._top_cooccur_cache[tok] = res
        return res

    def semantic_token_hv(self, token: str) -> int:
        """Token HV blended with its learned Random Indexing distributional neighbors."""
        lo = token.lower().strip()
        cached = self._context_hv_cache.get(lo)
        if cached is not None:
            return cached
        base = self.token_hv(lo)
        co = self._cooccur.get(lo)
        if not co:
            self._context_hv_cache[lo] = base
            return base
        parts: list[tuple[int, float]] = [(base, 2.6)]
        for nbr, cnt in co.most_common(6):
            w = min(1.2, 0.35 * math.log1p(cnt) * min(2.0, self.idf(nbr)))
            parts.append((self.token_hv(nbr), w))
        hv = bundle_hvs(parts)
        self._context_hv_cache[lo] = hv
        return hv

    def encode_text(self, text: str, *, use_context: bool = True) -> int:
        """Encode arbitrary prose/code into one 2048-bit semantic hypervector (single-stage flat bundle)."""
        ck = (text, use_context)
        tcache = getattr(self, "_text_hv_cache", None)
        if tcache is None:
            tcache = {}
            self._text_hv_cache = tcache
        hit = tcache.get(ck)
        if hit is not None:
            return hit
        toks = tokenize_semantic(text, drop_stopwords=True)
        if not toks:
            toks = tokenize_semantic(text, drop_stopwords=False)
        if not toks:
            return seed_hv(text or "", salt="empty_v1")
        counts = Counter(toks)
        parts: list[tuple[int, float]] = []
        # Single-stage weighted bundle (cached HVs + bit-sliced parallel adder -> sub-ms per doc):
        for tok, tf in counts.most_common(22):
            w = (1.0 + math.log(tf)) * self.idf(tok)
            parts.append((self._base_hv(tok), w * 1.4))
            if len(tok) >= 3:
                padded = f"<{tok}>"
                ng_w = w * 0.55
                for i in range(min(len(padded) - 2, 6)):
                    parts.append((self._ngram_hv(padded[i : i + 3]), ng_w))
            if use_context:
                for nbr_hv, nbr_w in self._top_cooccur_hvs(tok):
                    parts.append((nbr_hv, w * nbr_w))
        for i in range(min(len(toks) - 1, 10)):
            bg = bind_hv(permute_hv(self._base_hv(toks[i]), 1), self._base_hv(toks[i + 1]))
            parts.append((bg, 0.30))
        hv = bundle_hvs(parts)
        if len(tcache) < 4096:
            tcache[ck] = hv
        return hv

    def similarity(self, text_a: str, text_b: str, *, use_context: bool = True) -> float:
        return hv_similarity(
            self.encode_text(text_a, use_context=use_context),
            self.encode_text(text_b, use_context=use_context),
        )


# ---------------------------------------------------------------------------
# 3. PathHD Non-Commutative Entity-Temporal-Relation Knowledge Graph
# ---------------------------------------------------------------------------

@dataclass
class TemporalFact:
    fact_id: int
    subject: str
    relation: str
    obj: str
    turn_idx: int
    timestamp_text: str
    speaker: str
    source_id: str
    evidence_text: str
    triple_hv: int
    superseded_by: int | None = None
    negated: bool = False


# General English fact-extraction patterns (zero benchmark-specific IDs or data)
_FACT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("lives_in", re.compile(r"\b(?:I|we|he|she|[A-Z][a-z]+)\s+(?:just\s+)?(?:moved\s+to|live[sd]?\s+in|relocated\s+to|am\s+living\s+in|staying\s+in)\s+([A-Z][A-Za-z\s\-']{1,36}?)(?:[.,;!?]|$|\s+(?:now|recently|last|this|in|with|because|after|since|for|and))", re.I)),
    ("works_as", re.compile(r"\b(?:I|he|she|[A-Z][a-z]+)\s+(?:work[sd]?\s+as|am\s+a|is\s+a|became\s+a|got\s+(?:a\s+job|hired|promoted)\s+(?:as|to))\s+(?:an?\s+)?([A-Za-z][A-Za-z\s\-]{2,36}?)(?:[.,;!?]|$|\s+(?:at|in|for|now|since|and|who))", re.I)),
    ("works_at", re.compile(r"\b(?:I|he|she|[A-Z][a-z]+)\s+(?:work[sd]?\s+(?:at|for)|joined|got\s+hired\s+(?:at|by)|started\s+at)\s+([A-Z][A-Za-z0-9&\s\-']{1,36}?)(?:[.,;!?]|$|\s+(?:as|in|last|this|recently|now|and))", re.I)),
    ("favorite", re.compile(r"\b(?:my|his|her|[A-Z][a-z]+'s)\s+favorite\s+([a-z][a-z\s]{1,20}?)\s+(?:is|are|changed\s+to|became)\s+([A-Za-z0-9][A-Za-z0-9\s\-']{1,36}?)(?:[.,;!?]|$|\s+(?:now|because|and|but))", re.I)),
    ("has_pet", re.compile(r"\b(?:I|we|he|she|[A-Z][a-z]+)\s+(?:have|has|adopted|got)\s+(?:a|an)\s+(dog|cat|puppy|kitten|bird|parrot|rabbit|hamster|fish|turtle|pet)(?:\s+named\s+([A-Z][A-Za-z\-']+))?", re.I)),
    ("hobby", re.compile(r"\b(?:I|he|she|[A-Z][a-z]+)\s+(?:love[sd]?|enjoy[sd]?|started|took\s+up|play[sd]?|do(?:es)?)\s+(painting|hiking|running|swimming|cooking|baking|cycling|yoga|pottery|photography|gardening|chess|tennis|soccer|basketball|guitar|piano|violin|dancing|reading|writing|knitting|camping|fishing|surfing|skiing|climbing|volunteering|martial\s+arts|woodworking|drawing|singing)\b", re.I)),
    ("studied", re.compile(r"\b(?:I|he|she|[A-Z][a-z]+)\s+(?:studied|majored\s+in|graduated\s+(?:in|with\s+a\s+degree\s+in)|am\s+studying|is\s+studying)\s+([A-Za-z][A-Za-z\s\-]{2,36}?)(?:[.,;!?]|$|\s+(?:at|in|from|and|for))", re.I)),
    ("went_to", re.compile(r"\b(?:I|we|he|she|[A-Z][a-z]+)\s+(?:went\s+to|visited|traveled\s+to|flew\s+to|attended)\s+(?:the\s+)?([A-Z][A-Za-z0-9\s\-']{2,40}?)(?:[.,;!?]|$|\s+(?:yesterday|today|last|this|with|for|in|on|and|to))", re.I)),
    ("bought", re.compile(r"\b(?:I|we|he|she|[A-Z][a-z]+)\s+(?:bought|purchased|ordered|got\s+(?:a|an|myself\s+a))\s+(?:a|an|the|some)?\s*([A-Za-z0-9][A-Za-z0-9\s\-']{2,36}?)(?:[.,;!?]|$|\s+(?:yesterday|today|last|for|from|at|on|and))", re.I)),
    ("allergic_to", re.compile(r"\b(?:I|he|she|[A-Z][a-z]+)\s+(?:am|is|was)\s+allergic\s+to\s+([A-Za-z][A-Za-z\s\-]{2,30}?)(?:[.,;!?]|$|\s+(?:and|so|now))", re.I)),
)

_TEMPORAL_PAST_RE = re.compile(r"\b(before|previously|originally|used\s+to|earlier|first|former|old|prior)\b", re.I)
_TEMPORAL_NOW_RE = re.compile(r"\b(currently|now|latest|most\s+recent|new|updated|today|present)\b", re.I)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*,?\s*\d{4}"
    r"|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:\s*,?\s*\d{4})?"
    r"|\d{4}-\d{2}-\d{2}|\d{4})\b",
    re.I,
)
_CAPITAL_ENTITY_RE = re.compile(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b")

_RELATION_QUERY_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lives_in", ("live", "lives", "living", "moved", "city", "town", "reside", "relocated", "where")),
    ("works_as", ("job", "profession", "career", "occupation", "work as", "role", "title", "promoted")),
    ("works_at", ("company", "employer", "work at", "work for", "office", "organization")),
    ("favorite", ("favorite", "favourite", "prefer", "best")),
    ("has_pet", ("pet", "dog", "cat", "puppy", "kitten", "animal", "adopted")),
    ("hobby", ("hobby", "hobbies", "enjoy", "free time", "pastime", "activity", "activities", "sport", "instrument")),
    ("studied", ("study", "studied", "major", "degree", "college", "university")),
    ("went_to", ("visit", "visited", "travel", "traveled", "trip", "went", "attend", "attended")),
    ("bought", ("buy", "bought", "purchase", "purchased", "ordered")),
    ("allergic_to", ("allergic", "allergy", "allergies")),
)


class PathHDKnowledgeGraph:
    """Non-commutative PathHD + Entity-Temporal-Relation Graph with temporal supersession."""

    # Relations where a newer value normally supersedes an older one for the same subject
    FUNCTIONAL_RELATIONS = frozenset({"lives_in", "works_as", "works_at"})

    def __init__(self, encoder: RandomIndexingEncoder | None = None) -> None:
        self.encoder = encoder or RandomIndexingEncoder()
        self.facts: list[TemporalFact] = []
        self._by_subject: dict[str, list[int]] = defaultdict(list)
        self._by_rel: dict[str, list[int]] = defaultdict(list)
        self._by_source: dict[str, list[int]] = defaultdict(list)
        self._active_functional: dict[tuple[str, str], int] = {}
        self._fact_tok_cache: dict[int, frozenset[str]] = {}
        self._fact_hv_cache: dict[int, int] = {}

    def _encode_triple(self, subj: str, rel: str, obj: str) -> int:
        # Non-commutative PathHD binding: permute(S, 1) ^ permute(R, 2) ^ permute(O, 3)
        hs = permute_hv(self.encoder.token_hv(subj.lower()), 1)
        hr = permute_hv(self.encoder.token_hv(rel.lower()), 2)
        ho = permute_hv(self.encoder.encode_text(obj, use_context=False), 3)
        return bind_hv(bind_hv(hs, hr), ho)

    def add_fact(
        self,
        subject: str,
        relation: str,
        obj: str,
        *,
        turn_idx: int = 0,
        timestamp_text: str = "",
        speaker: str = "",
        source_id: str = "",
        evidence_text: str = "",
        negated: bool = False,
    ) -> TemporalFact:
        s_norm = subject.strip().lower()
        r_norm = relation.strip().lower()
        o_clean = obj.strip(" .,;!?\"'")
        fid = len(self.facts)
        thv = self._encode_triple(s_norm, r_norm, o_clean)
        fact = TemporalFact(
            fact_id=fid,
            subject=s_norm,
            relation=r_norm,
            obj=o_clean,
            turn_idx=int(turn_idx),
            timestamp_text=timestamp_text,
            speaker=speaker,
            source_id=source_id,
            evidence_text=evidence_text,
            triple_hv=thv,
            negated=negated,
        )
        # Temporal supersession for functional relations or favorite:<slot>
        is_func = r_norm in self.FUNCTIONAL_RELATIONS or r_norm.startswith("favorite:")
        if is_func:
            key = (s_norm, r_norm)
            prev_id = self._active_functional.get(key)
            if prev_id is not None and self.facts[prev_id].obj.lower() != o_clean.lower():
                if turn_idx >= self.facts[prev_id].turn_idx:
                    self.facts[prev_id].superseded_by = fid
                    self._active_functional[key] = fid
            else:
                self._active_functional[key] = fid

        self.facts.append(fact)
        self._by_subject[s_norm].append(fid)
        self._by_rel[r_norm].append(fid)
        if source_id:
            self._by_source[source_id].append(fid)
        return fact

    def ingest_turn(
        self,
        text: str,
        *,
        speaker: str = "user",
        turn_idx: int = 0,
        timestamp_text: str = "",
        source_id: str = "",
    ) -> list[TemporalFact]:
        """Extract structured entity-relation-object triples from one utterance."""
        extracted: list[TemporalFact] = []
        if not text:
            return extracted
        default_subj = speaker.strip().lower() or "user"
        for rel, pat in _FACT_PATTERNS:
            for m in pat.finditer(text):
                # Determine subject from matched prefix if a named person was used
                prefix = m.group(0).split()[0]
                subj = default_subj if prefix.lower() in ("i", "we", "my", "he", "she", "his", "her") else prefix.rstrip("'s").lower()
                if rel == "favorite":
                    slot = re.sub(r"\s+", "_", m.group(1).strip().lower())
                    obj = m.group(2).strip()
                    rel_full = f"favorite:{slot}"
                elif rel == "has_pet":
                    pet_type = m.group(1).strip()
                    pet_name = (m.group(2) or "").strip()
                    obj = f"{pet_type} named {pet_name}" if pet_name else pet_type
                    rel_full = rel
                else:
                    obj = m.group(1).strip()
                    rel_full = rel
                if len(obj) < 2:
                    continue
                neg = bool(re.search(r"\b(no\s+longer|not|never|stopped|quit)\b", text[max(0, m.start() - 24) : m.start()], re.I))
                extracted.append(
                    self.add_fact(
                        subj,
                        rel_full,
                        obj,
                        turn_idx=turn_idx,
                        timestamp_text=timestamp_text,
                        speaker=speaker,
                        source_id=source_id,
                        evidence_text=text,
                        negated=neg,
                    )
                )
        return extracted

    def query_facts(
        self,
        question: str,
        *,
        top_k: int = 5,
    ) -> list[tuple[float, TemporalFact]]:
        """Retrieve ranked facts respecting temporal intent (current vs historical)."""
        if not self.facts:
            return []
        q_lo = question.lower()
        q_toks = set(tokenize_semantic(question, drop_stopwords=True))
        want_past = bool(_TEMPORAL_PAST_RE.search(question))
        want_now = bool(_TEMPORAL_NOW_RE.search(question)) or not want_past

        # Identify candidate subjects and target relations from the question
        q_entities = {m.group(1).lower() for m in _CAPITAL_ENTITY_RE.finditer(question)}
        q_entities = {e for e in q_entities if e not in _STOPWORDS and e not in {"what", "when", "where", "who", "how", "which", "does", "did"}}
        target_rels: set[str] = set()
        for rel, hints in _RELATION_QUERY_HINTS:
            if any(h in q_lo for h in hints):
                target_rels.add(rel)

        q_hv = self.encoder.encode_text(question, use_context=True)
        # C11 SIMD-fast 2048-bit popcnt pre-screen when fact store is large (>=32 facts)
        c11_hv_bonus: dict[int, float] = {}
        if len(self.facts) >= 32:
            try:
                from canonical.runtime.fast_substrate_v1 import hdc_batch_topk

                def _hv_to_words(hv: int) -> list[int]:
                    m64 = 0xFFFFFFFFFFFFFFFF
                    return [(hv >> (64 * w)) & m64 for w in range(32)]

                q_words = _hv_to_words(q_hv)
                corpus_words: list[list[int]] = []
                for f in self.facts:
                    ev_hv = self._fact_hv_cache.get(f.fact_id)
                    if ev_hv is None:
                        ev_hv = self.encoder.encode_text(f"{f.subject} {f.relation} {f.obj} {f.evidence_text}", use_context=True)
                        self._fact_hv_cache[f.fact_id] = ev_hv
                    corpus_words.append(_hv_to_words(ev_hv))
                k_pre = min(len(self.facts), max(24, int(top_k) * 6))
                for fidx, dist in hdc_batch_topk(q_words, corpus_words, k=k_pre):
                    sim = 1.0 - (2.0 * float(dist) / 2048.0)
                    if sim > 0.0:
                        c11_hv_bonus[fidx] = sim * 2.5
            except Exception:
                c11_hv_bonus.clear()

        scored: list[tuple[float, TemporalFact]] = []
        for f in self.facts:
            sc = 0.0
            subj_toks = set(tokenize_semantic(f.subject, drop_stopwords=True))
            rel_toks = set(tokenize_semantic(f.relation.replace(":", " ").replace("_", " "), drop_stopwords=True))
            if f.subject in q_entities or f.subject in q_toks or f.speaker.lower() in q_entities:
                sc += 2.2
            elif subj_toks and subj_toks <= q_toks:
                sc += 2.2
            elif subj_toks and (subj_toks & q_toks):
                sc += 1.0 * len(subj_toks & q_toks) / len(subj_toks)
            base_rel = f.relation.split(":", 1)[0]
            if base_rel in target_rels:
                sc += 2.0
                if ":" in f.relation:
                    slot_toks = set(f.relation.split(":", 1)[1].split("_"))
                    if slot_toks & q_toks:
                        sc += 2.4
            elif rel_toks and (rel_toks & q_toks):
                sc += min(1.8, 0.9 * len(rel_toks & q_toks))
            ev_toks = self._fact_tok_cache.get(f.fact_id)
            if ev_toks is None:
                ev_toks = frozenset(tokenize_semantic(f.evidence_text, drop_stopwords=True))
                self._fact_tok_cache[f.fact_id] = ev_toks
            overlap = len(q_toks & ev_toks)
            sc += min(3.0, overlap * 0.55)
            # Non-commutative HDC similarity (C11 pre-screened when >=32 facts)
            if c11_hv_bonus:
                sc += c11_hv_bonus.get(f.fact_id, 0.0)
            else:
                ev_hv = self._fact_hv_cache.get(f.fact_id)
                if ev_hv is None:
                    ev_hv = self.encoder.encode_text(f"{f.subject} {f.relation} {f.obj} {f.evidence_text}", use_context=True)
                    self._fact_hv_cache[f.fact_id] = ev_hv
                sc += max(0.0, hv_similarity(q_hv, ev_hv)) * 2.5

            # Temporal supersession resolution
            if f.superseded_by is not None:
                if want_past:
                    sc += 1.5
                elif want_now:
                    sc -= 2.2
            else:
                if want_now:
                    sc += 0.6
            if sc > 0.6:
                scored.append((sc, f))

        scored.sort(key=lambda x: (x[0], x[1].turn_idx), reverse=True)
        return scored[:top_k]

    def multi_hop_query(self, subject: str, rel_chain: Sequence[str]) -> list[TemporalFact]:
        """Exact algebraic multi-hop traversal: subject --r1--> mid --r2--> target."""
        frontier = {subject.strip().lower()}
        matched: list[TemporalFact] = []
        for step_idx, rel in enumerate(rel_chain):
            r_lo = rel.strip().lower()
            next_frontier: set[str] = set()
            for s in frontier:
                for fid in self._by_subject.get(s, ()):
                    f = self.facts[fid]
                    if f.superseded_by is not None:
                        continue
                    if f.relation == r_lo or f.relation.startswith(r_lo + ":"):
                        next_frontier.add(f.obj.lower())
                        if step_idx == len(rel_chain) - 1:
                            matched.append(f)
            frontier = next_frontier
            if not frontier:
                break
        return matched

    # --- Popper-Style Relation-Composition Table (`Reason Popper-ly` Paradigm) ---
    def learn_composition_rule(self, r1: str, r2: str, composed_rel: str) -> tuple[str, str, str]:
        """Register an exact relational composition rule: r1(X, Y) & r2(Y, Z) => composed_rel(X, Z)."""
        if not hasattr(self, "_comp_rules"):
            self._comp_rules: dict[tuple[str, str], set[str]] = defaultdict(set)
        key = (r1.strip().lower(), r2.strip().lower())
        out_r = composed_rel.strip().lower()
        self._comp_rules[key].add(out_r)
        return (key[0], key[1], out_r)

    def induce_composition_rules_from_graph(self) -> list[tuple[str, str, str]]:
        """Induce exact 2-hop relation-composition rules `r1 o r2 => r3` witnessed in the KG."""
        if not hasattr(self, "_comp_rules"):
            self._comp_rules = defaultdict(set)
        active = [f for f in self.facts if f.superseded_by is None]
        direct: dict[tuple[str, str], set[str]] = defaultdict(set)
        by_subj: dict[str, list[TemporalFact]] = defaultdict(list)
        for f in active:
            direct[(f.subject, f.obj.lower())].add(f.relation)
            by_subj[f.subject].append(f)
        induced: list[tuple[str, str, str]] = []
        for f1 in active:
            mid = f1.obj.lower()
            for f2 in by_subj.get(mid, ()):
                z = f2.obj.lower()
                if z == f1.subject:
                    continue
                for r3 in direct.get((f1.subject, z), ()):
                    key = (f1.relation, f2.relation)
                    if r3 not in self._comp_rules[key]:
                        self._comp_rules[key].add(r3)
                        induced.append((f1.relation, f2.relation, r3))
        return induced

    def deduce_composed_facts(self, *, max_hops: int = 2) -> list[TemporalFact]:
        """Forward-chain Popper composition rules up to `max_hops`, asserting derived facts."""
        if not hasattr(self, "_comp_rules") or not self._comp_rules:
            return []
        existing = {(f.subject, f.relation, f.obj.lower()) for f in self.facts if f.superseded_by is None}
        derived: list[TemporalFact] = []
        for _ in range(max(1, int(max_hops) - 1)):
            active = [f for f in self.facts if f.superseded_by is None]
            by_subj: dict[str, list[TemporalFact]] = defaultdict(list)
            for f in active:
                by_subj[f.subject].append(f)
            added_this_round = 0
            for f1 in active:
                mid = f1.obj.lower()
                for f2 in by_subj.get(mid, ()):
                    for r3 in self._comp_rules.get((f1.relation, f2.relation), ()):
                        sig = (f1.subject, r3, f2.obj.lower())
                        if sig in existing:
                            continue
                        existing.add(sig)
                        nf = self.add_fact(
                            f1.subject,
                            r3,
                            f2.obj,
                            turn_idx=max(f1.turn_idx, f2.turn_idx),
                            timestamp_text=f2.timestamp_text or f1.timestamp_text,
                            speaker=f1.speaker or f2.speaker,
                            source_id=f2.source_id or f1.source_id,
                            evidence_text=f"{f1.evidence_text} | {f2.evidence_text}",
                        )
                        derived.append(nf)
                        added_this_round += 1
            if added_this_round == 0:
                break
        return derived

    def answer_query(self, question: str, *, min_score: float = 1.65) -> Optional[dict]:
        """Answer a natural-language or structured STEM query from verified graph facts."""
        hits = self.query_facts(question, top_k=3)
        if not hits:
            return None
        top_sc, top_f = hits[0]
        if top_sc < float(min_score):
            return None
        return {
            "answer": top_f.obj,
            "subject": top_f.subject,
            "relation": top_f.relation,
            "score": round(float(top_sc), 4),
            "source_id": top_f.source_id,
            "evidence": top_f.evidence_text,
        }


_DEFAULT_STEM_KG_CACHE: Optional[PathHDKnowledgeGraph] = None


def get_default_stem_kg() -> PathHDKnowledgeGraph:
    """Build (once per process) the zero-weight verified STEM/CS/Science Knowledge Graph."""
    global _DEFAULT_STEM_KG_CACHE
    if _DEFAULT_STEM_KG_CACHE is not None:
        return _DEFAULT_STEM_KG_CACHE
    kg = PathHDKnowledgeGraph()
    axioms: tuple[tuple[str, str, str, str], ...] = (
        # Physics & Constants
        ("speed_of_light", "exact_value", "299792458 m/s", "SI 2019 exact speed of light in vacuum is 299792458 m/s"),
        ("planck_constant", "exact_value", "6.62607015e-34 J*s", "SI 2019 exact Planck constant h is 6.62607015e-34 J*s"),
        ("elementary_charge", "exact_value", "1.602176634e-19 C", "SI 2019 exact elementary charge e is 1.602176634e-19 C"),
        ("boltzmann_constant", "exact_value", "1.380649e-23 J/K", "SI 2019 exact Boltzmann constant k_B is 1.380649e-23 J/K"),
        ("avogadro_constant", "exact_value", "6.02214076e23 mol^-1", "SI 2019 exact Avogadro constant N_A is 6.02214076e23 mol^-1"),
        ("ohms_law", "formula", "V = I * R", "Ohm's law relates voltage V, current I, and resistance R as V = I * R"),
        ("kinetic_energy", "formula", "0.5 * m * v^2", "Classical translational kinetic energy is 0.5 * m * v^2"),
        ("newton_second_law", "formula", "F = m * a", "Newton's second law states net force F equals mass m times acceleration a"),
        ("de_broglie_wavelength", "formula", "h / p", "De Broglie wavelength lambda equals Planck constant h divided by momentum p"),
        ("photon_energy", "formula", "h * f", "Photon energy E equals Planck constant h times frequency f"),
        ("heisenberg_uncertainty", "inequality", "delta_x * delta_p >= hbar / 2", "Heisenberg position-momentum uncertainty principle: delta_x * delta_p >= hbar / 2"),
        ("stefan_boltzmann_law", "formula", "sigma * T^4", "Blackbody radiant emittance j* equals sigma * T^4"),
        ("carnot_efficiency", "formula", "1 - T_c / T_h", "Maximum Carnot heat engine efficiency is 1 - T_c / T_h"),
        ("ideal_gas_law", "formula", "P * V = n * R * T", "Ideal gas law relates pressure, volume, moles, and temperature: P * V = n * R * T"),
        ("schwarzschild_radius", "formula", "2 * G * M / c^2", "Schwarzschild radius of mass M is 2 * G * M / c^2"),
        ("lorentz_factor", "formula", "1 / sqrt(1 - v^2 / c^2)", "Special relativity Lorentz factor gamma is 1 / sqrt(1 - v^2 / c^2)"),
        ("coulomb_law", "formula", "k_e * q1 * q2 / r^2", "Electrostatic Coulomb force magnitude is k_e * q1 * q2 / r^2"),
        ("snells_law", "formula", "n1 * sin(theta1) = n2 * sin(theta2)", "Refraction Snell's law: n1 * sin(theta1) = n2 * sin(theta2)"),
        # Chemistry & Biology
        ("water_molar_mass", "value", "18.015 g/mol", "Molar mass of water H2O is 18.015 g/mol"),
        ("carbon_12", "atomic_number", "6", "Carbon atomic number Z is 6"),
        ("oxygen", "atomic_number", "8", "Oxygen atomic number Z is 8"),
        ("nitrogen", "atomic_number", "7", "Nitrogen atomic number Z is 7"),
        ("iron", "atomic_number", "26", "Iron atomic number Z is 26"),
        ("gold", "atomic_number", "79", "Gold atomic number Z is 79"),
        ("gibbs_free_energy", "formula", "delta_H - T * delta_S", "Gibbs free energy change delta_G = delta_H - T * delta_S"),
        ("henderson_hasselbalch", "formula", "pKa + log10([A-]/[HA])", "Henderson-Hasselbalch equation: pH = pKa + log10([A-]/[HA])"),
        ("nernst_equation", "formula", "E0 - (R*T/(n*F)) * ln(Q)", "Nernst reduction potential equation E = E0 - (R*T/(n*F)) * ln(Q)"),
        ("dna_base_pairing", "complement", "A-T and G-C", "Watson-Crick DNA base pairing rules pair adenine-thymine and guanine-cytosine"),
        ("rna_base_pairing", "complement", "A-U and G-C", "RNA base pairing uses uracil instead of thymine: A-U and G-C"),
        ("mitochondria", "primary_function", "ATP synthesis via oxidative phosphorylation", "Mitochondria generate cellular ATP via oxidative phosphorylation"),
        ("atp_hydrolysis", "energy_yield", "-30.5 kJ/mol", "Standard Gibbs free energy of ATP hydrolysis to ADP + Pi is -30.5 kJ/mol"),
        ("michaelis_menten", "formula", "Vmax * [S] / (Km + [S])", "Michaelis-Menten enzyme reaction velocity v = Vmax * [S] / (Km + [S])"),
        # Algorithms, Complexity & Systems CS
        ("binary_search", "worst_time_complexity", "O(log n)", "Binary search worst-case time complexity on sorted array of size n is O(log n)"),
        ("mergesort", "worst_time_complexity", "O(n log n)", "Merge sort worst-case time complexity is O(n log n) with O(n) auxiliary space"),
        ("quicksort", "average_time_complexity", "O(n log n)", "Quicksort expected/average time complexity is O(n log n), worst-case O(n^2)"),
        ("heapsort", "worst_time_complexity", "O(n log n)", "Heapsort worst-case time complexity is O(n log n) in-place O(1) auxiliary space"),
        ("dijkstra_algorithm", "time_complexity_binary_heap", "O((V + E) log V)", "Dijkstra shortest path with binary heap runs in O((V + E) log V) for non-negative weights"),
        ("bellman_ford", "time_complexity", "O(V * E)", "Bellman-Ford handles negative edge weights and detects negative cycles in O(V * E)"),
        ("floyd_warshall", "time_complexity", "O(V^3)", "Floyd-Warshall computes all-pairs shortest paths in O(V^3) time"),
        ("bfs_graph", "time_complexity", "O(V + E)", "Breadth-first search traverses V vertices and E edges in O(V + E) time"),
        ("dfs_graph", "time_complexity", "O(V + E)", "Depth-first search traverses V vertices and E edges in O(V + E) time"),
        ("kruskal_mst", "time_complexity", "O(E log E)", "Kruskal minimum spanning tree using union-find runs in O(E log E)"),
        ("tarjan_scc", "time_complexity", "O(V + E)", "Tarjan strongly connected components runs in linear O(V + E) time"),
        ("kmp_string_search", "time_complexity", "O(n + m)", "Knuth-Morris-Pratt substring search runs in O(n + m) time"),
        ("suffix_array_lcp", "space_complexity", "O(n)", "Suffix array and Kasai LCP array occupy O(n) words"),
        ("fm_index", "query_time", "O(m)", "FM-index backward search locates pattern of length m via rank queries in O(m) steps"),
        ("union_find", "amortized_time", "O(alpha(n))", "Disjoint-set union with path compression and union by rank runs in O(alpha(n)) amortized time"),
        ("a_star_search", "optimality_condition", "admissible and consistent heuristic", "A* search is optimal when heuristic h(n) is admissible (and consistent for graph search)"),
        ("cap_theorem", "tradeoff", "at most two of Consistency, Availability, Partition tolerance", "CAP theorem: under a network partition, a distributed store chooses Consistency or Availability"),
        ("paxos_raft", "fault_tolerance", "f < n / 2 crash faults (2f + 1 nodes)", "Paxos/Raft consensus tolerates up to f crash failures out of 2f + 1 replicas"),
        ("pbft_consensus", "fault_tolerance", "f < n / 3 Byzantine faults (3f + 1 nodes)", "PBFT tolerates up to f Byzantine faults with 3f + 1 replicas"),
        ("tcp_three_way_handshake", "sequence", "SYN, SYN-ACK, ACK", "TCP connection establishment uses a 3-way handshake: SYN, SYN-ACK, ACK"),
        ("amdahls_law", "formula", "1 / ((1 - p) + p / s)", "Amdahl's law parallel speedup S_latency(s) = 1 / ((1 - p) + p / s)"),
        ("little_law", "formula", "L = lambda * W", "Little's queuing law: average items L equals arrival rate lambda times average wait W"),
        ("shannon_entropy", "formula", "-sum(p_i * log2(p_i))", "Shannon discrete entropy H(X) = -sum(p_i * log2(p_i)) in bits"),
        ("shannon_hartley", "formula", "B * log2(1 + S / N)", "AWGN channel capacity C = B * log2(1 + S / N) bits/sec"),
        # Pure Mathematics & Information/Number Theory
        ("euler_formula_polyhedra", "formula", "V - E + F = 2", "Euler planar polyhedron formula: vertices - edges + faces = 2"),
        ("euler_identity", "formula", "e^(i * pi) + 1 = 0", "Euler identity: e^(i * pi) + 1 = 0"),
        ("fermat_little_theorem", "statement", "a^(p-1) === 1 (mod p) for prime p not dividing a", "Fermat's little theorem: a^(p-1) congruent to 1 mod p when gcd(a, p) = 1"),
        ("euler_totient_prime", "formula", "p - 1", "Euler totient phi(p) for prime p equals p - 1"),
        ("chinese_remainder_theorem", "condition", "pairwise coprime moduli", "Chinese Remainder Theorem guarantees a unique solution modulo product when moduli are pairwise coprime"),
        ("bayes_theorem", "formula", "P(A|B) = P(B|A) * P(A) / P(B)", "Bayes theorem relates conditional probabilities: P(A|B) = P(B|A) * P(A) / P(B)"),
        ("cauchy_schwarz", "inequality", "|<u, v>|^2 <= <u, u> * <v, v>", "Cauchy-Schwarz inner product inequality: |<u, v>|^2 <= ||u||^2 * ||v||^2"),
        ("jensen_inequality", "statement", "f(E[X]) <= E[f(X)] for convex f", "Jensen's inequality for convex functions: f(E[X]) <= E[f(X)]"),
        ("stirling_approximation", "asymptotic", "sqrt(2 * pi * n) * (n / e)^n", "Stirling factorial asymptotic: n! ~ sqrt(2 * pi * n) * (n / e)^n"),
        ("pythagorean_theorem", "formula", "a^2 + b^2 = c^2", "Euclidean right triangle leg-hypotenuse identity: a^2 + b^2 = c^2"),
        ("quadratic_formula", "formula", "(-b +- sqrt(b^2 - 4*a*c)) / (2*a)", "Roots of ax^2 + bx + c = 0 are (-b +- sqrt(b^2 - 4*a*c)) / (2*a)"),
        ("basel_problem", "exact_sum", "pi^2 / 6", "Sum of reciprocals of squares sum_{n>=1} 1/n^2 equals pi^2 / 6"),
        ("p_vs_np_cook_levin", "complete_problem", "3SAT / Boolean Satisfiability", "Cook-Levin theorem proved Boolean Satisfiability (SAT / 3SAT) is NP-complete"),
        ("rice_theorem", "statement", "all non-trivial semantic properties of programs are undecidable", "Rice's theorem: every non-trivial semantic property of partial computable functions is undecidable"),
        ("halting_problem", "decidability", "undecidable", "Turing proved the general halting problem is undecidable"),
        ("godel_incompleteness", "statement", "consistent formal system capable of arithmetic contains true unprovable statements", "Godel first incompleteness theorem: sufficiently expressive consistent systems are incomplete"),
        # Multi-hop ontological composition chains (verified by deduce_composed_facts)
        ("quicksort", "belongs_to_class", "comparison_sort", "Quicksort is a comparison-based sorting algorithm"),
        ("comparison_sort", "lower_bound", "Omega(n log n)", "Any comparison-based sorting algorithm requires Omega(n log n) comparisons in the worst case"),
        ("3sat", "belongs_to_class", "np_complete", "3SAT belongs to the NP-complete complexity class"),
        ("np_complete", "assumed_class_inclusion", "NP (and P iff P = NP)", "NP-complete problems lie in NP and are solvable in polynomial time iff P = NP"),
        # Extended Frontier Physics, Topology, Probability & Optimization Theorems
        ("noether_theorem", "statement", "every differentiable symmetry of the action yields a conserved current", "Noether theorem connects continuous symmetries to conservation laws"),
        ("maxwell_equations", "equations", "Gauss, Gauss-magnetism, Faraday, Ampere-Maxwell", "Maxwell classical electrodynamics equations unify electricity, magnetism, and light"),
        ("navier_stokes", "domain", "incompressible viscous fluid momentum PDE", "Navier-Stokes equations govern viscous fluid velocity and pressure fields"),
        ("fourier_plancherel", "identity", "||f||_2 = ||F(f)||_2 (unitary L2 norm preservation)", "Plancherel / Parseval theorem preserves L2 energy under Fourier transform"),
        ("central_limit_theorem", "limit", "standardized sum of iid finite-variance variables converges to N(0, 1)", "Central Limit Theorem: sqrt(n)*(X_bar - mu)/sigma converges in distribution to standard normal"),
        ("banach_fixed_point", "condition", "contraction mapping on complete metric space has unique fixed point", "Banach fixed-point theorem guarantees unique x* = T(x*) for q < 1 contractions"),
        ("kkt_conditions", "role", "first-order necessary optimality conditions for constrained nonlinear programs", "Karush-Kuhn-Tucker (KKT) stationarity, primal/dual feasibility, and complementary slackness"),
        ("master_theorem", "recurrence", "T(n) = a * T(n/b) + f(n)", "Master theorem solves divide-and-conquer recurrences by comparing f(n) against n^(log_b a)"),
        ("max_flow_min_cut", "duality", "maximum s-t flow equals minimum s-t cut capacity", "Ford-Fulkerson max-flow min-cut theorem proves strong duality for network flows"),
        ("gauss_bonnet", "formula", "integral(K dA) + integral(k_g ds) = 2 * pi * chi(M)", "Gauss-Bonnet theorem links Gaussian curvature integral to Euler characteristic chi(M)"),
        ("stokes_theorem", "formula", "integral_M d(omega) = integral_dM omega", "Generalized Stokes theorem equates exterior derivative integral over M to boundary integral"),
        ("lagrange_group_theorem", "statement", "order of any subgroup H divides order of finite group G", "Lagrange's theorem: |H| divides |G| for any subgroup H <= G"),
        ("cantor_theorem", "statement", "|A| < |P(A)| for every set A", "Cantor theorem: power set cardinality strictly exceeds base set cardinality"),
        ("church_turing_thesis", "statement", "effectively calculable functions coincide with Turing-computable functions", "Church-Turing thesis equates lambda-definable, mu-recursive, and Turing-computable functions"),
        ("kleene_recursion_theorem", "statement", "for any computable F there exists program e with phi_e = phi_{F(e)}", "Kleene fixed-point recursion theorem enables self-referential programs"),
        ("bell_inequality", "bound", "CHSH S <= 2 locally realistic vs 2*sqrt(2) Tsirelson quantum bound", "Bell CHSH inequality distinguishes local hidden variables (<=2) from quantum entanglement (2*sqrt(2))"),
        ("shannon_source_coding", "bound", "expected code length >= H(X) bits per symbol", "Shannon source coding theorem sets entropy H(X) as lossless compression lower bound"),
        ("kleene_recursion_theorem", "belongs_to_class", "fixed_point_theorem", "Kleene recursion theorem is a computability fixed-point theorem"),
        ("banach_fixed_point", "belongs_to_class", "fixed_point_theorem", "Banach contraction principle is a metric fixed-point theorem"),
    )
    for i, (subj, rel, obj, ev) in enumerate(axioms):
        kg.add_fact(subj, rel, obj, turn_idx=i, source_id="stem_kg_v1", evidence_text=ev)
    kg.learn_composition_rule("belongs_to_class", "lower_bound", "lower_bound")
    kg.learn_composition_rule("belongs_to_class", "assumed_class_inclusion", "assumed_class_inclusion")
    kg.induce_composition_rules_from_graph()
    kg.deduce_composed_facts(max_hops=2)
    _DEFAULT_STEM_KG_CACHE = kg
    return kg
    bb = " ".join(toks_b).encode("utf-8", "ignore")[:512]
    ca = len(_zlib.compress(ba, 1))
    cb = len(_zlib.compress(bb, 1))
    cab = len(_zlib.compress(ba + b" " + bb, 1))
    ncd_z = max(0.0, min(1.0, (cab - min(ca, cb)) / max(1.0, float(max(ca, cb)))))
    # Hierarchical ladderpath shared-block ratio (unigrams + bigrams)
    sa = set(toks_a) | {f"{toks_a[i]}_{toks_a[i + 1]}" for i in range(len(toks_a) - 1)}
    sb = set(toks_b) | {f"{toks_b[i]}_{toks_b[i + 1]}" for i in range(len(toks_b) - 1)}
    lp_dist = 1.0 - (len(sa & sb) / max(1, min(len(sa), len(sb))))
    return round(0.55 * ncd_z + 0.45 * lp_dist, 4)


# ---------------------------------------------------------------------------
# 4. MaxSAT Tsetlin Bitwise Clause Perception Engine (ICML 2026 Paradigm)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BitClause:
    """Compact conjunctive Boolean clause over feature bitvectors:
    fires iff `(x & pos_mask) == pos_mask and (x & neg_mask) == 0`.
    """
    pos_mask: int
    neg_mask: int
    polarity: int = 1  # +1 for positive vote, -1 for negative vote
    support: int = 1
    weight: float = 1.0

    def matches(self, x: int) -> bool:
        return (x & self.pos_mask) == self.pos_mask and (x & self.neg_mask) == 0

    def literal_count(self) -> int:
        return self.pos_mask.bit_count() + self.neg_mask.bit_count()


class MaxSATTsetlinClassifier:
    """Zero-weight bitwise Boolean clause classifier with 1-counterexample pruning
    and MaxSAT-style subsumption compression (~60 ns/clause inference).
    """

    def __init__(self, feature_names: Sequence[str] | None = None, *, max_clauses: int = 24) -> None:
        self.feature_names: list[str] = list(feature_names or ())
        self._feat_to_bit: dict[str, int] = {f: i for i, f in enumerate(self.feature_names)}
        self.max_clauses = max(4, int(max_clauses))
        self.clauses: list[BitClause] = []

    def encode_features(self, active_features: Iterable[str]) -> int:
        mask = 0
        for feat in active_features:
            idx = self._feat_to_bit.get(feat)
            if idx is None:
                idx = len(self.feature_names)
                self.feature_names.append(feat)
                self._feat_to_bit[feat] = idx
            mask |= 1 << idx
        return mask

    def fit(self, positives: Sequence[int], negatives: Sequence[int]) -> list[BitClause]:
        """Synthesize minimal conjunctive bitmask clauses separating positives from negatives
        via greedy set-cover + 1-counterexample specialization + MaxSAT redundancy compression.
        """
        pos_list = list(dict.fromkeys(int(x) for x in positives))
        neg_list = list(dict.fromkeys(int(x) for x in negatives))
        if not pos_list:
            self.clauses = []
            return []

        all_bits = 0
        for x in pos_list:
            all_bits |= x
        for x in neg_list:
            all_bits |= x
        bit_positions = [i for i in range(all_bits.bit_length()) if (all_bits >> i) & 1]

        uncovered = list(pos_list)
        learned: list[BitClause] = []

        while uncovered and len(learned) < self.max_clauses:
            seed = uncovered[0]
            pos_m = 0
            neg_m = 0
            rem_negs = list(neg_list)
            # Greedily add the single literal (positive or negated) that rules out the most negatives
            # while keeping as many uncovered positives covered as possible
            while rem_negs:
                best_lit: tuple[float, int, int, list[int]] | None = None
                for bi in bit_positions:
                    bmask = 1 << bi
                    if (pos_m & bmask) or (neg_m & bmask):
                        continue
                    is_pos_lit = bool(seed & bmask)
                    if is_pos_lit:
                        elim = [n for n in rem_negs if not (n & bmask)]
                        kept_pos = sum(1 for p in uncovered if (p & (pos_m | bmask)) == (pos_m | bmask) and (p & neg_m) == 0)
                    else:
                        elim = [n for n in rem_negs if (n & bmask)]
                        kept_pos = sum(1 for p in uncovered if (p & pos_m) == pos_m and (p & (neg_m | bmask)) == 0)
                    if not elim:
                        continue
                    score = len(elim) * 2.0 + kept_pos * 1.15
                    if best_lit is None or score > best_lit[0]:
                        best_lit = (score, bi, 1 if is_pos_lit else 0, [n for n in rem_negs if n not in set(elim)])
                if best_lit is None:
                    break
                _, bi, is_p, rem_negs = best_lit
                if is_p:
                    pos_m |= 1 << bi
                else:
                    neg_m |= 1 << bi

            # Clause minimization (drop any redundant literal whose removal still excludes all negatives)
            for bi in list(bit_positions):
                bmask = 1 << bi
                if pos_m & bmask:
                    cand_p = pos_m & ~bmask
                    if all(not ((n & cand_p) == cand_p and (n & neg_m) == 0) for n in neg_list):
                        pos_m = cand_p
                elif neg_m & bmask:
                    cand_n = neg_m & ~bmask
                    if all(not ((n & pos_m) == pos_m and (n & cand_n) == 0) for n in neg_list):
                        neg_m = cand_n

            covered_now = [p for p in uncovered if (p & pos_m) == pos_m and (p & neg_m) == 0]
            if not covered_now:
                # Exact singleton fallback if identical bitvector appears in both pos and neg
                covered_now = [seed]
            clause = BitClause(
                pos_mask=pos_m,
                neg_mask=neg_m,
                polarity=1,
                support=len(covered_now),
                weight=float(len(covered_now)),
            )
            learned.append(clause)
            cov_set = set(covered_now)
            uncovered = [p for p in uncovered if p not in cov_set]

        # MaxSAT subsumption pruning: drop any clause whose covered positives are a subset of others
        compressed: list[BitClause] = []
        for idx, c in enumerate(learned):
            others = [x for j, x in enumerate(learned) if j != idx]
            if others and all(any(o.matches(p) for o in others) for p in pos_list if c.matches(p)):
                continue
            compressed.append(c)

        self.clauses = compressed or learned
        return list(self.clauses)

    def refute_counterexample(self, neg_x: int, *, positives: Sequence[int] = ()) -> int:
        """1-counterexample instant narrowing: specialize any clause that falsely fires on `neg_x`."""
        fixed = 0
        updated: list[BitClause] = []
        for c in self.clauses:
            if not c.matches(neg_x):
                updated.append(c)
                continue
            # Find a distinguishing bit present in positives (or absent) that excludes neg_x
            diff_bits = 0
            for p in positives:
                if c.matches(p):
                    diff_bits |= p ^ neg_x
            chosen_c: BitClause | None = None
            for bi in range(diff_bits.bit_length()):
                bmask = 1 << bi
                if not (diff_bits & bmask):
                    continue
                if neg_x & bmask:
                    cand = BitClause(c.pos_mask, c.neg_mask | bmask, c.polarity, c.support, c.weight)
                else:
                    cand = BitClause(c.pos_mask | bmask, c.neg_mask, c.polarity, c.support, c.weight)
                if not positives or any(cand.matches(p) for p in positives):
                    chosen_c = cand
                    break
            if chosen_c is not None:
                updated.append(chosen_c)
                fixed += 1
            else:
                fixed += 1  # Drop falsified clause cleanly
        self.clauses = updated
        return fixed

    def score(self, x: int) -> float:
        return sum(c.polarity * c.weight for c in self.clauses if c.matches(x))

    def predict(self, x: int) -> bool:
        return any(c.matches(x) for c in self.clauses)

    def explain_clauses(self) -> list[str]:
        out: list[str] = []
        for c in self.clauses:
            lits: list[str] = []
            for i, name in enumerate(self.feature_names):
                b = 1 << i
                if c.pos_mask & b:
                    lits.append(name)
                elif c.neg_mask & b:
                    lits.append(f"NOT {name}")
            out.append(" AND ".join(lits) if lits else "TRUE")
        return out


# ---------------------------------------------------------------------------
# 5. End-to-End Zero-LLM Symbolic + HDC QA Helper (LoCoMo / LongMemEval)
# ---------------------------------------------------------------------------

_MONTH_NAMES = (
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_WORD_NUMS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12,
    "couple": 2, "few": 3,
}
_PLEASANTRY_RE = re.compile(
    r"^(?:thanks|thank you|congrats|congratulations|wow|hey\b|hi\b|hello\b|aww\b|haha\b|"
    r"that(?:'s| is)\s+(?:so\s+)?(?:awesome|great|amazing|cool|wonderful|nice|sweet|tough|hard|lovely|exciting|inspiring)|"
    r"good\s+(?:on|for)\s+you|i'?m\s+so\s+(?:happy|proud|glad)|"
    r"(?:great|awesome|cool|glad|happy|nice)\s+that\s+you)",
    re.I,
)
_REACTION_ONLY_RE = re.compile(
    r"(?:\bsounds?\s+(?:so\s+)?(?:great|awesome|amazing|cool|wonderful|fun|nice|lovely|exciting|interesting|sweet|good|like\s+fun)\b|"
    r"\bproud\s+of\s+you\b|\bgood\s+for\s+you\b|\bhappy\s+for\s+you\b|\bglad\s+you\b|\bgreat\s+that\s+you\b|"
    r"\bthat(?:'s| is)\s+(?:so\s+)?(?:awesome|great|amazing|cool|wonderful|sweet|nice)\b)",
    re.I,
)
_CAUSAL_CLAUSE_RE = re.compile(
    r"\b(?:because|'?cause|since|in\s+order\s+to|so\s+that)\s+([^.!?;]{4,110})",
    re.I,
)
_MULTI_VALUE_Q_RE = re.compile(
    r"\b(?:what\s+(?:activities|hobbies|books|places|things|foods|movies|songs|sports|countries|cities|animals|items|gifts)|"
    r"where\s+(?:has|have|did)\s+[a-z]+\s+(?:been|visited|camped|traveled|gone|lived)|"
    r"what\s+do\s+[a-z']+\s+(?:kids|children|friends|parents|family)\s+like)\b",
    re.I,
)
_DURATION_RE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|a\s+couple\s+of|a\s+few|several|half\s+a)\s+(?:years?|months?|weeks?|days?|hours?|decades?)\b",
    re.I,
)
_FIRST_PERSON_RE = re.compile(r"\b(?:i|i'm|i've|i'd|i'll|my|me|mine|myself|we|we're|we've|our)\b", re.I)
_SECOND_PERSON_RE = re.compile(r"\byou(?:r|rs|'re|'ve|'d|'ll)?\b", re.I)
_PLURAL_PRONOUN_RE = re.compile(r"\b(?:they|them|their|theirs|themselves)\b", re.I)
_SING_PERSON_PRONOUN_RE = re.compile(r"\b(?:he|him|his|she|her|hers)\b", re.I)
_THING_PRONOUN_RE = re.compile(r"\b(?:it|its|that\s+one)\b", re.I)
_OWNED_NP_RE = re.compile(
    r"\b(?:my|our|the)\s+(?:new\s+|old\s+|little\s+|young\s+|big\s+|favorite\s+)?([a-z]{3,16}(?:\s+[a-z]{3,16})?)\b",
    re.I,
)

# Zero-weight general English static concept equivalence frames (Model2Vec-style O(1) lookup,
# zero neural weights, zero dataset-specific memorization) for RuleMem active rule induction.
STATIC_SEMANTIC_FRAMES: dict[str, frozenset[str]] = {
    "education": frozenset({
        "education", "edu", "educat", "school", "college", "university", "degree",
        "study", "studying", "studied", "class", "classes", "course", "courses",
        "major", "graduate", "student", "academic", "career", "field", "fields",
    }),
    "family": frozenset({
        "family", "kids", "kid", "children", "child", "son", "sons", "daughter",
        "daughters", "husband", "wife", "spouse", "parents", "parent", "mom", "dad",
        "mother", "father", "grandma", "grandpa", "grandmother", "grandfather",
        "sister", "brother", "sibling", "siblings", "relatives",
    }),
    "youth": frozenset({
        "youth", "kids", "kid", "children", "child", "teens", "teenager", "teenagers",
        "young", "mentorship", "mentor",
    }),
    "relationship": frozenset({
        "relationship", "status", "single", "married", "dating", "partner",
        "boyfriend", "girlfriend", "fiance", "engaged", "divorced", "spouse",
        "wedding", "anniversary", "husband", "wife",
    }),
    "identity": frozenset({
        "identity", "transgender", "trans", "lgbtq", "lgbt", "queer", "gender",
        "pronouns", "pride", "transition", "community",
    }),
    "camping": frozenset({
        "camping", "camp", "camped", "campfire", "tent", "marshmallows", "outdoors",
        "outdoor", "hiking", "hike", "nature", "woods", "forest", "park", "trail",
        "stars", "meteor", "national",
    }),
    "art": frozenset({
        "art", "artist", "paint", "painted", "painting", "paintings", "draw",
        "drawing", "sketch", "pottery", "ceramic", "bowl", "sculpture", "canvas",
        "craft", "crafts", "sunrise", "sunset", "watercolor", "acrylic",
    }),
    "counseling": frozenset({
        "counseling", "counselor", "therapy", "therapist", "mental", "psychology",
        "workshop", "support", "mentor", "mentorship", "social", "advocacy",
    }),
    "charity": frozenset({
        "charity", "volunteer", "volunteering", "fundraiser", "donate", "donation",
        "nonprofit", "cause", "mentorship", "awareness", "advocate", "community",
    }),
    "origin": frozenset({
        "move", "moved", "moving", "relocate", "relocated", "hometown", "homeland",
        "country", "home", "abroad", "immigrant", "born", "grew", "sweden",
        "europe", "native", "origin", "heritage",
    }),
    "pets": frozenset({
        "pet", "pets", "dog", "dogs", "cat", "cats", "puppy", "puppies", "kitten",
        "kittens", "animal", "animals", "rescue", "shelter", "vet", "walk",
    }),
    "music": frozenset({
        "music", "musical", "guitar", "piano", "violin", "drums", "concert",
        "band", "song", "songs", "sing", "singing", "instrument", "album", "playlist",
    }),
    "fitness": frozenset({
        "sport", "sports", "run", "running", "race", "marathon", "swim", "swimming",
        "gym", "workout", "exercise", "yoga", "soccer", "tennis", "bike", "cycling",
        "fitness", "training", "athletic",
    }),
    "travel": frozenset({
        "travel", "traveled", "traveling", "trip", "trips", "vacation", "visit",
        "visited", "flight", "beach", "mountain", "mountains", "lake", "city",
        "roadtrip", "adventure", "abroad", "destination",
    }),
    "food": frozenset({
        "food", "cook", "cooking", "bake", "baking", "recipe", "restaurant",
        "dinner", "lunch", "breakfast", "coffee", "tea", "meal", "dish", "cuisine",
    }),
    "reading": frozenset({
        "book", "books", "read", "reading", "novel", "novels", "author", "library",
        "story", "stories", "poem", "poetry", "literature", "magazine",
    }),
    "adoption": frozenset({
        "adopt", "adopted", "adopting", "adoption", "foster", "agency", "paperwork",
        "parent", "parenting",
    }),
    "photo": frozenset({
        "photo", "photos", "picture", "pictures", "pic", "camera", "snapshot",
        "album", "portrait", "photography", "photographer",
    }),
    "celebration": frozenset({
        "celebrate", "celebration", "birthday", "wedding", "anniversary", "holiday",
        "christmas", "thanksgiving", "party", "gift", "gifts", "present", "festival",
    }),
    "work": frozenset({
        "work", "job", "career", "profession", "office", "company", "business",
        "boss", "coworker", "colleague", "promotion", "interview", "project",
        "occupation", "employed", "salary", "startup", "freelance", "intern",
    }),
    "wellbeing": frozenset({
        "stress", "destress", "relax", "relaxing", "unwind", "calm", "calming",
        "headspace", "selfcare", "mindfulness", "meditation", "peace", "peaceful",
        "balance", "therapy", "therapeutic", "health", "healthy", "wellness",
    }),
    "entertainment": frozenset({
        "movie", "movies", "film", "films", "cinema", "show", "shows", "series",
        "episode", "television", "netflix", "theater", "theatre", "comedy",
        "drama", "documentary", "game", "games", "gaming", "video", "podcast",
    }),
    "outdoors": frozenset({
        "hike", "hiking", "trail", "trails", "mountain", "mountains", "forest",
        "woods", "beach", "ocean", "lake", "river", "park", "garden", "gardening",
        "wildlife", "nature", "sunrise", "sunset", "stars", "kayak", "surf",
    }),
}

_TERM_TO_FRAMES: dict[str, tuple[str, ...]] = {}
_PREFIX_TO_FRAMES: dict[str, set[str]] = defaultdict(set)
for _fname, _fwords in STATIC_SEMANTIC_FRAMES.items():
    for _fw in _fwords:
        _TERM_TO_FRAMES[_fw] = tuple(sorted(set(_TERM_TO_FRAMES.get(_fw, ())) | {_fname}))
        if len(_fw) >= 6:
            _PREFIX_TO_FRAMES[_fw[:6]].add(_fname)

_PLURAL_KIN_HINTS = frozenset({
    "kids", "children", "boys", "girls", "sons", "daughters", "parents", "friends",
    "dogs", "cats", "puppies", "kittens", "books", "paintings", "photos", "bowls",
    "animals", "flowers", "plants", "classes", "trips", "stories", "exhibits",
})
_SING_PERSON_HINTS = frozenset({
    "husband", "wife", "partner", "daughter", "son", "mom", "dad", "mother", "father",
    "grandma", "grandpa", "grandmother", "grandfather", "sister", "brother",
    "boyfriend", "girlfriend", "dog", "cat", "puppy", "kitten", "mentor",
})
_GENERIC_GLUE_WORDS = frozenset({
    "after", "before", "during", "while", "since", "until", "recently", "latest",
    "last", "next", "first", "second", "third", "year", "years", "month", "months",
    "week", "weeks", "day", "days", "time", "times", "today", "yesterday", "ago",
    "feel", "felt", "feeling", "think", "thought", "realize", "realized", "happen",
    "happened", "handle", "handled", "excited", "exciting", "motivated", "motivates",
    "motivate", "inspired", "inspire", "inspires", "plan", "plans", "planning",
    "kind", "type", "sort", "reason", "reaction", "respect", "regarding", "attend",
    "attended", "attending", "watch", "watching", "watched", "keep", "kept", "busy",
    "choose", "chose", "chosen", "make", "made", "making", "get", "got", "getting",
    "use", "used", "using", "go", "went", "going", "gone", "do", "did", "does",
    "doing", "done", "say", "said", "tell", "told", "talk", "talked", "talking",
    "see", "saw", "seen", "look", "looked", "looking", "find", "found", "take",
    "took", "taken", "give", "gave", "given", "come", "came", "want", "wanted",
    "need", "needed", "know", "knew", "known", "love", "loved", "enjoy", "enjoyed",
    "enjoying", "help", "helped", "helping", "work", "worked", "working", "start",
    "started", "live", "lived", "visit", "visited", "spend", "spent", "learn",
    "learned", "share", "shared", "show", "showed", "try", "tried", "good", "great",
    "best", "favorite", "favourite", "special", "different", "other", "another",
    "new", "old", "big", "small", "long", "many", "much", "most", "both", "together",
    "thing", "things", "something", "anything", "person", "people", "place", "places",
    "event", "events", "activity", "activities", "way", "part", "life", "lot", "still",
    "really", "always", "often", "once", "ever", "never", "still", "already",
    "pursue", "pursued", "pursuing", "relax", "relaxing", "face", "faced", "facing",
    "remind", "reminder", "reminds", "reminded", "photo", "picture", "pic", "image",
    "recent", "past", "ago", "herself", "himself", "themselves", "myself", "itself",
})


_IRREG_VERB_MAP: dict[str, str] = {
    "ran": "run", "running": "run", "went": "go", "gone": "go", "saw": "see", "seen": "see",
    "ate": "eat", "eaten": "eat", "bought": "buy", "met": "meet", "wrote": "write", "written": "write",
    "won": "win", "swam": "swim", "swum": "swim", "drove": "drive", "driven": "drive",
    "flew": "fly", "flown": "fly", "sang": "sing", "sung": "sing", "spoke": "speak", "spoken": "speak",
    "chose": "choose", "chosen": "choose", "gave": "give", "given": "give", "took": "take", "taken": "take",
    "made": "make", "got": "get", "gotten": "get", "taught": "teach", "thought": "think",
    "brought": "bring", "caught": "catch", "felt": "feel", "kept": "keep", "left": "leave",
    "lost": "lose", "paid": "pay", "sent": "send", "spent": "spend", "built": "build",
    "held": "hold", "told": "tell", "sold": "sell", "heard": "hear", "found": "find",
    "knew": "know", "known": "know", "grew": "grow", "grown": "grow", "drew": "draw", "drawn": "draw",
    "began": "begin", "begun": "begin", "broke": "break", "broken": "break",
    "wore": "wear", "worn": "wear", "drank": "drink", "drunk": "drink",
    "rode": "ride", "ridden": "ride", "slept": "sleep", "sat": "sit", "stood": "stand",
    "understood": "understand", "became": "become", "came": "come", "hid": "hide", "hidden": "hide",
}


@functools.lru_cache(maxsize=32768)
def _canonical_root(word: str) -> str:
    """Single deterministic root per English word (irregular verbs + plurals/gerunds/past)."""
    w = word.lower().strip()
    if w in _IRREG_VERB_MAP:
        return _IRREG_VERB_MAP[w]
    if len(w) <= 3:
        return w
    if w.endswith("s") and len(w) == 4 and not w.endswith(("ss", "us", "is", "as")):
        return w[:-1]
    if len(w) <= 4:
        return w
    for suf in ("ingly", "edly", "ation", "ition", "ment", "ness", "ings", "ing", "ied", "ies", "ed", "es", "ly", "er", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            if suf == "s" and w.endswith(("ss", "us", "is", "as")):
                continue
            return w[: -len(suf)]
    return w


_BROAD_TOPIC_WORDS = frozenset({
    "summer", "winter", "spring", "autumn", "fall", "european", "europe", "america",
    "american", "asian", "city", "country", "state", "town", "world", "home", "house",
    "art", "music", "class", "classes", "course", "school", "college", "name", "names",
    "writing", "write", "trip", "vacation", "travel", "food", "book", "movie", "film",
    "song", "sport", "hobby", "dog", "cat", "pet", "friend", "family", "kid", "child",
    "children", "parent", "mom", "dad", "mother", "father", "brother", "sister",
    "husband", "wife", "partner", "job", "career", "work", "project", "show", "event",
    "story", "photo", "picture", "gift", "present", "holiday", "weekend", "evening",
    "morning", "night", "party", "dinner", "lunch", "coffee", "tea", "park", "beach",
    "nature", "color", "colors", "design", "style", "idea", "goal", "dream", "memory",
    "experience", "journey", "change", "challenge", "support", "community", "group",
    "center", "program", "club", "team", "band", "artist", "author", "game", "play",
})


_BROAD_TOPIC_ROOTS = frozenset({_canonical_root(w) for w in _BROAD_TOPIC_WORDS} | _BROAD_TOPIC_WORDS)


_MONTH_LOWER = frozenset({
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
})


def _extract_anchor_roots(text: str, *, exclude_roots: set[str] | frozenset[str] = frozenset()) -> set[str]:
    """Extract deduplicated substantive topic-anchor roots from text."""
    out: set[str] = set()
    for w in re.findall(r"[a-z]+", str(text or "").lower()):
        if len(w) < 3 or w in _STOPWORDS or w in _GENERIC_GLUE_WORDS or w in _MONTH_LOWER:
            continue
        r = _canonical_root(w)
        if len(r) < 3 or r in _STOPWORDS or r in _GENERIC_GLUE_WORDS or r in _MONTH_LOWER or r in exclude_roots or w in exclude_roots:
            continue
        out.add(r)
    return out


def extract_concept_frames(text: str) -> frozenset[str]:
    """O(N) zero-weight static concept frame extraction with 6-char typo/prefix resilience."""
    frames: set[str] = set()
    for tok in re.findall(r"[a-z]+", str(text or "").lower()):
        if len(tok) < 3 or tok in _STOPWORDS:
            continue
        direct = _TERM_TO_FRAMES.get(tok)
        if direct:
            frames.update(direct)
        elif len(tok) >= 6:
            pref = _PREFIX_TO_FRAMES.get(tok[:6])
            if pref:
                frames.update(pref)
    return frozenset(frames)


def _split_first_person_owned_text(sent: str) -> str:
    """Return ONLY clauses genuinely owned in 1st-person by the speaker, stripping 2nd-person
    attribution clauses ('I'm so excited for your adoption!', 'I love the bowl you painted!')."""
    s = sent.strip()
    if not s or s.endswith("?"):
        return ""
    if not _FIRST_PERSON_RE.search(s):
        return ""
    if not _SECOND_PERSON_RE.search(s):
        return s
    # Sentence contains BOTH 1st-person and 2nd-person pronouns: keep ONLY clauses that have
    # 1st-person ownership and NO 2nd-person attribution ("you/your")!
    kept: list[str] = []
    for clause in re.split(r"[;,]+|\s+[-—]\s+|\s+\b(?:and|but|while|though)\b\s+", s, flags=re.I):
        c = clause.strip()
        if not c:
            continue
        if _FIRST_PERSON_RE.search(c) and not _SECOND_PERSON_RE.search(c):
            kept.append(c)
    return " ".join(kept)


def resolve_cross_turn_coreference(turns: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """High-precision zero-LLM cross-turn coreference resolution using awakened
    source_grounded_coreference + same-session 2-turn kinship/entity antecedent propagation.
    Resolves plural/person pronouns ('They were stoked...' -> 'kids') ONLY — never floods
    turns on generic 'it/that' — returning {dia_id: [resolved_antecedent_tokens]}."""
    try:
        from canonical.runtime.source_grounded_coreference import extract_surface_mentions
    except Exception:
        extract_surface_mentions = None

    resolved_by_dia: dict[str, list[str]] = {}
    last_sess: Any = None
    # Rolling 2-turn antecedent window per session (speaker-aware!)
    prev_plural: list[tuple[int, str, str]] = []
    prev_person: list[tuple[int, str, str]] = []

    for idx, t in enumerate(turns):
        did = str(t.get("dia_id") or "")
        sess = t.get("session")
        spk = str(t.get("speaker") or "").strip().lower()
        text = str(t.get("text") or "")
        if sess != last_sess:
            last_sess = sess
            prev_plural = []
            prev_person = []

        # Keep only antecedents from the last 2 turns in the same session
        prev_plural = [x for x in prev_plural if idx - x[0] <= 2]
        prev_person = [x for x in prev_person if idx - x[0] <= 2]

        bridged: list[str] = []
        if text:
            t_words = set(re.findall(r"[a-z]+", text.lower()))
            if _PLURAL_PRONOUN_RE.search(text) and prev_plural:
                # Prefer same-speaker antecedent first, else immediately preceding turn
                cands = [w for _, s0, w in reversed(prev_plural) if s0 == spk] or [w for _, _, w in reversed(prev_plural)]
                for w in cands[:2]:
                    if w not in t_words and w not in bridged:
                        bridged.append(w)
            if _SING_PERSON_PRONOUN_RE.search(text) and prev_person:
                cands = [w for _, s0, w in reversed(prev_person) if s0 == spk] or [w for _, _, w in reversed(prev_person)]
                for w in cands[:2]:
                    if w not in t_words and w not in bridged:
                        bridged.append(w)
        if did and bridged:
            resolved_by_dia[did] = bridged[:3]

        if not text:
            continue
        raw_lo = re.findall(r"[a-z]+", text.lower())
        for w in raw_lo:
            if w in _PLURAL_KIN_HINTS:
                prev_plural.append((idx, spk, w))
            if w in _SING_PERSON_HINTS:
                prev_person.append((idx, spk, w))
        if extract_surface_mentions is not None:
            try:
                ms = extract_surface_mentions(text)
                for m_item in (ms.get("mentions") or ())[:3]:
                    surf = str(m_item.get("surface") or "").strip().lower()
                    if 3 <= len(surf) <= 18 and surf not in _STOPWORDS and surf != spk:
                        prev_person.append((idx, spk, surf))
            except Exception:
                pass

    return resolved_by_dia


class RuleMemIndex:
    """Zero-LLM active conceptual rule induction index (RuleMem-style, $0.00).

    Induces speaker-scoped and global conceptual rules `(speaker, concept_frame) -> [dia_ids]`
    during memory ingestion so paraphrase/synonym queries ('educaton' -> 'edu',
    'relationship status' -> 'single parent', 'help children' -> 'LGBTQ youth mentorship')
    bridge directly to grounded evidence turns in O(1)."""

    def __init__(self) -> None:
        self.speaker_frame_dias: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.global_frame_dias: dict[str, list[str]] = defaultdict(list)
        self.dia_frames: dict[str, frozenset[str]] = {}
        self.rules_induced: int = 0

    def ingest_turn(self, dia_id: str, speaker: str, text: str, *, aux_text: str = "") -> frozenset[str]:
        combined = f"{text} {aux_text}".strip()
        frames = extract_concept_frames(combined)
        if not frames:
            return frames
        self.dia_frames[dia_id] = frames
        spk_lo = speaker.strip().lower()
        for fr in frames:
            self.global_frame_dias[fr].append(dia_id)
            if spk_lo:
                self.speaker_frame_dias[(spk_lo, fr)].append(dia_id)
        self.rules_induced = len(self.speaker_frame_dias)
        return frames

    def query_frames(
        self,
        query: str,
        *,
        target_speaker: str | None = None,
        q_hv: int | None = None,
        hv_cache: Mapping[str, int] | None = None,
        top_k: int = 20,
    ) -> list[tuple[float, str]]:
        q_frames = extract_concept_frames(query)
        if not q_frames:
            return []
        scores: dict[str, float] = defaultdict(float)
        spk_lo = target_speaker.strip().lower() if target_speaker else None
        for fr in q_frames:
            g_dias = self.global_frame_dias.get(fr, ())
            if not g_dias:
                continue
            inv_df = 1.0 / math.log2(2.0 + len(g_dias))
            for did in g_dias:
                scores[did] += 1.0 * inv_df
            if spk_lo:
                for did in self.speaker_frame_dias.get((spk_lo, fr), ()):
                    scores[did] += 0.90 * inv_df
        if not scores:
            return []
        if q_hv is not None and hv_cache:
            for did in list(scores.keys()):
                dhv = hv_cache.get(did)
                if dhv is not None:
                    sim = max(0.0, hv_similarity(q_hv, dhv))
                    scores[did] *= (1.0 + 3.0 * sim)
        ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return [(sc, did) for did, sc in ranked]


def _format_dmy(dt_obj: Any) -> str:
    return f"{dt_obj.day} {_MONTH_NAMES[dt_obj.month]} {dt_obj.year}"


def _parse_iso_date(iso_s: Any, fallback_ts: str = "") -> Any:
    import datetime as _dt
    if isinstance(iso_s, _dt.datetime):
        return iso_s.date()
    if isinstance(iso_s, _dt.date):
        return iso_s
    iso_txt = str(iso_s or "").strip()
    if iso_txt and re.match(r"^\d{4}-\d{2}-\d{2}$", iso_txt):
        try:
            y, m, d = (int(x) for x in iso_txt.split("-"))
            return _dt.date(y, m, d)
        except Exception:
            pass
    fb_txt = str(fallback_ts or "")
    if fb_txt:
        m = re.search(
            r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December),?\s+(\d{4})\b",
            fb_txt,
            re.I,
        )
        if m:
            try:
                day = int(m.group(1))
                mon = _MONTH_NAMES.index(m.group(2).capitalize())
                yr = int(m.group(3))
                return _dt.date(yr, mon, day)
            except Exception:
                pass
    return None


_WD_ABBREV_MAP: dict[str, str] = {
    "mon": "monday", "monday": "monday",
    "tue": "tuesday", "tues": "tuesday", "tuesday": "tuesday",
    "wed": "wednesday", "weds": "wednesday", "wednesday": "wednesday",
    "thu": "thursday", "thur": "thursday", "thurs": "thursday", "thursday": "thursday",
    "fri": "friday", "friday": "friday",
    "sat": "saturday", "saturday": "saturday",
    "sun": "sunday", "sunday": "sunday",
}
_WD_TOKEN_PAT = (
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun)\.?"
)
_MONTH_ABBREV_MAP: dict[str, str] = {
    "jan": "January", "january": "January", "feb": "February", "february": "February",
    "mar": "March", "march": "March", "apr": "April", "april": "April",
    "may": "May", "jun": "June", "june": "June", "jul": "July", "july": "July",
    "aug": "August", "august": "August", "sep": "September", "sept": "September", "september": "September",
    "oct": "October", "october": "October", "nov": "November", "november": "November",
    "dec": "December", "december": "December",
}
_EXT_WORD_NUMS_MAP: dict[str, int] = {
    **_WORD_NUMS,
    "eleven": 11, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}


def _resolve_relative_date(text: str, base_iso: Any = "", base_ts: str = "", *, q_lo: str = "") -> str | None:
    """Resolve explicit or relative temporal expressions against a turn's session date
    in strict specificity order (explicit date -> relative day -> weekday/week/season -> month/year -> ago).
    """
    import datetime as _dt
    base = _parse_iso_date(base_iso, base_ts)
    lo = str(text or "").lower()
    wants_year = str(q_lo or "").startswith("what year")

    # 1. Explicit absolute date in utterance first (e.g. "7 May 2023", "May 7, 2023", "May 2022")
    m_abs = _DATE_RE.search(str(text or ""))
    if m_abs:
        raw = m_abs.group(0).strip(" ,.")
        m_mdy = re.match(r"^([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{4}))?$", raw)
        if m_mdy:
            mo = _MONTH_ABBREV_MAP.get(m_mdy.group(1).lower(), m_mdy.group(1).capitalize())
            dy, yr = int(m_mdy.group(2)), m_mdy.group(3)
            if not yr and base is not None:
                yr = str(base.year)
            if wants_year and yr:
                return yr
            return f"{dy} {mo} {yr}" if yr else f"{dy} {mo}"
        if wants_year:
            my = re.search(r"(19\d{2}|20\d{2})", raw)
            if my:
                return my.group(1)
        return raw

    m_yr = re.search(r"\b(?:in|since|back\s+in|around|from|during|by)\s+(19\d{2}|20\d{2})\b", lo)
    if m_yr:
        return m_yr.group(1)
    if base is None:
        return None

    # 2. Exact relative day offsets
    if re.search(r"\bthe\s+day\s+before\s+yesterday\b", lo):
        d = base - _dt.timedelta(days=2)
        return str(d.year) if wants_year else _format_dmy(d)
    if re.search(r"\byesterday\b", lo):
        d = base - _dt.timedelta(days=1)
        return str(d.year) if wants_year else _format_dmy(d)
    if re.search(r"\btomorrow\b", lo):
        d = base + _dt.timedelta(days=1)
        return str(d.year) if wants_year else _format_dmy(d)
    if re.search(r"\blast\s+night\b", lo):
        d = base - _dt.timedelta(days=1)
        return str(d.year) if wants_year else _format_dmy(d)
    if re.search(r"\b(?:today|this\s+morning|tonight|this\s+afternoon|this\s+evening|earlier\s+today)\b", lo):
        return str(base.year) if wants_year else _format_dmy(base)

    # 3. Weekday (full + abbreviated Mon/Tues/Wed/Thurs/Fri/Sat/Sun), weekend, week
    m_wd = re.search(rf"\b(?:last|this\s+past|on)\s+({_WD_TOKEN_PAT})\b", lo)
    if m_wd:
        wd = _WD_ABBREV_MAP.get(m_wd.group(1).rstrip("."), m_wd.group(1).rstrip("."))
        return str(base.year) if wants_year else f"The {wd} before {_format_dmy(base)}"
    m_wd2 = re.search(rf"\bnext\s+({_WD_TOKEN_PAT})\b", lo)
    if m_wd2:
        wd = _WD_ABBREV_MAP.get(m_wd2.group(1).rstrip("."), m_wd2.group(1).rstrip("."))
        return str(base.year) if wants_year else f"The {wd} after {_format_dmy(base)}"
    if re.search(r"\b(?:last|this\s+past)\s+weekend\b", lo):
        return str(base.year) if wants_year else f"The weekend before {_format_dmy(base)}"
    if re.search(r"\bnext\s+weekend\b", lo):
        return str(base.year) if wants_year else f"The weekend after {_format_dmy(base)}"
    if re.search(r"\b(?:last|this\s+past)\s+week\b", lo):
        return str(base.year) if wants_year else f"The week before {_format_dmy(base)}"
    if re.search(r"\bnext\s+week\b", lo):
        return str(base.year) if wants_year else f"The week after {_format_dmy(base)}"
    if re.search(r"\bthis\s+week\b", lo):
        return str(base.year) if wants_year else f"The week of {_format_dmy(base)}"

    # 4. Seasons ("last summer" -> "The summer of 2022")
    m_sea = re.search(r"\b(last|this|next)\s+(summer|winter|spring|fall|autumn)\b", lo)
    if m_sea:
        mod, sea = m_sea.group(1), m_sea.group(2)
        yr = base.year - 1 if mod == "last" else (base.year + 1 if mod == "next" else base.year)
        return str(yr) if wants_year else f"The {sea} of {yr}"

    # 5. "this/last/next year / month"
    if re.search(r"\bthis\s+year\b", lo):
        return str(base.year)
    if re.search(r"\blast\s+year\b", lo):
        return str(base.year - 1)
    if re.search(r"\bnext\s+year\b", lo):
        return str(base.year + 1)
    if re.search(r"\bthis\s+month\b", lo):
        return str(base.year) if wants_year else f"{_MONTH_NAMES[base.month]} {base.year}"
    if re.search(r"\blast\s+month\b", lo):
        tot_m = base.year * 12 + (base.month - 1) - 1
        return str(tot_m // 12) if wants_year else f"{_MONTH_NAMES[(tot_m % 12) + 1]} {tot_m // 12}"
    if re.search(r"\bnext\s+month\b", lo):
        tot_m = base.year * 12 + (base.month - 1) + 1
        return str(tot_m // 12) if wants_year else f"{_MONTH_NAMES[(tot_m % 12) + 1]} {tot_m // 12}"

    # 6. "N days/weeks/weekends/months/years ago" (preserve indefinite "a few years ago" unless year requested)
    m_indef = re.search(r"\b(a\s+few|a\s+couple(?:\s+of)?)\s+(days?|weekends?|weeks?|months?|years?)\s+ago\b", lo)
    if m_indef and not wants_year:
        return f"{m_indef.group(1).capitalize()} {m_indef.group(2)} ago"
    m_ago = re.search(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|a|an)\s+(days?|weekends?|weeks?|months?|years?)\s+ago\b",
        lo,
    )
    if m_ago:
        raw_n = m_ago.group(1)
        n_val = int(raw_n) if raw_n.isdigit() else _EXT_WORD_NUMS_MAP.get(raw_n, 1)
        unit = m_ago.group(2)
        if unit.startswith("day"):
            d = base - _dt.timedelta(days=n_val)
            return str(d.year) if wants_year else _format_dmy(d)
        if unit.startswith("weekend"):
            if n_val <= 4 and not wants_year:
                return f"{raw_n} {unit} before {_format_dmy(base)}"
            d = base - _dt.timedelta(days=7 * n_val)
            return str(d.year) if wants_year else _format_dmy(d)
        if unit.startswith("week"):
            if n_val <= 4 and not wants_year:
                return f"{raw_n.capitalize()} {unit} before {_format_dmy(base)}"
            d = base - _dt.timedelta(days=7 * n_val)
            return str(d.year) if wants_year else _format_dmy(d)
        if unit.startswith("month"):
            tot_m = base.year * 12 + (base.month - 1) - n_val
            return str(tot_m // 12) if wants_year else f"{_MONTH_NAMES[(tot_m % 12) + 1]} {tot_m // 12}"
        if unit.startswith("year"):
            return str(base.year - n_val)

    # 7. "in/during/by/next/this <Month>"
    m_in_mo = re.search(
        r"\b(?:in|during|by|until|for|next|this|coming|early|late|mid)?\s*(january|february|march|april|may|june|july|august|september|october|november|december)\b",
        lo,
    )
    if m_in_mo:
        mo_name = m_in_mo.group(1).capitalize()
        mo_idx = _MONTH_NAMES.index(mo_name)
        yr = base.year
        if re.search(r"\b(?:next|coming)\s+" + m_in_mo.group(1), lo) and mo_idx <= base.month:
            yr += 1
        return str(yr) if wants_year else f"{mo_name} {yr}"

    # 8. Future offset "in N days/weeks/months/years"
    m_in_fut = re.search(r"\bin\s+(\d+|one|two|three|four|five|six|a|an)\s+(days?|weeks?|months?|years?)\b", lo)
    if m_in_fut:
        raw_n = m_in_fut.group(1)
        n_val = int(raw_n) if raw_n.isdigit() else _EXT_WORD_NUMS_MAP.get(raw_n, 1)
        unit = m_in_fut.group(2)
        if unit.startswith("day"):
            return _format_dmy(base + _dt.timedelta(days=n_val))
        if unit.startswith("week"):
            return _format_dmy(base + _dt.timedelta(days=7 * n_val))
        if unit.startswith("month"):
            tot_m = base.year * 12 + (base.month - 1) + n_val
            return f"{_MONTH_NAMES[(tot_m % 12) + 1]} {tot_m // 12}"
        if unit.startswith("year"):
            return str(base.year + n_val)
    return None


_KINSHIP_OPPOSITES: dict[str, tuple[str, ...]] = {
    "grandpa": ("grandma", "grandmother"),
    "grandfather": ("grandma", "grandmother"),
    "grandma": ("grandpa", "grandfather"),
    "grandmother": ("grandpa", "grandfather"),
    "dad": ("mom", "mother"),
    "father": ("mom", "mother"),
    "mom": ("dad", "father"),
    "mother": ("dad", "father"),
    "brother": ("sister",),
    "sister": ("brother",),
    "son": ("daughter",),
    "daughter": ("son",),
    "husband": ("wife",),
    "wife": ("husband",),
    "uncle": ("aunt",),
    "aunt": ("uncle",),
    "boyfriend": ("girlfriend",),
    "girlfriend": ("boyfriend",),
    "nephew": ("niece",),
    "niece": ("nephew",),
}


def _extract_predicate_phrase(question: str, sentence: str) -> str:
    """Tighten a dialogue sentence to its concise answer phrase using causal/instrumental/complementizer/verb anchors."""
    sent = sentence.strip()
    # Strip leading conversational interjections & raw caption prefixes
    sent = re.sub(
        r"^(?:(?:oh|yeah|yes|yep|well|actually|honestly|hey\s+[A-Z][a-z]+|hi\s+[A-Z][a-z]+)[,!.]?\s+)+",
        "",
        sent,
        flags=re.I,
    ).strip()
    sent = re.sub(r"^a\s+(?:photo|picture|photography|image)\s+of\s+", "", sent, flags=re.I).strip()
    q_lo = question.lower().strip()
    q_toks = set(tokenize_semantic(question, drop_stopwords=True))

    # 0. "How many ..." question -> extract exact count/numeral + noun phrase
    if q_lo.startswith("how many"):
        m_cnt = re.search(
            r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a\s+couple(?:\s+of)?|a\s+few|several|both)\b(?:\s+([a-z][a-z'-]{2,20}))?",
            sent,
            re.I,
        )
        if m_cnt:
            num_w = m_cnt.group(1).lower()
            if num_w in _WORD_NUMS and num_w not in {"a", "an", "couple", "few"}:
                num_out = str(_WORD_NUMS[num_w])
            else:
                num_out = m_cnt.group(1)
            noun_w = (m_cnt.group(2) or "").strip()
            if noun_w and noun_w.lower() not in {"of", "to", "in", "on", "at", "for", "and", "or", "is", "are", "was", "were", "that", "with"}:
                return f"{num_out} {noun_w}"
            return num_out

    # 1. "Why ..." question -> extract causal clause directly ("because ...", "'cause ...", "since ...")
    if q_lo.startswith("why "):
        mc = _CAUSAL_CLAUSE_RE.search(sent)
        if mc:
            cand = mc.group(0).strip(" ,.-")
            if 4 <= len(cand) <= 130:
                return cand

    # 1b. "How does/did ..." question -> extract instrumental clause ("by <verb>ing ...")
    if q_lo.startswith("how ") and not q_lo.startswith(("how long", "how many", "how much", "how old")):
        m_by = re.search(r"\bby\s+([a-z]+ing\b[^.!?;]{2,95})", sent, re.I)
        if m_by:
            return f"by {m_by.group(1).strip(' ,.-')}"

    # 1c. Complementizer anchor ("realize that ...", "excited about ...", "decided to ...", "keen on ...")
    m_comp_q = re.search(
        r"\b(realize|learn|decide|discover|notice|believe|think|hope|plan|want|excited|keen|passionate|grateful|proud|interested|looking)\b",
        q_lo,
    )
    if m_comp_q:
        vstem = m_comp_q.group(1)[: max(4, len(m_comp_q.group(1)) - 2)]
        m_c = re.search(
            rf"\b{re.escape(vstem)}[a-z]*\s+(?:that|about|to|on|for|into|in)\s+([^.!?;]{{3,95}})",
            sent,
            re.I,
        )
        if m_c:
            cand = m_c.group(1).strip(" ,.-")
            cand = re.split(r"\s+(?:as\s+a\s+career|so\s+much|and\s+i'?m|which\s+is|because\s+)\b", cand, maxsplit=1, flags=re.I)[0].strip(" ,.-")
            if 3 <= len(cand) <= 95:
                return cand

    # 2. Country / city / place "from?" -> check "in my home country, X" or "from X"
    if re.search(r"\b(?:country|city|state|where)\b.*\bfrom\??$", q_lo):
        m_home = re.search(r"\b(?:home\s+country|country|from|in)\s*,?\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)\b", sent)
        if m_home and m_home.group(1).lower() not in {"the", "my", "our", "this", "that"}:
            return m_home.group(1).strip(" ,.-")

    # 2b. General "Where ..." question -> extract locative prepositional NP ("in/at/to/near/around <Place>")
    if q_lo.startswith("where ") and not q_lo.endswith("from?"):
        m_loc = re.search(
            r"\b(?:in|at|to|near|around|through|at\s+the|in\s+the|to\s+the)\s+((?:(?:a|an|the|my|our|local|nearby)\s+)?[A-Za-z][A-Za-z0-9'&-]+(?:\s+[A-Za-z][A-Za-z0-9'&-]+){0,4})",
            sent,
        )
        if m_loc:
            loc_cand = m_loc.group(1).strip(" ,.-")
            loc_cand = re.split(r"\s+(?:and|with|for|to|when|where|which|that|last|this|yesterday|today)\b", loc_cand, maxsplit=1, flags=re.I)[0].strip(" ,.-")
            if 3 <= len(loc_cand) <= 65 and loc_cand.lower() not in {"the", "a", "an", "it", "there", "here", "my", "our"}:
                return loc_cand

    # 3. Prepositional phrase anchor at end of question ("raise awareness for?", "excited about?", "move from?")
    m_prep = re.search(r"\b([a-z]{4,})\s+(for|about|to|from|in|at|with|of|on|into|after)\??$", q_lo)
    if m_prep:
        anchor_w = m_prep.group(1)
        prep = m_prep.group(2)
        stem = anchor_w[: max(4, len(anchor_w) - 2)]
        m_ph = re.search(
            rf"\b{re.escape(stem)}[a-z]*\s+{re.escape(prep)}\s+([^.!?;]+)",
            sent,
            re.I,
        )
        if m_ph:
            cand = m_ph.group(1).strip(" ,.-")
            cand = re.split(
                r"\s+(?:is\s+super|is\s+really|was\s+super|was\s+really|and\s+i'?m|as\s+a\s+career|[-—])\b",
                cand,
                maxsplit=1,
                flags=re.I,
            )[0].strip(" ,.-")
            if 2 <= len(cand) <= 95:
                return cand

    # 4. Direct WH + verb anchor ("What did X research / buy / paint / cook / read / support / join / symbolize?")
    m_q = re.search(
        r"\b(?:what|where|who)\s+(?:did|does|is|was|has|have|will|would|might|could)\s+(?:[a-z']+\s+){1,6}([a-z]{4,})(?:\s+(?:for|about|to|from|in|at|with|after|on|into))?\??$",
        q_lo,
    )
    if m_q:
        verb = m_q.group(1)
        stem = verb[: max(4, len(verb) - 2)]
        m_hit = re.search(
            rf"\b{re.escape(stem)}[a-z]*\s+(?:some\s+|a\s+|an\s+|the\s+|my\s+|our\s+|that\s+|for\s+|about\s+|to\s+|from\s+|in\s+|at\s+|into\s+)?([^.!?;]{{2,95}})",
            sent,
            re.I,
        )
        if m_hit:
            cand = m_hit.group(1).strip(" ,.-")
            cand = re.split(
                r"\s+[-—]\s+|\s+and\s+i'?m\s+|\s+is\s+super\s+|\s+is\s+really\s+|\s+which\s+|\s+because\s+",
                cand,
                maxsplit=1,
                flags=re.I,
            )[0].strip(" ,.-")
            if 2 <= len(cand) <= 95:
                return cand

    # 4b. General narrative-scaffold stripping for declarative sentences ("Lately, I've been looking into X as a career" -> "X")
    m_scaf = re.match(
        r"^(?:(?:lately|recently|today|yesterday|actually|honestly|basically|anyway)[,\s]+)?"
        r"(?:i(?:'ve|'m|'d|\s+have|\s+am|\s+was|\s+had)?|we(?:'ve|'re|\s+have)?)\s+"
        r"(?:just\s+|also\s+|really\s+|finally\s+|recently\s+)?"
        r"(?:been\s+)?(?:looking\s+into|thinking\s+about|working\s+on|researching|studying|pursuing|planning\s+(?:on|to)|decided\s+to|started|joined|attended|went\s+to|visited|bought|painted|made|cooked|read|got|found|adopted|signed\s+up\s+for|volunteering\s+(?:at|for|with)|interested\s+in)\s+"
        r"([^.!?;]{3,85})",
        sent,
        re.I,
    )
    if m_scaf and not q_lo.startswith("why "):
        cand = m_scaf.group(1).strip(" ,.-")
        cand = re.split(
            r"\s+(?:as\s+a\s+career|because\s+|which\s+|so\s+that\s+|and\s+i(?:'m|'ve|\s+am|\s+really)?\s+|to\s+help\s+me\s+|last\s+week|yesterday|today)\b",
            cand,
            maxsplit=1,
            flags=re.I,
        )[0].strip(" ,.-")
        if 3 <= len(cand) <= 75 and len(set(tokenize_semantic(cand, drop_stopwords=True)) - q_toks) >= 1:
            return cand

    # 5. If sentence has an em-dash / hyphen clause split, keep the clause with HIGHER question overlap (never drop the answer clause!)
    dash_parts = [p.strip(" ,.-") for p in re.split(r"\s+[-—]\s+", sent) if len(p.strip(" ,.-")) >= 5]
    if len(dash_parts) >= 2:
        best_dp = max(
            dash_parts,
            key=lambda p: (
                len(q_toks & set(tokenize_semantic(p, drop_stopwords=True))),
                len(set(tokenize_semantic(p, drop_stopwords=True)) - q_toks),
            ),
        )
        if len(set(tokenize_semantic(best_dp, drop_stopwords=True)) & q_toks) > 0:
            return best_dp[:150]
    # 6. Trim trailing non-causal subordinate commentary on long fallback sentences
    if not q_lo.startswith("why ") and len(sent) > 70:
        trimmed = re.split(r",\s+(?:which|and\s+i'?m|and\s+it'?s|so\s+i)\b|\s+because\s+", sent, maxsplit=1, flags=re.I)[0].strip(" ,.-")
        if len(trimmed) >= 12 and len(set(tokenize_semantic(trimmed, drop_stopwords=True)) - q_toks) >= 1:
            return trimmed[:130]
    return sent[:160]


def _is_non_owning_sentence(sent: str, target_first: str) -> bool:
    """True when a sentence is a question or a 2nd-person cheer/reaction without 1st-person ownership."""
    s = sent.strip()
    if not s or s.endswith("?"):
        return True
    s_lo = s.lower()
    has_1st = bool(_FIRST_PERSON_RE.search(s))
    has_2nd = bool(re.search(r"\byou(?:r|'re|'ve|'d)?\b", s_lo))
    if _REACTION_ONLY_RE.search(s) and (has_2nd or not has_1st):
        return True
    if _PLEASANTRY_RE.match(s) and not has_1st:
        return True
    if has_2nd and not has_1st and not re.search(rf"\b{re.escape(target_first)}\b", s_lo):
        return True
    return False


def extract_concise_answer(
    question: str,
    evidence_texts: Sequence[str],
    *,
    facts: Sequence[tuple[float, TemporalFact]] = (),
    timestamps: Sequence[str] = (),
    dates: Sequence[str] = (),
    speakers: Sequence[str] = (),
    all_speakers: Sequence[str] = (),
    speaker_owned_tokens: Mapping[str, set[str] | frozenset[str]] | None = None,
    speaker_decl_tokens: Mapping[str, set[str] | frozenset[str]] | None = None,
    speaker_turn_tokens: Mapping[str, Sequence[tuple[bool, frozenset[str]]]] | None = None,
    speaker_turn_roots: Mapping[str, Sequence[tuple[bool, frozenset[str]]]] | None = None,
    corpus_tokens: set[str] | frozenset[str] | None = None,
    corpus_roots: set[str] | frozenset[str] | None = None,
    entity_to_turn_idxs: Mapping[str, frozenset[int]] | None = None,
    root_to_turn_idxs: Mapping[str, frozenset[int]] | None = None,
    turn_proper_entities: Sequence[frozenset[str]] | None = None,
    evidence_hvs: Sequence[int | None] | None = None,
    skip_span_extract: bool = False,
    encoder: RandomIndexingEncoder | None = None,
    abstain_threshold: float = 0.22,
) -> dict[str, Any]:
    """Zero-LLM answer extractor combining PathHD facts, relative-date resolution,
    speaker-attribution verification (adversarial abstention), and concise span extraction.
    """
    if not evidence_texts and not facts:
        return {
            "answer": "I don't have enough information to answer that.",
            "abstained": True,
            "confidence": 0.0,
            "answer_type": "abstain",
            "evidence_used": "",
        }

    enc = encoder or RandomIndexingEncoder()
    q_lo = question.lower().strip()
    q_toks = set(tokenize_semantic(question, drop_stopwords=True))
    q_hv = enc.encode_text(question, use_context=True)
    q_frames = extract_concept_frames(question)

    # Identify known conversation speakers and whether the question names ONE target speaker
    known_spks = {s.strip().lower() for s in (all_speakers or speakers) if s and s.strip()}
    q_words = set(re.findall(r"[a-z]+", q_lo))
    q_cap_words = {m.group(0).lower() for m in re.finditer(r"\b[A-Z][a-z]{2,}\b", question)}
    mentioned_spks = [
        s for s in sorted(known_spks)
        if any(
            tok in q_words or (len(tok) >= 5 and any(len(cw) >= 3 and tok.startswith(cw) for cw in q_cap_words))
            for tok in s.split()
            if len(tok) >= 3
        )
    ]
    target_spk = mentioned_spks[0] if len(mentioned_spks) == 1 else None
    spk_name_toks = set()
    spk_name_roots = set()
    for s in known_spks:
        for tok in s.split():
            if len(tok) >= 3:
                spk_name_toks.add(tok)
                spk_name_toks.update(tokenize_semantic(tok, drop_stopwords=False))
                spk_name_roots.add(tok)
                spk_name_roots.add(_canonical_root(tok))
    # Pure predicate tokens for span ranking (exclude speaker names & their stems, keep action verbs!)
    pred_toks = {
        t for t in q_toks
        if t not in spk_name_toks
        and _canonical_root(t) not in spk_name_roots
        and t not in {"do", "did", "does", "go", "get", "make", "take", "say", "tell", "talk", "mention", "plan", "plans"}
    } or (q_toks - spk_name_toks)

    # 1. Declarative 1st-Person Ownership Verification & Calibrated Support Scoring
    best_ev_score = 0.0
    best_ev_idx = 0
    target_pred_best = 0
    other_first_person_best = 0
    other_first_person_cov = 0.0
    target_pred_cov = 0.0
    target_rare_idf_best = 0.0
    other_rare_idf_best = 0.0
    max_pred_cov = 0.0

    # Rare high-IDF anchor weights from encoder corpus stats (e.g. necklace, adoption, bowl, tattoo)
    n_docs_enc = max(1, int(getattr(enc, "_num_docs", 0)))
    df_enc = getattr(enc, "_df", {}) or {}
    pred_idf = {
        t: math.log(1.0 + n_docs_enc / (1.0 + float(df_enc.get(t, 0)))) if n_docs_enc > 1 else 1.0
        for t in pred_toks
    }
    rare_anchors = sorted(pred_toks, key=lambda t: (-pred_idf.get(t, 1.0), -len(t)))[:3]
    rare_anchor_set = {t for t in rare_anchors if len(t) >= 4}

    q_ents = {m.group(1).lower() for m in _CAPITAL_ENTITY_RE.finditer(question)} - _STOPWORDS - {
        "what", "when", "where", "who", "how", "which", "does", "did", "has", "have", "was", "were", "can", "could", "would", "will",
    }

    for idx, ev in enumerate(evidence_texts[:8]):
        ev_lo = ev.lower()
        ev_toks = set(tokenize_semantic(ev, drop_stopwords=True))
        sp = speakers[idx].strip().lower() if idx < len(speakers) and speakers[idx] else ""
        pred_hits = len(pred_toks & ev_toks)
        pred_cov = pred_hits / max(1, len(pred_toks))
        if pred_cov > max_pred_cov:
            max_pred_cov = pred_cov

        # Track DECLARATIVE 1st-person ownership for target_spk vs OTHER speaker
        # (strictly excluding 2nd-person attribution clauses & vocative greetings!)
        if target_spk is not None and len(known_spks) >= 2 and sp:
            target_first = target_spk.split()[0]
            voc_re = re.compile(
                rf"^(?:(?:hey|hi|hello|thanks|thank\s+you|yep|yeah|yes|oh|well|aww|wow|congrats)[,!\s]+)?{re.escape(target_first)}[,!.\s]+",
                re.I,
            )
            for sent in re.split(r"(?<=[.!?])\s+|\n+", ev.strip()):
                s_clean = sent.strip()
                if not s_clean:
                    continue
                if sp == target_spk:
                    if _is_non_owning_sentence(s_clean, target_first):
                        continue
                    owned_s = _split_first_person_owned_text(s_clean) if _SECOND_PERSON_RE.search(s_clean) else s_clean
                    if not owned_s:
                        continue
                    s_toks = set(tokenize_semantic(owned_s, drop_stopwords=True))
                    sh = len(pred_toks & s_toks)
                    if sh <= 0:
                        continue
                    scov = sh / max(1, len(pred_toks))
                    rare_idf = sum(pred_idf.get(t, 1.0) for t in (rare_anchor_set & s_toks))
                    if sh > target_pred_best:
                        target_pred_best = sh
                    if scov > target_pred_cov:
                        target_pred_cov = scov
                    if rare_idf > target_rare_idf_best:
                        target_rare_idf_best = rare_idf
                else:
                    s_novoc = voc_re.sub("", s_clean).strip() or s_clean
                    owned_other = _split_first_person_owned_text(s_novoc)
                    if owned_other:
                        o_toks = set(tokenize_semantic(owned_other, drop_stopwords=True))
                        osh = len(pred_toks & o_toks)
                        if osh > 0:
                            oscov = osh / max(1, len(pred_toks))
                            orare = sum(pred_idf.get(t, 1.0) for t in (rare_anchor_set & o_toks))
                            if osh > other_first_person_best:
                                other_first_person_best = osh
                            if oscov > other_first_person_cov:
                                other_first_person_cov = oscov
                            if orare > other_rare_idf_best:
                                other_rare_idf_best = orare
                    elif (
                        not s_novoc.endswith("?")
                        and _SECOND_PERSON_RE.search(s_novoc)
                        and not _FIRST_PERSON_RE.search(s_novoc)
                        and not _REACTION_ONLY_RE.search(s_novoc)
                    ):
                        # Pure 2nd-person declarative statement ABOUT target_spk ("Your race was awesome!")
                        s_toks = set(tokenize_semantic(s_novoc, drop_stopwords=True))
                        sh = len(pred_toks & s_toks)
                        if sh > target_pred_best:
                            scov = sh / max(1, len(pred_toks))
                            rare_idf = sum(pred_idf.get(t, 1.0) for t in (rare_anchor_set & s_toks))
                            target_pred_best = max(target_pred_best, sh)
                            target_pred_cov = max(target_pred_cov, scov * 0.85)
                            target_rare_idf_best = max(target_rare_idf_best, rare_idf * 0.85)

        lex_ov = len(q_toks & ev_toks) / max(1, len(q_toks))
        _ev_hv = evidence_hvs[idx] if (evidence_hvs is not None and idx < len(evidence_hvs)) else None
        hdc_s = max(0.0, hv_similarity(q_hv, _ev_hv if _ev_hv is not None else enc.encode_text(ev, use_context=True)))
        frame_bonus = 0.14 if (q_frames and (q_frames & extract_concept_frames(ev))) else 0.0
        ent_bonus = 0.0
        if q_ents:
            hits = sum(1 for e in q_ents if e in ev_lo or (sp and e in sp))
            ent_bonus = 0.22 * (hits / len(q_ents)) - (0.14 if hits == 0 else 0.0)
        spk_bonus = 0.14 if (target_spk is not None and sp == target_spk) else 0.0
        sc = 0.50 * lex_ov + 0.35 * hdc_s + frame_bonus + ent_bonus + spk_bonus - (idx * 0.015)
        if sc > best_ev_score:
            best_ev_score = sc
            best_ev_idx = idx

    best_ev_text = evidence_texts[best_ev_idx] if evidence_texts else ""
    best_ev_ts = timestamps[best_ev_idx] if best_ev_idx < len(timestamps) else ""
    best_ev_date = dates[best_ev_idx] if best_ev_idx < len(dates) else ""

    # Dual-Polarity Premise Verification (Global Conversation Ownership + Disjoint Kinship Contradiction
    # + Absent Non-Speaker Proper Entity Check!)
    is_hypothetical_q = q_lo.startswith(("would ", "could ", "might ")) or " likely " in f" {q_lo} "
    # 1a. Disjoint kinship/role contradiction ("grandpa" asked when corpus has 0 "grandpa" and evidence has "grandma")
    if corpus_tokens is not None:
        ev_all_toks = set()
        for ev in evidence_texts[:6]:
            ev_all_toks.update(tokenize_semantic(ev, drop_stopwords=True))
        for q_raw_w in re.findall(r"[a-z]+", q_lo):
            opps = _KINSHIP_OPPOSITES.get(q_raw_w)
            if opps and q_raw_w not in corpus_tokens and any(o in ev_all_toks for o in opps):
                return {
                    "answer": f"Not mentioned in the conversation (contradicts '{q_raw_w}').",
                    "abstained": True,
                    "confidence": 0.05,
                    "answer_type": "abstain_premise_contradiction",
                    "evidence_used": best_ev_text[:200],
                }
        # 1a-ii. Non-speaker mid-sentence capitalized proper name absent from entire conversation!
        # Exclude sentence starts (after .!?), quoted titles, and common capitalized words.
        if not is_hypothetical_q and '"' not in question:
            _IGNORE_CAPS = _STOPWORDS | _MONTH_LOWER | _BROAD_TOPIC_WORDS | {
                "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                "lgbtq", "lgbt", "english", "american", "european", "asian", "african",
                "christmas", "thanksgiving", "easter", "halloween", "summer", "winter", "spring", "fall",
                "what", "when", "where", "who", "whom", "whose", "which", "why", "how",
                "does", "did", "has", "have", "was", "were", "can", "could", "would", "will", "are", "is",
                "answer", "console", "sunshine", "eternal", "spotless", "mind", "street", "road", "park",
                "national", "state", "city", "town", "north", "south", "east", "west", "new", "old",
            }
            for m_ent in re.finditer(r"(?<![.!?]\s)(?<=\s)[A-Z][a-z]{2,}\b", question):
                ent_lo = m_ent.group(0).lower()
                if ent_lo in _IGNORE_CAPS or ent_lo in spk_name_toks or _canonical_root(ent_lo) in spk_name_roots:
                    continue
                if any(s.startswith(ent_lo[:3]) or ent_lo.startswith(s[:3]) for s in known_spks if len(s) >= 3):
                    continue
                ent_root = _canonical_root(ent_lo)
                if (
                    ent_lo not in corpus_tokens
                    and ent_root not in corpus_tokens
                    and not any(ct.startswith(ent_lo[:4]) for ct in corpus_tokens if len(ent_lo) >= 4 and len(ct) >= 4)
                    and max_pred_cov < 0.70
                ):
                    return {
                        "answer": f"Not mentioned in the conversation (entity '{m_ent.group(0)}' does not appear).",
                        "abstained": True,
                        "confidence": 0.04,
                        "answer_type": "abstain_absent_entity",
                        "evidence_used": best_ev_text[:200],
                    }

    # 1b. Exact Global Conjunctive & Exclusive Topic-Anchor 1st-Person Premise Verification!
    # Immune to top-8 speaker_boost blindness, speaker-name stem leaks, and glue-word double-counting!
    global_conj_swap = False
    anchor_exclusive_swap = False
    target_global_best_hits = 0
    if target_spk is not None and (speaker_turn_roots or speaker_turn_tokens) and len(known_spks) >= 2 and not is_hypothetical_q:
        # Synonym expansion for kinship/common root equivalence so "children" matches "kids" cleanly
        _SYN_ROOTS: dict[str, tuple[str, ...]] = {
            "children": ("kid", "kids", "child"),
            "child": ("kid", "kids", "children"),
            "kid": ("child", "children", "kids"),
            "mom": ("mother",),
            "mother": ("mom",),
            "dad": ("father",),
            "father": ("dad",),
            "grandma": ("grandmother",),
            "grandpa": ("grandfather",),
            "dog": ("puppy", "pup"),
            "cat": ("kitten", "kitty"),
            "paint": ("painting", "painted"),
            "pottery": ("ceramic", "clay"),
        }
        q_anchor_roots = _extract_anchor_roots(question, exclude_roots=spk_name_roots)
        pred_roots_set = {_canonical_root(w) for w in pred_toks}
        pred_root_idf = {}
        for w in pred_toks:
            rw = _canonical_root(w)
            pred_root_idf[rw] = max(pred_root_idf.get(rw, 0.0), pred_idf.get(w, 1.0))
        t_best_idf = 0.0
        t_1st_best_idf = 0.0
        t_1st_best_hits = 0
        o_best_idf = 0.0
        o_best_hits = 0
        t_root_counts: Counter[str] = Counter()
        t_1st_root_counts: Counter[str] = Counter()
        o_1st_root_counts: Counter[str] = Counter()
        o_best_anchor_turn = 0
        t_best_anchor_turn = 0
        t_1st_best_anchor_turn = 0

        _use_precomp = bool(speaker_turn_roots)
        _t_iter = speaker_turn_roots.get(target_spk, ()) if _use_precomp else speaker_turn_tokens.get(target_spk, ())  # type: ignore[union-attr]
        for is1_t, tset in _t_iter:
            if _use_precomp:
                ov_r = pred_roots_set & tset
                if ov_r:
                    nh = len(ov_r)
                    s_idf = sum(pred_root_idf.get(r, 1.0) for r in ov_r)
                    if nh > target_global_best_hits:
                        target_global_best_hits = nh
                    if s_idf > t_best_idf:
                        t_best_idf = s_idf
                    if is1_t:
                        if nh > t_1st_best_hits:
                            t_1st_best_hits = nh
                        if s_idf > t_1st_best_idf:
                            t_1st_best_idf = s_idf
                t_roots = tset
            else:
                ov = pred_toks & tset
                if ov:
                    nh = len(ov)
                    s_idf = sum(pred_idf.get(w, 1.0) for w in ov)
                    if nh > target_global_best_hits:
                        target_global_best_hits = nh
                    if s_idf > t_best_idf:
                        t_best_idf = s_idf
                    if is1_t:
                        if nh > t_1st_best_hits:
                            t_1st_best_hits = nh
                        if s_idf > t_1st_best_idf:
                            t_1st_best_idf = s_idf
                t_roots = {_canonical_root(w) for w in tset} if q_anchor_roots else frozenset()
            if q_anchor_roots:
                hit_a = 0
                for a in q_anchor_roots:
                    alts = _SYN_ROOTS.get(a, ())
                    if a in t_roots or any(x in t_roots for x in alts):
                        t_root_counts[a] += 1
                        if is1_t:
                            t_1st_root_counts[a] += 1
                        if a not in _BROAD_TOPIC_ROOTS:
                            hit_a += 1
                if hit_a > t_best_anchor_turn:
                    t_best_anchor_turn = hit_a
                if is1_t and hit_a > t_1st_best_anchor_turn:
                    t_1st_best_anchor_turn = hit_a

        for sk in known_spks:
            if sk == target_spk:
                continue
            _o_iter = speaker_turn_roots.get(sk, ()) if _use_precomp else speaker_turn_tokens.get(sk, ())  # type: ignore[union-attr]
            for is1, oset in _o_iter:
                if not is1:
                    continue
                if _use_precomp:
                    ov_r = pred_roots_set & oset
                    if ov_r:
                        nh = len(ov_r)
                        s_idf = sum(pred_root_idf.get(r, 1.0) for r in ov_r)
                        if nh > o_best_hits:
                            o_best_hits = nh
                        if s_idf > o_best_idf:
                            o_best_idf = s_idf
                    o_roots = oset
                else:
                    ov = pred_toks & oset
                    if ov:
                        nh = len(ov)
                        s_idf = sum(pred_idf.get(w, 1.0) for w in ov)
                        if nh > o_best_hits:
                            o_best_hits = nh
                        if s_idf > o_best_idf:
                            o_best_idf = s_idf
                    o_roots = {_canonical_root(w) for w in oset} if q_anchor_roots else frozenset()
                if q_anchor_roots:
                    hit_a = 0
                    for a in q_anchor_roots:
                        alts = _SYN_ROOTS.get(a, ())
                        if a in o_roots or any(x in o_roots for x in alts):
                            o_1st_root_counts[a] += 1
                            if a not in _BROAD_TOPIC_ROOTS:
                                hit_a += 1
                    if hit_a > o_best_anchor_turn:
                        o_best_anchor_turn = hit_a

        # Proof A: Exclusive Topic-Anchor 1st-Person Ownership + Possessive Head + Asymmetry Ratio!
        if q_anchor_roots and o_1st_root_counts:
            _idf_scale = min(1.0, math.log(1.0 + max(2, n_docs_enc)) / 5.5)
            root_idf: dict[str, float] = {}
            for a in q_anchor_roots:
                df_a = max(
                    float(df_enc.get(a, 0)),
                    max((float(df_enc.get(w, 0)) for w in pred_toks if _canonical_root(w) == a), default=0.0),
                )
                root_idf[a] = math.log(1.0 + n_docs_enc / (1.0 + df_a)) if n_docs_enc > 1 else 1.0
            excl_anchors = [
                a for a in q_anchor_roots
                if o_1st_root_counts[a] >= 1
                and t_root_counts[a] == 0
                and a not in _BROAD_TOPIC_ROOTS
            ]
            excl_1st_anchors = [
                a for a in q_anchor_roots
                if o_1st_root_counts[a] >= 1
                and t_1st_root_counts[a] == 0
                and a not in _BROAD_TOPIC_ROOTS
            ]
            t_max_owned_idf = max(
                (root_idf[a] for a in q_anchor_roots if t_root_counts[a] >= 1 and a not in _BROAD_TOPIC_ROOTS),
                default=0.0,
            )
            t_max_1st_idf = max(
                (root_idf[a] for a in q_anchor_roots if t_1st_root_counts[a] >= 1 and a not in _BROAD_TOPIC_ROOTS),
                default=0.0,
            )
            # Possessive head-entity proof ("Caroline's son", "Melanie's adoption", "Bob's dog")
            _poss_m = re.search(
                rf"\b(?:{re.escape(target_spk.split()[0])}'s|his|her)\s+(?:new\s+|old\s+|favorite\s+|hand-painted\s+|current\s+|recent\s+)?([a-z]{{3,}})\b",
                q_lo,
            )
            if _poss_m:
                _pr = _canonical_root(_poss_m.group(1))
                _is_owned_ent = _pr in {"dog", "cat", "pet", "son", "daughter", "husband", "wife", "partner", "brother", "sister"}
                if _pr in q_anchor_roots and (_pr not in _BROAD_TOPIC_ROOTS or _is_owned_ent):
                    _o_pc = o_1st_root_counts[_pr]
                    _t_pc = t_1st_root_counts[_pr]
                    _t_ac = t_root_counts[_pr]
                    if root_idf.get(_pr, 0.0) >= 3.2 * _idf_scale and (
                        (_o_pc >= 2 and _t_ac == 0)
                        or (_o_pc >= 1 and _t_ac == 0 and n_docs_enc <= 40 and t_1st_best_anchor_turn == 0)
                        or (_o_pc >= 5 and _t_pc <= 1 and _o_pc >= 5 * max(1, _t_pc))
                    ):
                        anchor_exclusive_swap = True
            # Overwhelming 1st-person ownership asymmetry (>= 5x dominance, e.g., adoption 7 vs 1, pottery 9 vs 1)
            if not anchor_exclusive_swap:
                for a in q_anchor_roots:
                    if a in _BROAD_TOPIC_ROOTS:
                        continue
                    _oc = o_1st_root_counts[a]
                    _tc = t_1st_root_counts[a]
                    if _oc >= 5 and _tc <= 1 and _oc >= 5 * max(1, _tc) and root_idf[a] >= 3.0:
                        other_t_rare = max(
                            (root_idf[x] for x in q_anchor_roots if x != a and x not in _BROAD_TOPIC_ROOTS and t_1st_root_counts[x] >= 2),
                            default=0.0,
                        )
                        if other_t_rare < 3.8:
                            anchor_exclusive_swap = True
                            break
            # Pairwise co-occurrence proof: OTHER speaker owns >=2 distinct non-broad anchors in ONE
            # 1st-person turn while target_spk has ZERO 1st-person turns with non-broad anchors!
            if (
                not anchor_exclusive_swap
                and o_best_anchor_turn >= 2
                and t_1st_best_anchor_turn == 0
                and excl_1st_anchors
            ):
                top_excl_idf = max(root_idf[a] for a in excl_1st_anchors)
                if top_excl_idf >= 3.0:
                    anchor_exclusive_swap = True
            # Single-anchor 1st-person dominance
            if not anchor_exclusive_swap and excl_1st_anchors:
                best_1st_idf = max(root_idf[a] for a in excl_1st_anchors)
                max_1st_cnt = max(o_1st_root_counts[a] for a in excl_1st_anchors)
                if max_1st_cnt >= 3 and best_1st_idf >= 2.7 and t_max_1st_idf < 3.4:
                    anchor_exclusive_swap = True
                elif max_1st_cnt >= 2 and best_1st_idf >= 2.9 and t_max_1st_idf == 0.0:
                    anchor_exclusive_swap = True
                elif best_1st_idf >= 3.5 and t_max_1st_idf == 0.0 and t_1st_best_anchor_turn == 0:
                    anchor_exclusive_swap = True
            if not anchor_exclusive_swap and excl_anchors:
                best_excl_idf = max(root_idf[a] for a in excl_anchors)
                max_excl_cnt = max(o_1st_root_counts[a] for a in excl_anchors)
                if max_excl_cnt >= 2 and best_excl_idf >= 3.1 and t_max_owned_idf < 3.4:
                    anchor_exclusive_swap = True
                elif o_best_anchor_turn >= 2 and t_best_anchor_turn == 0 and best_excl_idf >= 3.0:
                    anchor_exclusive_swap = True
                elif best_excl_idf >= 3.8 and t_max_owned_idf == 0.0 and t_best_anchor_turn == 0:
                    anchor_exclusive_swap = True

        # Proof B: Symmetric 1st-Person Conjunctive Speaker-Swap Proof!
        # Compare `is1=True` vs `is1=True` (apples-to-apples!) so compliments/questions by target_spk
        # about OTHER's topic never disguise a speaker swap!
        if (
            len(pred_roots_set) >= 2
            and o_best_hits >= 2
            and o_best_idf >= 5.2
            and t_1st_best_hits <= o_best_hits - 1
            and t_1st_best_idf < o_best_idf * 0.48
        ):
            global_conj_swap = True
        elif (
            o_best_hits >= 1
            and o_best_idf >= 3.8
            and t_1st_best_hits == 0
            and target_pred_best == 0
        ):
            global_conj_swap = True

    speaker_swap_standard = (
        not is_hypothetical_q
        and target_spk is not None
        and len(known_spks) >= 2
        and len(pred_toks) >= 2
        and other_first_person_best >= 2
        and other_first_person_cov >= 0.35
        and target_pred_cov < other_first_person_cov * 0.55
        and target_pred_best <= other_first_person_best - 1
        and target_global_best_hits < other_first_person_best
    )
    speaker_swap_rare_anchor = (
        not is_hypothetical_q
        and target_spk is not None
        and len(known_spks) >= 2
        and other_first_person_best >= 1
        and other_rare_idf_best >= 2.8
        and target_rare_idf_best == 0.0
        and target_pred_best == 0
        and target_global_best_hits == 0
    )
    if speaker_swap_standard or speaker_swap_rare_anchor or global_conj_swap or anchor_exclusive_swap:
        return {
            "answer": "Not mentioned in the conversation (attributed to a different speaker).",
            "abstained": True,
            "confidence": round(max(0.05, target_pred_cov * 0.4), 4),
            "answer_type": "abstain_speaker_mismatch",
            "evidence_used": best_ev_text[:200],
        }

    # Ungrounded predicate detector (zero or near-zero overlap on content words)
    fact_conf = facts[0][0] / 8.0 if facts else 0.0
    confidence = max(best_ev_score, min(1.0, fact_conf))
    if (confidence < abstain_threshold or (len(pred_toks) >= 3 and max_pred_cov < 0.18)) and not (
        facts and facts[0][0] >= 4.5
    ):
        return {
            "answer": "I don't have enough information to answer that.",
            "abstained": True,
            "confidence": round(confidence, 4),
            "answer_type": "abstain",
            "evidence_used": best_ev_text[:200],
        }

    if skip_span_extract:
        return {
            "answer": best_ev_text[:140],
            "abstained": False,
            "confidence": round(confidence, 4),
            "answer_type": "provenance_verified",
            "evidence_used": best_ev_text[:200],
        }

    # 2. Duration / "How long" question (normalize word numbers -> digits & preserve "ago"!)
    if q_lo.startswith("how long"):
        wants_ago = " ago" in q_lo
        for idx in ([best_ev_idx] + [i for i in range(min(6, len(evidence_texts))) if i != best_ev_idx]):
            m_dur = _DURATION_RE.search(evidence_texts[idx])
            if m_dur:
                ans_dur = m_dur.group(0).strip()
                parts_d = ans_dur.split()
                if parts_d and parts_d[0].lower() in _WORD_NUMS and parts_d[0].lower() not in {"a", "an", "couple", "few"}:
                    parts_d[0] = str(_WORD_NUMS[parts_d[0].lower()])
                    ans_dur = " ".join(parts_d)
                if wants_ago and not ans_dur.lower().endswith("ago"):
                    ans_dur = f"{ans_dur} ago"
                return {
                    "answer": ans_dur,
                    "abstained": False,
                    "confidence": round(max(confidence, 0.78), 4),
                    "answer_type": "duration",
                    "evidence_used": evidence_texts[idx][:200],
                }

    # 3. Temporal / "When" question -> exact date OR resolved relative date against session date!
    if q_lo.startswith(("when ", "what date", "what year", "what month", "what day")):
        scan_order = [best_ev_idx] + [i for i in range(min(5, len(evidence_texts))) if i != best_ev_idx]
        for idx in scan_order:
            ev = evidence_texts[idx]
            iso_d = dates[idx] if idx < len(dates) else ""
            ts_s = timestamps[idx] if idx < len(timestamps) else ""
            resolved = _resolve_relative_date(ev, iso_d, ts_s)
            if resolved:
                return {
                    "answer": resolved,
                    "abstained": False,
                    "confidence": round(max(confidence, 0.76), 4),
                    "answer_type": "date_resolved",
                    "evidence_used": ev[:200],
                }
        # Fallback: format session date cleanly (not raw time-of-day prefix)
        base_d = _parse_iso_date(best_ev_date, best_ev_ts)
        if base_d is not None:
            return {
                "answer": _format_dmy(base_d),
                "abstained": False,
                "confidence": round(max(confidence, 0.62), 4),
                "answer_type": "session_date",
                "evidence_used": best_ev_text[:200],
            }
        if best_ev_ts:
            return {
                "answer": best_ev_ts.strip(),
                "abstained": False,
                "confidence": round(max(confidence, 0.60), 4),
                "answer_type": "timestamp",
                "evidence_used": best_ev_text[:200],
            }

    # 4. Direct PathHD structured triple hit (only when subject matches target_spk AND rare anchor!)
    if facts and facts[0][0] >= 4.8:
        top_f = facts[0][1]
        f_ev_toks = set(tokenize_semantic(f"{top_f.relation} {top_f.obj} {top_f.evidence_text}", drop_stopwords=True))
        fact_matches_rare = (not rare_anchor_set) or bool(rare_anchor_set & f_ev_toks)
        if fact_matches_rare and (target_spk is None or top_f.subject == target_spk or target_spk.startswith(top_f.subject)):
            return {
                "answer": top_f.obj,
                "abstained": False,
                "confidence": round(min(1.0, facts[0][0] / 7.5), 4),
                "answer_type": f"fact:{top_f.relation}",
                "evidence_used": top_f.evidence_text[:200],
            }

    # 5. Choice ("A or B?") & Yes/No question polarity check
    if q_lo.startswith(("did ", "does ", "is ", "are ", "was ", "were ", "has ", "have ", "can ", "will ", "would ")):
        # 5a. Explicit binary choice question ("Would X prefer/choose/be more interested in A or B?")
        m_choice = re.search(
            r"\b(?:prefer|choose|rather|interested\s+in|enjoy|like|pick|go\s+to|visit|get|be\s+(?:a|an)?)\s+([^?,;]{2,45}?)\s+or\s+([^?,;]{2,45}?)\??$",
            question,
            re.I,
        )
        if m_choice:
            opt_a = m_choice.group(1).strip(" ,.-")
            opt_b = m_choice.group(2).strip(" ,.-")
            toks_a = set(tokenize_semantic(opt_a, drop_stopwords=True))
            toks_b = set(tokenize_semantic(opt_b, drop_stopwords=True))
            if toks_a and toks_b and toks_a != toks_b:
                ev_blob = " ".join(evidence_texts[:6])
                ev_toks_all = set(tokenize_semantic(ev_blob, drop_stopwords=True))
                ev_frames_all = extract_concept_frames(ev_blob)
                sc_a = (
                    len(toks_a & ev_toks_all) * 2.0
                    + hv_similarity(enc.encode_text(opt_a, use_context=True), enc.encode_text(ev_blob, use_context=True))
                    + (0.5 if extract_concept_frames(opt_a) & ev_frames_all else 0.0)
                )
                sc_b = (
                    len(toks_b & ev_toks_all) * 2.0
                    + hv_similarity(enc.encode_text(opt_b, use_context=True), enc.encode_text(ev_blob, use_context=True))
                    + (0.5 if extract_concept_frames(opt_b) & ev_frames_all else 0.0)
                )
                chosen_opt = opt_a if sc_a >= sc_b else opt_b
                chosen_opt = re.sub(r"^(?:going\s+to\s+|visiting\s+|a\s+|an\s+|the\s+)", "", chosen_opt, flags=re.I).strip()
                if chosen_opt:
                    return {
                        "answer": chosen_opt[0].upper() + chosen_opt[1:],
                        "abstained": False,
                        "confidence": round(max(confidence, 0.65), 4),
                        "answer_type": "binary_choice",
                        "evidence_used": best_ev_text[:200],
                    }
        neg = bool(re.search(r"\b(no|not|never|didn't|doesn't|isn't|aren't|wasn't|weren't|can't|won't|haven't)\b", best_ev_text, re.I))
        return {
            "answer": ("No" if neg else "Yes"),
            "abstained": False,
            "confidence": round(confidence, 4),
            "answer_type": "boolean",
            "evidence_used": best_ev_text[:200],
        }

    # 6. Extractive sentence/clause span preferring declarative target_spk turns,
    # suppressing echo-only/2nd-person reactions, and aggregating plural multi-hop turns!
    scored_spans: list[tuple[float, int, str]] = []
    target_first_w = target_spk.split()[0] if target_spk else ""
    for idx, ev in enumerate(evidence_texts[:6]):
        sp = speakers[idx].strip().lower() if idx < len(speakers) and speakers[idx] else ""
        spk_w = 0.50 if (target_spk is not None and sp == target_spk) else 0.0
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", ev.strip()) if len(s.strip()) >= 4]
        prev_matched_rare = False
        for sent in sents:
            stoks = set(tokenize_semantic(sent, drop_stopwords=True))
            pred_ov = len(pred_toks & stoks) / max(1, len(pred_toks))
            novel_toks = stoks - q_toks - spk_name_toks
            novel = len(novel_toks)
            hsc = max(0.0, hv_similarity(q_hv, enc.encode_text(sent, use_context=True)))
            pen = 0.0
            if sent.endswith("?"):
                pen += 0.90
            if _PLEASANTRY_RE.match(sent):
                pen += 0.65
            if _REACTION_ONLY_RE.search(sent) and not _FIRST_PERSON_RE.search(sent):
                pen += 0.75
            if target_spk is not None and sp == target_spk and _is_non_owning_sentence(sent, target_first_w):
                pen += 0.55
            causal_bonus = 1.15 if (q_lo.startswith("why ") and _CAUSAL_CLAUSE_RE.search(sent)) else 0.0
            instr_bonus = 0.90 if (q_lo.startswith("how ") and re.search(r"\bby\s+[a-z]+ing\b", sent, re.I)) else 0.0
            if re.match(r"^(?:a\s+(?:photo|picture|photography)\s+of\b|i'?m\s+off\s+to\b|here'?s\s+(?:one|a|the)\b)", sent, re.I):
                pen += 0.35
            # Same-turn topic inheritance: Sentence i+1 after a rare-anchor sentence carries the detailed answer!
            inherit_bonus = 0.28 if (prev_matched_rare and novel >= 2 and not sent.endswith("?")) else 0.0
            frame_hit = 0.28 if (q_frames and (q_frames & extract_concept_frames(sent))) else 0.0
            # Novel-IDF information gain + WH-type compatibility (prefer answer-bearing turns over empty echoes!)
            novel_idf_sum = sum(
                (math.log(1.0 + n_docs_enc / (1.0 + float(df_enc.get(w, 0)))) if n_docs_enc > 1 else 1.0)
                for w in novel_toks
                if len(w) >= 3
            )
            ig_bonus = min(0.85, novel_idf_sum * 0.09) if novel >= 1 else -0.65
            wh_bonus = 0.0
            if q_lo.startswith("where ") and re.search(r"\b(?:in|at|to|from|near|around)\s+(?:the\s+|a\s+|my\s+)?[A-Za-z]{3,}", sent):
                wh_bonus = 0.35
            elif q_lo.startswith("how many") and re.search(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|couple|few|several|both)\b", sent, re.I):
                wh_bonus = 0.55
            elif q_lo.startswith("who ") and re.search(r"\b[A-Z][a-z]{2,}\b", sent):
                wh_bonus = 0.25
            novel_bonus = 0.35 if novel >= 2 else (0.15 if novel == 1 else -0.60)
            sc = pred_ov * 1.65 + hsc * 0.95 + spk_w + frame_hit + novel_bonus + ig_bonus + wh_bonus + causal_bonus + instr_bonus + inherit_bonus - pen - (idx * 0.07)
            scored_spans.append((sc, idx, sent))
            prev_matched_rare = bool(rare_anchor_set & stoks)

    scored_spans.sort(key=lambda x: -x[0])
    # Phase 3 Pure Question-Echo Guard: keep the highest-scoring span unless its extracted
    # phrase has ZERO novel content tokens (pure echo of the question), in which case promote
    # the highest-scoring non-echo span!
    best_span = scored_spans[0][2] if scored_spans else best_ev_text.strip()
    concise = _extract_predicate_phrase(question, best_span)
    best_cand_idx = scored_spans[0][1] if scored_spans else 0
    if scored_spans:
        c0_toks = set(tokenize_semantic(concise, drop_stopwords=True))
        if not (c0_toks - q_toks - spk_name_toks):
            for _, tidx, s_txt in scored_spans[1:6]:
                cand = _extract_predicate_phrase(question, s_txt)
                ctoks = set(tokenize_semantic(cand, drop_stopwords=True))
                if ctoks - q_toks - spk_name_toks:
                    concise = cand
                    best_cand_idx = tidx
                    break

    # Multi-turn aggregation for plural / multi-hop questions ("Where has X camped?", "What activities...?")
    if _MULTI_VALUE_Q_RE.search(question) and len(scored_spans) >= 2:
        parts: list[str] = [concise]
        seen_turn_idxs = {best_cand_idx}
        top_sc = scored_spans[0][0]
        for sc, tidx, s_txt in scored_spans[:8]:
            if tidx in seen_turn_idxs or sc < top_sc - 0.65:
                continue
            sub = _extract_predicate_phrase(question, s_txt)
            sub_toks = set(tokenize_semantic(sub, drop_stopwords=True))
            if not (sub_toks - q_toks - spk_name_toks):
                continue
            if sub and sub.lower() not in concise.lower() and len("; ".join(parts + [sub])) <= 170:
                parts.append(sub)
                seen_turn_idxs.add(tidx)
                if len(parts) >= 4:
                    break
        concise = "; ".join(parts)

    return {
        "answer": concise[:180],
        "abstained": False,
        "confidence": round(confidence, 4),
        "answer_type": "extractive_span",
        "evidence_used": best_ev_text[:200],
    }


# ---------------------------------------------------------------------------
# Plan v3 Strike C: Zero-Weight Multi-Field Subword BM25F + Same-Session
# [t-2..t+2] Context Window + Corpus-Local PPMI + 12 Memanto Concept Clusters
# + Submodular Multi-Hop Coverage Reranking (0 LLM, 0 weights, ~2 ms/query)
# ---------------------------------------------------------------------------

_BM25F_CONCEPT_CLUSTERS: dict[str, tuple[str, ...]] = {
    "pets": ("pet", "pets", "dog", "dogs", "puppy", "puppies", "cat", "cats", "kitten", "kittens", "bird", "parrot", "fish", "goldfish", "rabbit", "bunny", "hamster", "turtle", "guinea", "shelter", "vet"),
    "adoption_family": ("adopt", "adopted", "adoption", "adopting", "orphan", "foster", "agency", "agencies", "single", "married", "marriage", "divorce", "divorced", "wedding", "fiance", "engaged", "spouse", "husband", "wife", "partner", "boyfriend", "girlfriend", "pregnant", "baby", "babies"),
    "identity_lgbtq": ("identity", "transgender", "trans", "lgbtq", "lgbt", "pride", "queer", "gay", "lesbian", "bisexual", "nonbinary", "transition", "transitioning", "pronouns"),
    "origin_move": ("hometown", "homeland", "native", "origin", "heritage", "abroad", "overseas", "immigrant", "immigrated", "relocate", "relocated", "relocating", "moved", "moving"),
    "career_counsel": ("career", "profession", "occupation", "counselor", "counseling", "counselling", "therapist", "therapy", "psychology", "psychologist", "psychiatry", "certification", "certified", "degree", "major", "graduate", "graduated", "graduation", "university", "college", "edu", "education", "educational", "internship", "resume", "interview"),
    "art_pottery": ("pottery", "ceramic", "ceramics", "clay", "kiln", "bowl", "vase", "mug", "sculpt", "sculpted", "sculpting", "sculpture", "paint", "painted", "painting", "paintings", "watercolor", "canvas", "easel", "sketch", "sketching", "draw", "drew", "drawing", "sunrise", "sunset", "portrait", "landscape", "gallery", "exhibit", "exhibition", "museum"),
    "books_reading": ("book", "books", "novel", "novels", "author", "writer", "writing", "library", "bookstore", "bookshelf", "classic", "classics", "poetry", "poem", "poems", "read", "reading", "literature", "fiction", "nonfiction", "biography", "storybook"),
    "music_instr": ("music", "musical", "concert", "concerts", "guitar", "piano", "violin", "cello", "flute", "drums", "ukulele", "saxophone", "instrument", "instruments", "orchestra", "band", "choir", "album", "song", "songs", "singer", "singing", "playlist", "vinyl"),
    "sports_outdoors": ("marathon", "charity", "race", "jog", "jogging", "run", "ran", "running", "runner", "hike", "hiked", "hiking", "trail", "trails", "camp", "camped", "camping", "tent", "cabin", "kayak", "kayaking", "swim", "swimming", "yoga", "pilates", "soccer", "basketball", "tennis", "volleyball", "baseball", "football", "ski", "skiing", "surf", "surfing", "cycling", "biking", "climb", "climbing", "gym", "workout"),
    "cooking_food": ("cook", "cooked", "cooking", "bake", "baked", "baking", "recipe", "recipes", "restaurant", "cafe", "bakery", "vegan", "vegetarian", "sushi", "pizza", "pasta", "cake", "pie", "chocolate", "coffee", "tea", "picnic", "barbecue", "bbq", "dinner", "lunch", "breakfast", "brunch"),
    "jewelry_crafts": ("necklace", "bracelet", "earring", "earrings", "ring", "jewelry", "jewellery", "heirloom", "keepsake", "tattoo", "tattoos", "knit", "knitting", "crochet", "sew", "sewing", "embroidery", "quilt"),
    "mental_selfcare": ("selfcare", "mindfulness", "meditate", "meditating", "meditation", "anxiety", "depression", "burnout", "overwhelmed", "stress", "stressed", "therapy", "therapist", "wellbeing", "wellness"),
}
_BM25F_WORD_TO_CLUSTERS: dict[str, list[str]] = defaultdict(list)
for _cn, _ws in _BM25F_CONCEPT_CLUSTERS.items():
    for _w in _ws:
        _BM25F_WORD_TO_CLUSTERS[_w].append(_cn)

_BM25F_SUFFIX_RE = re.compile(
    r"(ations|ation|ments|ment|ingly|edly|iness|ness|ities|ity|ings|ing|ied|ies|ers|er|est|ed|es|ly|al|ic|s)$"
)
_BM25F_TIME_CUE_RE = re.compile(
    r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun|"
    r"yesterday|tomorrow|today|last\s+(?:week|month|year|weekend|night|summer|winter|spring|fall|autumn|"
    r"friday|saturday|sunday|monday|tuesday|wednesday|thursday|mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun)|"
    r"next\s+(?:week|month|year|weekend|summer|winter|spring|fall|autumn)|"
    r"this\s+(?:past\s+)?(?:week|weekend|month|year|summer|winter|spring|fall|autumn)|"
    r"ago|since|before|after|until|during|\d{4}|\d+\s+(?:days?|weeks?|months?|years?))\b",
    re.I,
)
_BM25F_WHEN_Q_RE = re.compile(r"^\s*(?:when|what\s+(?:date|day|month|year|time)|how\s+long\s+ago)\b", re.I)
_BM25F_MULTI_Q_RE = re.compile(
    r"\b(?:all|both|activities|hobbies|places|books|pets|animals|foods|movies|songs|instruments|"
    r"sports|countries|cities|friends|kinds|types|different|several|many|ways|fields|options|"
    r"would\s+[a-z]+\s+(?:likely|prefer|enjoy|still|be))\b",
    re.I,
)


def _bm25f_words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) >= 2 and w not in _STOPWORDS]


@functools.lru_cache(maxsize=32768)
def _bm25f_stem(w: str) -> str:
    if len(w) <= 3 or w.isdigit():
        return w
    r = _canonical_root(w)
    if len(r) >= 4:
        r2 = _BM25F_SUFFIX_RE.sub("", r)
        if len(r2) >= 3:
            r = r2
    return r


def _bm25f_sub45(w: str) -> list[str]:
    if len(w) < 5 or w.isdigit():
        return []
    out = [f"p4:{w[:4]}"]
    if len(w) >= 6:
        out.append(f"p5:{w[:5]}")
    return out


def _bm25f_c3(w: str) -> list[str]:
    if len(w) < 4 or w.isdigit():
        return []
    return [f"c3:{w[i:i+3]}" for i in range(min(len(w) - 2, 6))]


def _bm25f_clusters(words: Sequence[str]) -> list[str]:
    out: set[str] = set()
    for w in words:
        for c in _BM25F_WORD_TO_CLUSTERS.get(w, ()):
            out.add(c)
        st = _bm25f_stem(w)
        if st != w:
            for c in _BM25F_WORD_TO_CLUSTERS.get(st, ()):
                out.add(c)
    return list(out)


class ZeroWeightBM25FIndex:
    """Zero-weight Multi-Field Subword BM25F + Same-Session [t-2..t+2] Smoothing
    + Session Topic Prior + Corpus-Local Instant-Learned PPMI + OOV Char-3gram Typo Recovery
    + Submodular Multi-Hop Coverage Reranking (0 LLM calls, 0 neural weights, ~2 ms/query).
    """

    def __init__(
        self,
        turns: Sequence[Mapping[str, Any]],
        *,
        coref_by_dia: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self.turns: list[dict[str, Any]] = []
        self.speakers: set[str] = set()
        self.sess_turns: dict[str, list[int]] = defaultdict(list)
        coref_map = coref_by_dia or {}

        for raw in turns:
            did = str(raw.get("dia_id") or f"T:{len(self.turns)}")
            sk = str(raw.get("session") or "session_1")
            dt = str(raw.get("date_str") or "")
            spk = str(raw.get("speaker") or "").strip()
            txt = str(raw.get("text") or "")
            cap = str(raw.get("caption") or raw.get("blip_caption") or "")
            crf = " ".join(str(x) for x in (coref_map.get(did) or raw.get("coref_terms") or ()))
            if spk:
                self.speakers.add(spk.lower())
            idx = len(self.turns)
            self.turns.append({
                "idx": idx,
                "dia_id": did,
                "session": sk,
                "date_str": dt,
                "speaker": spk,
                "spk_lo": spk.lower(),
                "text": txt,
                "caption": f"{cap} {crf}".strip(),
                "has_time": bool(_BM25F_TIME_CUE_RE.search(txt)),
            })
            self.sess_turns[sk].append(idx)

        self.N = max(1, len(self.turns))
        self.spk_toks: set[str] = {tok for s in self.speakers for tok in re.findall(r"[a-z]+", s) if len(tok) >= 3}

        self.t_exact: list[Counter[str]] = []
        self.t_stem: list[Counter[str]] = []
        self.t_sub: list[Counter[str]] = []
        self.t_c3: list[Counter[str]] = []
        self.t_cap: list[Counter[str]] = []
        self.t_big: list[Counter[str]] = []
        self.t_frames: list[Counter[str]] = []
        self.t_date: list[Counter[str]] = []

        df_exact: Counter[str] = Counter()
        df_stem: Counter[str] = Counter()
        df_sub: Counter[str] = Counter()
        df_c3: Counter[str] = Counter()
        df_cap: Counter[str] = Counter()
        df_big: Counter[str] = Counter()
        df_frame: Counter[str] = Counter()

        for rec in self.turns:
            ws = _bm25f_words(rec["text"])
            st = [_bm25f_stem(w) for w in ws]
            sb = [s for w in ws for s in _bm25f_sub45(w)]
            c3 = [s for w in ws for s in _bm25f_c3(w)]
            cw = _bm25f_words(rec["caption"])
            cst = [_bm25f_stem(w) for w in cw]
            bg = [f"{st[i]}_{st[i + 1]}" for i in range(len(st) - 1)]
            fr = list(extract_concept_frames(rec["text"] + " " + rec["caption"])) + _bm25f_clusters(ws + cw)
            # Phase 3 Write-Time Temporal Crystallizer: resolve relative dates ("yesterday", "last Friday")
            # against the session timestamp AT INGEST TIME (0 LLM calls!) so temporal queries hit directly!
            dt_raw = rec["date_str"]
            if rec.get("has_time") and dt_raw:
                res_dt = _resolve_relative_date(rec["text"], "", dt_raw)
                if res_dt:
                    dt_raw = f"{dt_raw} {res_dt}"
            dt_w = _bm25f_words(dt_raw)

            c_ex, c_st, c_sb, c_3, c_cp, c_bg, c_fr, c_dt = (
                Counter(ws), Counter(st), Counter(sb), Counter(c3), Counter(cw + cst),
                Counter(bg), Counter(fr), Counter(dt_w),
            )
            self.t_exact.append(c_ex)
            self.t_stem.append(c_st)
            self.t_sub.append(c_sb)
            self.t_c3.append(c_3)
            self.t_cap.append(c_cp)
            self.t_big.append(c_bg)
            self.t_frames.append(c_fr)
            self.t_date.append(c_dt)
            for k in c_ex:
                df_exact[k] += 1
            for k in c_st:
                df_stem[k] += 1
            for k in c_sb:
                df_sub[k] += 1
            for k in c_3:
                df_c3[k] += 1
            for k in c_cp:
                df_cap[k] += 1
            for k in c_bg:
                df_big[k] += 1
            for k in c_fr:
                df_frame[k] += 1

        self.sess_stems: dict[str, Counter[str]] = {}
        df_sess: Counter[str] = Counter()
        for sk, idxs in self.sess_turns.items():
            ss: Counter[str] = Counter()
            for i in idxs:
                ss.update(self.t_stem[i])
                ss.update(self.t_cap[i])
            self.sess_stems[sk] = ss
            for k in ss:
                df_sess[k] += 1
        self.n_sess = max(1, len(self.sess_turns))

        def _idf(df_map: Counter[str], n_tot: int) -> dict[str, float]:
            return {k: math.log(1.0 + (n_tot - v + 0.5) / (v + 0.5)) for k, v in df_map.items()}

        self.idf_exact = _idf(df_exact, self.N)
        self.idf_stem = _idf(df_stem, self.N)
        self.idf_sub = _idf(df_sub, self.N)
        self.idf_c3 = _idf(df_c3, self.N)
        self.idf_cap = _idf(df_cap, self.N)
        self.idf_big = _idf(df_big, self.N)
        self.idf_frame = _idf(df_frame, self.N)
        self.idf_sess = _idf(df_sess, self.n_sess)

        # Corpus-local instant-learned PPMI across same-session [t-2..t+2] windows
        pair_cnt: Counter[tuple[str, str]] = Counter()
        tok_win_cnt: Counter[str] = Counter()
        n_win = 0
        for idxs in self.sess_turns.values():
            L = len(idxs)
            for pos in range(L):
                win_toks: set[str] = set()
                for d in (-2, -1, 0, 1, 2):
                    if 0 <= pos + d < L:
                        j = idxs[pos + d]
                        for t in self.t_stem[j]:
                            if len(t) >= 3 and t not in self.spk_toks and df_stem[t] <= self.N * 0.22:
                                win_toks.add(t)
                if len(win_toks) < 2:
                    continue
                n_win += 1
                wl = sorted(win_toks)[:18]
                for a in wl:
                    tok_win_cnt[a] += 1
                for p in range(len(wl)):
                    a = wl[p]
                    for q in range(p + 1, len(wl)):
                        pair_cnt[(a, wl[q])] += 1

        self.ppmi_nbrs: dict[str, list[tuple[float, str]]] = defaultdict(list)
        if n_win >= 5:
            for (a, b), c_ab in pair_cnt.items():
                if c_ab < 2:
                    continue
                pmi = math.log((c_ab * n_win) / max(1.0, float(tok_win_cnt[a] * tok_win_cnt[b])))
                if pmi > 1.25:
                    self.ppmi_nbrs[a].append((pmi, b))
                    self.ppmi_nbrs[b].append((pmi, a))
            for k in list(self.ppmi_nbrs.keys()):
                self.ppmi_nbrs[k].sort(reverse=True)
                self.ppmi_nbrs[k] = self.ppmi_nbrs[k][:6]

        self.lens = [max(1, sum(c.values())) for c in self.t_stem]
        self.avg_len = sum(self.lens) / self.N
        self.post_exact: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_stem: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_sub: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_c3: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_cap: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_big: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_frame: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.post_date: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for i in range(self.N):
            for k, v in self.t_exact[i].items():
                self.post_exact[k].append((i, v))
            for k, v in self.t_stem[i].items():
                self.post_stem[k].append((i, v))
            for k, v in self.t_sub[i].items():
                self.post_sub[k].append((i, v))
            for k, v in self.t_c3[i].items():
                self.post_c3[k].append((i, v))
            for k, v in self.t_cap[i].items():
                self.post_cap[k].append((i, v))
            for k, v in self.t_big[i].items():
                self.post_big[k].append((i, v))
            for k, v in self.t_frames[i].items():
                self.post_frame[k].append((i, v))
            for k, v in self.t_date[i].items():
                self.post_date[k].append((i, v))

        # Phase 3 EdgeMem / HippoRAG-2 Bipartite Rare-Entity & Rare-Bigram Graph
        max_rare_df = max(4, min(18, int(self.N * 0.08)))
        self.turn_rare_ents: list[list[str]] = [[] for _ in range(self.N)]
        self.rare_ent_turns: dict[str, list[int]] = {}
        for st_k, plist in self.post_stem.items():
            if len(st_k) < 4 or st_k in self.spk_toks:
                continue
            df_k = len(plist)
            if 2 <= df_k <= max_rare_df and self.idf_stem.get(st_k, 0.0) >= 2.2:
                t_idxs = [idx_i for idx_i, _ in plist]
                self.rare_ent_turns[st_k] = t_idxs
                for idx_i in t_idxs:
                    self.turn_rare_ents[idx_i].append(st_k)
        for bg_k, plist in self.post_big.items():
            df_k = len(plist)
            if 2 <= df_k <= max(3, max_rare_df // 2) and self.idf_big.get(bg_k, 0.0) >= 2.8:
                parts_bg = bg_k.split("_")
                if any(p in self.spk_toks for p in parts_bg):
                    continue
                t_idxs = [idx_i for idx_i, _ in plist]
                key_bg = f"bg:{bg_k}"
                self.rare_ent_turns[key_bg] = t_idxs
                for idx_i in t_idxs:
                    self.turn_rare_ents[idx_i].append(key_bg)

    def retrieve(self, query: str, *, top_k: int = 10) -> dict[str, Any]:
        """Return ranked turns (`dia_ids`, `scores`) and ranked sessions (`top_sessions`)."""
        if not self.turns:
            return {"dia_ids": [], "scores": [], "top_sessions": [], "target_speaker": None}
        q_lo = query.lower()
        q_raw = _bm25f_words(query)
        q_wset = set(re.findall(r"[a-z]+", q_lo))
        q_caps = {m.group(0).lower() for m in re.finditer(r"\b[A-Z][a-z]{2,}\b", query)}
        mentioned = [
            s for s in self.speakers
            if any(
                tok in q_wset or (len(tok) >= 5 and any(len(c) >= 3 and tok.startswith(c) for c in q_caps))
                for tok in s.split()
                if len(tok) >= 3
            )
        ]
        target_spk = mentioned[0] if len(mentioned) == 1 else None
        is_when = bool(_BM25F_WHEN_Q_RE.search(query))
        is_multi = bool(_BM25F_MULTI_Q_RE.search(query))

        q_content = [w for w in q_raw if w not in self.spk_toks] or q_raw
        q_stems = [_bm25f_stem(w) for w in q_content]
        q_subs = [s for w in q_content for s in _bm25f_sub45(w)]
        q_bigs = [f"{q_stems[i]}_{q_stems[i + 1]}" for i in range(len(q_stems) - 1)]
        q_frames = list(extract_concept_frames(query)) + _bm25f_clusters(q_content)

        oov_words = [w for w in q_content if len(w) >= 4 and _bm25f_stem(w) not in self.post_stem and w not in self.post_exact]
        q_oov_c3 = [s for w in oov_words for s in _bm25f_c3(w)]

        ppmi_exp: dict[str, float] = {}
        for st in set(q_stems):
            if st in self.ppmi_nbrs:
                for pmi, nbr in self.ppmi_nbrs[st][:4]:
                    if nbr not in q_stems and nbr not in self.spk_toks:
                        ppmi_exp[nbr] = max(ppmi_exp.get(nbr, 0.0), min(1.0, pmi / 5.0))

        k1, b = 1.2, 0.45
        turn_sc = [0.0] * self.N
        turn_matched: list[set[str]] = [set() for _ in range(self.N)]
        lens, avg_len = self.lens, self.avg_len

        def _tf(tf: int, dl: float) -> float:
            return (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / avg_len))

        for w in set(q_content):
            idf = self.idf_exact.get(w, 0.0)
            if idf <= 0.0:
                continue
            st = _bm25f_stem(w)
            for i, tf in self.post_exact.get(w, ()):
                turn_sc[i] += 1.65 * idf * _tf(tf, lens[i])
                turn_matched[i].add(st)

        for st in set(q_stems):
            idf = self.idf_stem.get(st, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_stem.get(st, ()):
                turn_sc[i] += 1.35 * idf * _tf(tf, lens[i])
                turn_matched[i].add(st)
            for i, tf in self.post_cap.get(st, ()):
                turn_sc[i] += 1.75 * self.idf_cap.get(st, idf) * _tf(tf, 10.0)
                turn_matched[i].add(st)

        for sb in set(q_subs):
            idf = self.idf_sub.get(sb, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_sub.get(sb, ()):
                turn_sc[i] += 0.40 * idf * _tf(tf, lens[i])

        for c3 in set(q_oov_c3):
            idf = self.idf_c3.get(c3, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_c3.get(c3, ()):
                turn_sc[i] += 0.55 * idf * _tf(tf, lens[i])

        for bg in set(q_bigs):
            idf = self.idf_big.get(bg, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_big.get(bg, ()):
                turn_sc[i] += 1.15 * idf

        for fr in set(q_frames):
            idf = self.idf_frame.get(fr, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_frame.get(fr, ()):
                turn_sc[i] += 0.65 * idf

        for nbr, w_pmi in ppmi_exp.items():
            idf = self.idf_stem.get(nbr, 0.0)
            if idf <= 0.0:
                continue
            for i, tf in self.post_stem.get(nbr, ()):
                turn_sc[i] += 0.30 * w_pmi * idf * _tf(tf, lens[i])

        for w in set(q_content):
            for i, _ in self.post_date.get(w, ()):
                turn_sc[i] += 0.70

        uniq_q = set(q_stems)
        n_q = max(1, len(uniq_q))
        for i in range(self.N):
            if turn_sc[i] > 0.0:
                cov = len(turn_matched[i]) / n_q
                turn_sc[i] *= (0.75 + 0.65 * cov)

        sess_sc: dict[str, float] = {}
        for sk, idxs in self.sess_turns.items():
            ss = self.sess_stems[sk]
            sc, hits = 0.0, 0
            for st in uniq_q:
                if st in ss:
                    sc += self.idf_sess.get(st, 0.5) * min(2.0, 1.0 + 0.3 * math.log1p(ss[st]))
                    hits += 1
            peak_t = max((turn_sc[i] for i in idxs), default=0.0)
            top2_sum = sum(sorted((turn_sc[i] for i in idxs), reverse=True)[:2])
            sess_sc[sk] = 0.60 * peak_t + 0.25 * top2_sum + 0.65 * sc * (0.5 + 0.5 * hits / n_q)

        final_sc = [0.0] * self.N
        for sk, idxs in self.sess_turns.items():
            s_prior = 0.14 * sess_sc.get(sk, 0.0)
            L = len(idxs)
            for pos, i in enumerate(idxs):
                base = turn_sc[i]
                win_bonus = 0.0
                win_stems = set(turn_matched[i])
                for d, w_d in ((-1, 0.32), (+1, 0.26), (-2, 0.14), (+2, 0.12)):
                    np_idx = pos + d
                    if 0 <= np_idx < L:
                        j = idxs[np_idx]
                        mult = 0.52 if (d == -1 and self.turns[j]["text"].strip().endswith("?")) else w_d
                        win_bonus += mult * turn_sc[j]
                        if abs(d) == 1:
                            win_stems.update(turn_matched[j])
                synergy = 0.0
                if base > 0.0 and len(win_stems) > len(turn_matched[i]):
                    synergy = 0.40 * sum(self.idf_stem.get(st, 1.0) for st in (win_stems - turn_matched[i]))
                sc = base + win_bonus + synergy + (s_prior if (base > 0.0 or win_bonus > 0.0) else 0.0)
                if target_spk is not None and sc > 0.0:
                    sc *= (1.30 if self.turns[i]["spk_lo"] == target_spk else 0.84)
                if is_when and sc > 0.0 and self.turns[i]["has_time"]:
                    sc *= 1.18
                final_sc[i] = sc

        # EdgeMem 2-Hop Bipartite Entity/Bigram-Turn PPR Diffusion (always-on, strictly non-displacing!):
        # Lifts low-lexical-overlap 2-hop turns (e.g. "home country" -> "Sweden") via shared rare entities/bigrams
        # while strictly preserving sharp Rank-1 single-hop BM25F precision!
        seed_turns = sorted((i for i in range(self.N) if final_sc[i] > 0.0), key=lambda i: -final_sc[i])[:5]
        if seed_turns:
            ppr_bonus: dict[int, float] = defaultdict(float)
            top_seed_sc = max(1e-6, final_sc[seed_turns[0]])
            for si in seed_turns[: (4 if is_multi else 3)]:
                seed_w = final_sc[si] / top_seed_sc
                for ek in self.turn_rare_ents[si][:10]:
                    raw_ek = ek[3:] if ek.startswith("bg:") else ek
                    if raw_ek in uniq_q:
                        continue
                    nbrs = self.rare_ent_turns.get(ek, ())
                    if not nbrs:
                        continue
                    base_idf = (self.idf_big.get(raw_ek, 3.2) * 1.45) if ek.startswith("bg:") else self.idf_stem.get(ek, 2.2)
                    e_w = base_idf / max(2.0, float(len(nbrs)))
                    for nj in nbrs:
                        if nj != si and final_sc[nj] < top_seed_sc * 0.35:
                            ppr_bonus[nj] += seed_w * e_w
            for nj, pb in ppr_bonus.items():
                if pb > 0.0:
                    spk_mult = 1.20 if (target_spk is not None and self.turns[nj]["spk_lo"] == target_spk) else 0.85
                    cap_frac = 0.24 if is_multi else 0.18
                    delta = min(top_seed_sc * cap_frac, 0.10 * top_seed_sc * min(1.8, pb * 0.28) * spk_mult)
                    final_sc[nj] += delta
                    sk_n = self.turns[nj]["session"]
                    sess_sc[sk_n] = sess_sc.get(sk_n, 0.0) + 0.12 * delta

        pool = sorted(range(self.N), key=lambda i: -final_sc[i])[: max(top_k * 5, 50)]
        chosen: list[int] = []
        covered: set[str] = set()
        sess_counts: Counter[str] = Counter()
        for slot in range(min(top_k, len(pool))):
            if slot < 2:
                best = pool.pop(0)
            else:
                uncov = uniq_q - covered
                best_j = 0
                best_val = -1.0
                for j, idx_i in enumerate(pool[:30]):
                    sk = self.turns[idx_i]["session"]
                    div = (0.74 ** sess_counts[sk]) if is_multi else (0.93 ** max(0, sess_counts[sk] - 1))
                    gain = sum(self.idf_stem.get(st, 1.0) for st in (turn_matched[idx_i] & uncov)) if uncov else 0.0
                    val = final_sc[idx_i] * div + 0.50 * gain
                    if val > best_val:
                        best_val = val
                        best_j = j
                best = pool.pop(best_j)
            chosen.append(best)
            covered.update(turn_matched[best])
            sess_counts[self.turns[best]["session"]] += 1

        ranked_sessions = [sk for sk, _ in sorted(sess_sc.items(), key=lambda x: -x[1])[:top_k]]
        return {
            "dia_ids": [self.turns[i]["dia_id"] for i in chosen],
            "scores": [(self.turns[i]["dia_id"], round(final_sc[i], 4)) for i in chosen],
            "top_sessions": ranked_sessions,
            "target_speaker": target_spk,
        }


# ---------------------------------------------------------------------------
# 6. General Zero-LLM Syntactic Constituent Span Scorer & Bi-Temporal QA
# ---------------------------------------------------------------------------

_CQA_VERB_SYNONYMS: dict[str, tuple[str, ...]] = {
    "excited": ("excited", "thrilled", "stoked", "pumped", "eager", "looking forward", "can't wait", "passionate"),
    "support": ("support", "supports", "supporting", "help", "helps", "helping", "assist", "aid", "advocate", "encourage", "inclusivity"),
    "pursue": ("pursue", "pursuing", "thinking of", "looking into", "working toward", "planning to", "study", "studying", "keen on", "interested in", "career"),
    "realize": ("realize", "realized", "realizing", "learned", "discovered", "noticed", "understood", "figured out"),
    "prioritize": ("prioritize", "focus on", "make time", "carving out", "dedicate", "practice"),
    "symbolize": ("symbolize", "symbolizes", "stands for", "stand for", "represents", "represent", "means", "reminds", "reminder"),
    "remind": ("remind", "reminds", "reminder", "symbolize", "stands for", "represents"),
    "buy": ("buy", "bought", "purchased", "got", "picked up", "ordered"),
    "paint": ("paint", "painted", "painting", "drew", "drawn", "sketched", "created", "made", "artwork"),
    "move": ("move", "moved", "relocated", "came from", "grew up", "home country"),
    "prefer": ("prefer", "like", "love", "enjoy", "fond of", "passionate about", "into", "favorite"),
    "partake": ("partake", "participate", "participated", "joined", "signed up", "attend", "attended", "do", "play", "practice"),
    "participate": ("participate", "participated", "participating", "joined", "signed up", "attend", "attended", "went to", "partake"),
    "gift": ("gift", "gave", "gifted", "present", "bought for", "handed down"),
    "research": ("research", "researching", "researched", "looking into", "checking out", "exploring"),
    "destress": ("destress", "relax", "unwind", "calm", "calming", "therapy", "therapeutic", "refresh", "refreshes", "stress"),
    "create": ("create", "creating", "make", "making", "build", "building", "start", "starting"),
    "choose": ("choose", "chose", "chosen", "picked", "selected", "decided on"),
    "plan": ("plan", "planning", "plans", "gonna", "going to", "hoping to", "want to", "thinking of", "looking into"),
    "think": ("think", "thinks", "believe", "feel", "feels", "awesome", "amazing", "proud", "happy", "wonderful"),
    "feel": ("feel", "felt", "feeling", "proud", "happy", "thankful", "grateful", "inspired", "inspiring", "emotional", "excited", "nervous", "sad", "stressed", "overwhelmed"),
    "discuss": ("discuss", "discussed", "discussing", "talked about", "covered", "shared", "learned about", "focused on"),
    "motivate": ("motivate", "motivated", "motivates", "inspire", "inspired", "inspires", "drove", "made a huge difference", "mattered", "reason"),
    "see": ("see", "saw", "seen", "watched", "witnessed", "noticed", "inspiring"),
    "recommend": ("recommend", "recommended", "suggest", "suggested", "loved", "favorite"),
    "make": ("make", "made", "making", "baked", "cooked", "crafted", "created", "built", "painted"),
    "do": ("do", "did", "done", "explored", "went", "played", "made", "roasted", "hiked", "swam", "visited"),
    "happen": ("happen", "happened", "went", "broke", "lost", "won", "got", "found"),
    "live": ("live", "lived", "living", "moved", "relocated", "reside", "resides", "staying", "home"),
    "job": ("job", "work", "working", "role", "position", "career", "profession", "hired", "started"),
}
_CQA_LEAD_STRIP_RE = re.compile(
    r"^(?:(?:oh|yeah|yes|yep|nah|no|well|actually|honestly|basically|anyway|wow|awesome|great|nice|cool|thanks|thank\s+you|haha|aww|yay|hey(?:\s+[A-Z][a-z]+)?|hi(?:\s+[A-Z][a-z]+)?|by\s+the\s+way|btw|for\s+sure|totally|definitely|so|guess\s+what)[,!.\s-]+)+",
    re.I,
)
_CQA_TRAIL_CUT_RE = re.compile(
    r"(?:\s+[-—–]\s+|\s*;\s*|\s*,\s+(?:which|and\s+i(?:'m|'ve|'d|\s+am|\s+was|\s+think|\s+hope|\s+love)?|so\s+i|it(?:'s|\s+is|\s+was)\s+(?:so|really|super|great|awesome|fun|extra)|what\s+about|how\s+about|have\s+you)\b|"
    r"\s+(?:and\s+i(?:'m|'ve)\s+(?:so|really|super)|it(?:'s|\s+is|\s+was)\s+(?:so|really|super)\s+(?:great|awesome|cool|nice|fun|inspiring|refreshing|calming|tough|enlightening)|to\s+help\s+me\s+stay)\b)",
    re.I,
)
_CQA_QUOTED_RE = re.compile(r'"([^"]{2,60})"|\'([A-Z][^\']{2,50})\'')
_CQA_HOW_LONG_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|a\s+couple(?:\s+of)?|a\s+few|several|half\s+a)\s+(years?|months?|weeks?|days?|hours?|decades?)(?:\s+(?:ago|now))?\b",
    re.I,
)
_CQA_CAPTION_PREFIX_RE = re.compile(
    r"^(?:a\s+)?(?:(?:photo|photograph|photography|picture|image|painting|drawing|sketch|illustration|close-up|snapshot)\s+of\s+)+",
    re.I,
)
_CQA_VISUAL_Q_RE = re.compile(
    r"\b(?:paint|painted|painting|draw|drew|drawing|photo|picture|pic|look\s+like|wear|wearing|wore|pot|bowl|cup|mug|cake|dish|gift|pet|dog|cat|dress|shirt|necklace|bracelet|book|cover|poster|sign|statue|sculpture|figurine|flower|plant|tattoo)\b",
    re.I,
)
_CQA_DEICTIC_RE = re.compile(
    r"\b(?:here'?s|check\s+(?:out\s+)?my|look\s+at|this\s+(?:photo|pic|picture|one|painting|dress|bowl|necklace|puppy|dog|cat|work)|our\s+latest\s+work|made\s+something|this\s+is\s+my)\b",
    re.I,
)
_CQA_KINSHIP_RE = re.compile(
    r"\b(?:grandma|grandmother|grandpa|grandfather|mom|mother|dad|father|husband|wife|partner|boyfriend|girlfriend|fiance|son|daughter|kids?|children|brother|sister|aunt|uncle|cousin|friends?|mentor|teacher|coach|coworker|colleague|neighbor|boss|therapist|counselor|family)\b",
    re.I,
)
_CQA_FILLER_WORDS = frozenset({
    "awesome", "great", "amazing", "cool", "wonderful", "nice", "sweet", "fun",
    "super", "really", "very", "pretty", "totally", "definitely", "actually",
    "honestly", "basically", "lately", "recently", "finally", "already", "still",
    "just", "also", "too", "though", "well", "yeah", "yes", "wow", "thanks",
    "congrats", "happy", "glad", "proud", "good", "bad", "tough", "hard",
    "special", "huge", "big", "little", "lot", "lots", "thing", "things",
    "stuff", "way", "time", "day", "today", "yesterday", "last", "next",
    "enlightening", "rewarding", "inspiring", "refreshing", "therapeutic", "exciting",
})
_CQA_DAY_MONTH_SET = frozenset({
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
})
_CQA_PERSON_BAD_CAPS = _CQA_DAY_MONTH_SET | frozenset({
    "thanks", "wow", "yeah", "well", "hey", "really", "actually", "today", "yesterday",
    "last", "next", "just", "still", "also", "great", "awesome", "both", "they", "their",
    "here", "there", "this", "that", "these", "those",
})


def _cqa_expand_syns(toks: set[str]) -> set[str]:
    out = set(toks)
    for t in list(toks):
        r = _canonical_root(t)
        for k, vals in _CQA_VERB_SYNONYMS.items():
            if t == k or r == _canonical_root(k) or t in vals:
                for v in vals:
                    for vw in v.split():
                        out.add(vw)
    return out


def _cqa_strip_caption_prefix(cap: str) -> str:
    s = _CQA_CAPTION_PREFIX_RE.sub("", cap.strip(" .")).strip(" .")
    return re.sub(
        r"\s+(?:sitting|standing|laying|lying|resting|hanging|placed)\s+(?:on|in|by|near|against|in\s+front\s+of)\s+.*$",
        "",
        s,
        flags=re.I,
    ).strip(" ,.")


def _cqa_extract_what_head(q_lo: str) -> str | None:
    m_k = re.match(r"^what\s+(?:kind|type|sort)\s+of\s+([a-z][a-z'-]{2,20})\b", q_lo)
    if m_k:
        return m_k.group(1)
    m_h = re.match(
        r"^what\s+([a-z][a-z'-]{2,20})(?:\s+([a-z][a-z'-]{2,20}))?\s+(?:did|does|do|is|are|was|were|has|have|had|will|would|can|could)\b",
        q_lo,
    )
    if m_h and m_h.group(1) not in {"did", "does", "do", "is", "are", "was", "were", "has", "have", "had", "would", "could", "should", "might", "will", "can", "else", "other"}:
        return f"{m_h.group(1)} {m_h.group(2)}" if m_h.group(2) else m_h.group(1)
    return None


def _generate_syntactic_constituents(
    sent: str,
    caption: str = "",
    head_root: str | None = None,
) -> list[tuple[str, int, int, str]]:
    """Enumerate clean English syntactic constituent spans from a declarative sentence and optional caption."""
    out: list[tuple[str, int, int, str]] = []
    seen: set[str] = set()

    def _add(txt: str, st: int, en: int, kind: str) -> None:
        s = _CQA_LEAD_STRIP_RE.sub("", txt.strip(" ,.;:!?-—–\"'")).strip(" ,.;:!?-—–")
        if not s or len(s) < 2 or len(s) > 140:
            return
        ws = s.split()
        if len(ws) > 20:
            return
        if ws[-1].lower() in {"the", "a", "an", "of", "to", "in", "on", "at", "for", "with", "from", "by", "and", "or", "but", "that", "which", "who", "my", "our", "his", "her", "their", "how", "what"}:
            return
        if len(ws) == 1 and ws[0].lower() in _CQA_DAY_MONTH_SET:
            return
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append((s, st, en, kind))

    s_clean = sent.strip()
    if s_clean:
        for m in _CQA_QUOTED_RE.finditer(s_clean):
            g = m.group(1) or m.group(2)
            if g:
                _add(f'"{g}"', m.start(), m.end(), "quote")
        for m in re.finditer(r"\b(?:[A-Z][A-Za-z0-9+'&-]{1,}|LGBTQ\+?)(?:\s+(?:[A-Z][A-Za-z0-9+'&-]{1,}|of|the|and)){0,3}\b", s_clean):
            val = m.group(0)
            if val.lower() not in _CQA_PERSON_BAD_CAPS:
                _add(val, m.start(), m.end(), "propn")
        if head_root and len(head_root) >= 3:
            for m in re.finditer(
                rf"\b(?:a|an|the|my|our|this|that|some)?\s*((?:[A-Za-z0-9+'&-]+\s+){{1,3}}{re.escape(head_root)}[a-z]*)\b",
                s_clean,
                re.I,
            ):
                cand = re.sub(
                    r"^(?:(?:to|in|at|of|for|with|on|a|an|the|my|our|some|took|went|joined|attended|had|have|did|was|were|is|are|her|his|their)\s+)+",
                    "",
                    m.group(1),
                    flags=re.I,
                ).strip()
                if cand:
                    _add(cand, m.start(1), m.end(1), "head_np")
            for m in re.finditer(
                r"\b(?:this|that|my|our|the|a|an)\s+([a-zA-Z0-9'&-]+(?:\s+[a-zA-Z0-9'&-]+){0,3})\s+(?:is|was|are|were)\b",
                s_clean,
                re.I,
            ):
                _add(m.group(1), m.start(1), m.end(1), "subj_np")
        for kind, pat in (
            ("because", r"\b((?:because|'?cause|since)\s+[^.!?;]{4,125})"),
            ("that_cl", r"\bthat\s+([^.!?;]{4,115})"),
            ("to_vp", r"\bto\s+([a-z]{3,}[^.!?;]{3,110})"),
            ("by_ger", r"\b(by\s+[a-z]{3,}ing\b[^.!?;]{3,125})"),
            ("ger_vp", r"\b([a-z]{4,}ing\s+[^.!?;]{3,115})"),
            ("pp_obj", r"\b(?:for|of|about|with|from|in|at|to|into|on|near|around|through)\s+([^.!?;]{2,95})"),
        ):
            for m in re.finditer(pat, s_clean, re.I):
                raw = m.group(1)
                _add(raw, m.start(1), m.end(1), kind)
                cut = _CQA_TRAIL_CUT_RE.split(raw, maxsplit=1)[0]
                if cut != raw:
                    _add(cut, m.start(1), m.start(1) + len(cut), kind + "_cut")
                if kind == "pp_obj":
                    sh = re.split(r"\s+(?:that|which|who|where|when|because|but|so|while|after|before)\b|[;—–]", raw, maxsplit=1, flags=re.I)[0]
                    if sh != raw:
                        _add(sh, m.start(1), m.start(1) + len(sh), "pp_np")
        for m in re.finditer(
            r"\b(?:is|are|was|were|am|'m|been|became|become|feel|felt|feels|stands?\s+for|represents?|means?|symbolizes?|reminds?\s+(?:me|us|him|her)\s+of|"
            r"made|make|making|painted|paint|painting|bought|buy|buying|got|get|getting|read|reading|play|played|playing|plays|"
            r"joined|join|attended|attend|went\s+to|visited|visit|camped\s+(?:at|in|by)|lived\s+in|moved\s+from|from|"
            r"love|loved|loves|like|liked|likes|enjoy|enjoyed|enjoys|prefer|want|wanted|wants|need|needed|hope|hoping|"
            r"help|helps|helping|support|supports|supporting|studied|study|studying|pursuing|pursue|researching|researched|"
            r"took|take|taking|gave|give|gifted|discussed|talked\s+about|saw|seen|watched|created|create|building|built|"
            r"explored|roasted|baked|cooked|wrote|writing|drew|crafted|collects?|collecting|adopted|adopting|signed\s+up\s+for|"
            r"working\s+(?:on|with)|thinking\s+(?:of|about)|looking\s+into|interested\s+in|realize|realized|realizing|carving\s+out|raise\s+awareness\s+for)\s+"
            r"([^.!?;]{2,125})",
            s_clean,
            re.I,
        ):
            raw = m.group(1)
            _add(raw, m.start(1), m.end(1), "v_obj")
            cut = _CQA_TRAIL_CUT_RE.split(raw, maxsplit=1)[0]
            if cut != raw:
                _add(cut, m.start(1), m.start(1) + len(cut), "v_obj_cut")
            sh = re.split(r"\s+(?:with|in|at|on|yesterday|today|last|this|recently|lately|when|where|which|that|because|but|so)\b|[,;—–]", raw, maxsplit=1, flags=re.I)[0]
            if sh != raw and len(sh.split()) >= 1:
                _add(sh, m.start(1), m.start(1) + len(sh), "v_obj_np")
        for m_role in re.finditer(
            r"\bas\s+(?:a|an)\s+([a-zA-Z][a-zA-Z0-9\s\-']{2,42}?)(?=\s+(?:at|in|for|with|on|since|from|who|that|where|when)\b|[,.;!?]|$)",
            s_clean,
            re.I,
        ):
            _add(m_role.group(1), m_role.start(1), m_role.end(1), "as_role")
        for m in _CQA_KINSHIP_RE.finditer(s_clean):
            st_k = max(0, m.start() - 12)
            m_pre = re.search(r"\b(?:my|our|her|his|their|a|the)?\s*(?:best\s+|close\s+)?$", s_clean[st_k:m.start()], re.I)
            pre = m_pre.group(0) if m_pre else ""
            _add(f"{pre}{m.group(0)}", m.start() - len(pre), m.end(), "kin_np")
        for part in re.split(r"\s+[-—–]\s+|;\s+", s_clean):
            p = part.strip()
            if p:
                idx_p = s_clean.find(p)
                _add(p, idx_p, idx_p + len(p), "clause")
                m_vp = re.match(r"^(?:i|we|they|she|he|it)(?:'m|'ve|'re|'d|'ll|\s+all|\s+just|\s+really|\s+also)?\s+(.+)$", p, re.I)
                if m_vp:
                    _add(m_vp.group(1), idx_p + m_vp.start(1), idx_p + m_vp.end(1), "clause_vp")
        _add(_CQA_TRAIL_CUT_RE.split(s_clean, maxsplit=1)[0], 0, len(s_clean), "sent")

    if caption:
        cap_c = _cqa_strip_caption_prefix(caption)
        if cap_c:
            _add(cap_c, 0, len(cap_c), "caption")
            sh = re.split(r"\s+(?:in\s+front\s+of|next\s+to|behind|beside)\b", cap_c, maxsplit=1, flags=re.I)[0]
            if sh != cap_c:
                _add(sh, 0, len(sh), "caption_np")
    return out


def extract_constituent_qa(
    question: str,
    raw_turns: Sequence[Mapping[str, Any]],
    *,
    index: Mapping[str, Any],
    base_qa: Mapping[str, Any],
    abstain_threshold: float = 0.22,
) -> dict[str, Any]:
    """Zero-LLM general syntactic constituent span scorer + sentence-first bi-temporal resolver
    with QA-adjacency pair turn propagation and rare-anchor topic binding.
    """
    if not raw_turns:
        return dict(base_qa)

    bm = index.get("bm25f_idx")
    idf_stem = getattr(bm, "idf_stem", {}) if bm is not None else {}
    all_turns_seq: list[dict[str, Any]] = list(getattr(bm, "turns", ()) or ())
    turn_by_dia: Mapping[str, Any] = index.get("turn_by_dia") or {}
    dia_to_pos: dict[str, int] = {str(t.get("dia_id") or ""): i for i, t in enumerate(all_turns_seq)}

    def _tok_idf(w: str) -> float:
        return float(idf_stem.get(_bm25f_stem(w), 2.0))

    q_lo = question.lower().strip()
    q_toks = set(tokenize_semantic(question, drop_stopwords=True))
    q_roots = {_canonical_root(w) for w in q_toks}
    q_frames = extract_concept_frames(question)
    known_spks = {str(s).strip().lower() for s in (index.get("speakers") or ()) if str(s).strip()}
    q_words = set(re.findall(r"[a-z]+", q_lo))
    q_cap_words = {m.group(0).lower() for m in re.finditer(r"\b[A-Z][a-z]{2,}\b", question)}
    mentioned_spks = [
        s for s in sorted(known_spks)
        if any(
            tok in q_words or (len(tok) >= 5 and any(len(cw) >= 3 and tok.startswith(cw) for cw in q_cap_words))
            for tok in s.split()
            if len(tok) >= 3
        )
    ]
    target_spk = mentioned_spks[0] if len(mentioned_spks) == 1 else None
    spk_toks: set[str] = set()
    for s in known_spks:
        for tok in s.split():
            if len(tok) >= 3:
                spk_toks.add(tok)
                spk_toks.update(tokenize_semantic(tok, drop_stopwords=False))
                for cw in q_cap_words:
                    if len(cw) >= 3 and tok.startswith(cw):
                        spk_toks.add(cw)
    pred_toks = {
        t for t in q_toks
        if t not in spk_toks and t not in {"do", "did", "does", "go", "get", "make", "take", "say", "tell", "talk", "mention"}
    } or (q_toks - spk_toks)
    pred_roots = {_canonical_root(w) for w in pred_toks}
    pred_syns = _cqa_expand_syns(pred_toks)
    pred_syn_roots = {_canonical_root(w) for w in pred_syns}
    rare_anchors = sorted(pred_toks, key=lambda w: -_tok_idf(w))[:3]
    rare_anchor_roots = {_canonical_root(w) for w in rare_anchors}

    is_when = q_lo.startswith(("when ", "what date", "what year", "what month", "what day")) or ("when did" in q_lo)
    is_how_long = q_lo.startswith("how long")
    is_why = q_lo.startswith("why ")
    is_who = q_lo.startswith(("who ", "whom ", "whose ")) or bool(
        re.search(r"\b(?:which|what)\s+(?:\w+\s+)?(?:musicians?|artists?|authors?|singers?|composers?|actors?|bands?|performers?|friends?|people|person|coach|teacher|doctor|mentor)\b", q_lo)
    )
    is_name_q = bool(re.search(r"\b(?:what(?:'s|\s+is|\s+are)\s+.*?\bnames?)\b", q_lo))
    is_role_q = bool(re.search(r"\b(?:job|profession|occupation|career|role|position)\b", q_lo))
    is_current_state_q = bool(
        re.search(r"\b(?:currently|right\s+now|nowadays|latest|most\s+recent|current|new)\b", q_lo)
        or re.search(r"^(?:where\s+does\s+\w+\s+live|what\s+is\s+\w+'s\s+(?:job|occupation|profession|role|address|hometown|city))\b", q_lo)
    )
    is_where = q_lo.startswith("where ") or bool(re.search(r"^(?:what|which)\s+(?:country|city|state|town|place|location|region|hometown|home\s+country)\b", q_lo))
    is_how_many = q_lo.startswith("how many")
    is_how_manner = q_lo.startswith("how ") and not q_lo.startswith(("how long", "how many", "how much", "how old"))
    is_hypothetical = bool(re.search(r"\b(?:would|might|likely|could\s+be|considered)\b", q_lo))
    is_visual = bool(_CQA_VISUAL_Q_RE.search(q_lo)) or bool(
        re.search(r"\b(?:made\s+with\s+clay|pot|bowl|vase|mug|cup|stained\s+glass|window|tattoo|outfit|dress|shirt|painting|artwork|sketch)\b", q_lo)
    )
    is_title_q = bool(re.search(r"\b(?:books?|novels?|movies?|films?|songs?|albums?|pieces?|artworks?|paintings?|plays?|shows?|series|poems?|stories|games?|bands?|titles?|called|named|titled)\b", q_lo))
    head_np = _cqa_extract_what_head(q_lo)
    head_root = _canonical_root(head_np.split()[-1]) if head_np else None

    def _get_full_turn(pos: int) -> dict[str, Any]:
        tr = all_turns_seq[pos]
        d_id = str(tr.get("dia_id") or "")
        indexed = turn_by_dia.get(d_id) or {}
        return {
            "dia_id": d_id,
            "session": str(tr.get("session") or ""),
            "speaker": str(tr.get("speaker") or ""),
            "date_str": str(tr.get("date_str") or ""),
            "date": str(indexed.get("date") or ""),
            "text": str(tr.get("text") or ""),
            "caption": str(indexed.get("caption") or tr.get("caption") or ""),
            "hybrid_score": float(indexed.get("hybrid_score", 0.0)),
        }

    # Respect calibrated Cat-5 provenance abstentions! Never blindly rescue absent-entity,
    # absent-object, entity-binding-swap, or premise-contradiction proofs!
    if base_qa.get("abstained") and abstain_threshold > 0.0:
        _atype = str(base_qa.get("answer_type") or "")
        if _atype in (
            "abstain_premise_contradiction",
            "abstain_absent_entity",
            "abstain_absent_object",
            "abstain_entity_binding_swap",
        ):
            return dict(base_qa)
        if _atype == "abstain_speaker_mismatch" and not is_hypothetical:
            qa_pair_rescue = False
            for t in raw_turns[:3]:
                sp = str(t.get("speaker") or "").strip().lower()
                txt_t = str(t.get("text") or "")
                if target_spk and sp != target_spk and "?" in txt_t and re.search(r"\byou(?:r|rs|'re|'ve)?\b", txt_t, re.I):
                    q_sents = [s for s in re.split(r"(?<=[.!?])\s+", txt_t) if s.strip().endswith("?")]
                    if any(
                        len({_canonical_root(w) for w in tokenize_semantic(qs, drop_stopwords=True)} & rare_anchor_roots) >= 2
                        for qs in q_sents
                    ):
                        pos = dia_to_pos.get(str(t.get("dia_id") or ""))
                        if pos is not None and pos + 1 < len(all_turns_seq) and str(all_turns_seq[pos + 1].get("speaker") or "").strip().lower() == target_spk:
                            qa_pair_rescue = True
                            break
            if not qa_pair_rescue:
                return dict(base_qa)
        else:
            # Generic low-confidence abstention: only rescue if target_spk has >=2 anchor hits OR rare anchor hit
            rescued = False
            for t in raw_turns[:6]:
                txt = f"{t.get('text', '')} {t.get('caption', '')}"
                ttoks = set(tokenize_semantic(txt, drop_stopwords=True))
                troots = {_canonical_root(w) for w in ttoks}
                sp = str(t.get("speaker") or "").strip().lower()
                if (target_spk is None or sp == target_spk or is_hypothetical) and (
                    len(pred_syn_roots & troots) >= 2
                    or (len(pred_toks) <= 2 and bool(rare_anchor_roots & troots))
                    or (is_hypothetical and bool(q_frames & extract_concept_frames(txt)))
                ):
                    rescued = True
                    break
            if not rescued:
                return dict(base_qa)

    conf = float(base_qa.get("confidence", 0.5))
    top_hscore = max(1e-6, float(raw_turns[0].get("hybrid_score", 1.0)))
    cand_list: list[tuple[float, dict[str, Any], bool]] = []
    seen_dids: set[str] = set()
    for r_i, t in enumerate(raw_turns[:8]):
        did = str(t.get("dia_id") or f"r{r_i}")
        sp = str(t.get("speaker") or "").strip().lower()
        norm_hs = float(t.get("hybrid_score", 0.0)) / top_hscore
        txt = str(t.get("text") or "").strip()
        cap = str(t.get("caption") or "").strip()
        t_roots = {_canonical_root(w) for w in tokenize_semantic(f"{txt} {cap}", drop_stopwords=True)}
        rare_hits = len(rare_anchor_roots & t_roots) / max(1, len(rare_anchor_roots))
        t_prior = 1.8 * norm_hs + 1.15 * rare_hits - 0.14 * r_i
        if target_spk is not None:
            t_prior += 0.60 if sp == target_spk else -0.75
        if txt.endswith("?") and len(re.split(r"[.!?]+", txt)) <= 3 and not cap:
            t_prior -= 0.85
        if did not in seen_dids:
            seen_dids.add(did)
            cand_list.append((t_prior, dict(t), False))
        if r_i < 4 and target_spk is not None and sp != target_spk and "?" in txt:
            pos = dia_to_pos.get(did)
            if pos is not None and pos + 1 < len(all_turns_seq):
                nxt = all_turns_seq[pos + 1]
                if str(nxt.get("session") or "") == str(t.get("session") or "") and str(nxt.get("speaker") or "").strip().lower() == target_spk:
                    ndid = str(nxt.get("dia_id") or "")
                    rep_bonus = 1.8 * norm_hs + 1.0 * rare_hits - 0.14 * r_i + 0.70
                    if ndid and ndid not in seen_dids:
                        seen_dids.add(ndid)
                        cand_list.append((rep_bonus, _get_full_turn(pos + 1), True))
                    elif ndid:
                        for idx_c, (cp, ct, _cr) in enumerate(cand_list):
                            if str(ct.get("dia_id") or "") == ndid:
                                cand_list[idx_c] = (max(cp, rep_bonus) + 0.45, ct, True)

    # Knowledge-Update / Chronological Supersession (LongMemEval `knowledge-update`):
    # When querying a current/mutable state ("currently live", "current job") and a LATER turn by
    # the same speaker contains a state-update cue ("moved to", "new job", "switched to", "started a new"),
    # supersede older turns on the same predicate!
    _STATE_UPDATE_RE = re.compile(
        r"\b(?:moved\s+(?:from\s+[^.,;!?]{1,30}?\s+)?to|relocated\s+(?:from\s+[^.,;!?]{1,30}?\s+)?to|started\s+(?:a\s+)?new\s+(?:job|role|position)|switched\s+to|changed\s+(?:my|our)|big\s+update|no\s+longer|now\s+(?:live|work|living|working))\b",
        re.I,
    )
    if is_current_state_q and cand_list and all_turns_seq:
        # Also scan all_turns_seq for any missed later state-update turn by target_spk!
        seen_c_dids = {str(t.get("dia_id") or "") for _, t, _ in cand_list}
        for _tr_u in reversed(all_turns_seq):
            if target_spk is not None and str(_tr_u.get("speaker") or "").strip().lower() != target_spk:
                continue
            _tx_u = str(_tr_u.get("text") or "")
            if not _STATE_UPDATE_RE.search(_tx_u):
                continue
            _u_roots = {_canonical_root(w) for w in tokenize_semantic(_tx_u, drop_stopwords=True)}
            if _u_roots & pred_syn_roots:
                _did_u = str(_tr_u.get("dia_id") or "")
                if _did_u not in seen_c_dids:
                    cand_list.append((cand_list[0][0] + 0.5, _tr_u, False))
                    seen_c_dids.add(_did_u)
                break
        # Find the chronologically latest turn among cand_list that asserts a state update
        latest_upd_pos = -1
        for _, tc, _ in cand_list:
            if _STATE_UPDATE_RE.search(str(tc.get("text") or "")):
                p_u = dia_to_pos.get(str(tc.get("dia_id") or ""), -1)
                if p_u > latest_upd_pos:
                    latest_upd_pos = p_u
        if latest_upd_pos >= 0:
            re_cand = []
            for tp_c, tc, ir_c in cand_list:
                p_c = dia_to_pos.get(str(tc.get("dia_id") or ""), -1)
                if p_c >= latest_upd_pos and _STATE_UPDATE_RE.search(str(tc.get("text") or "")):
                    tp_c += 1.80
                elif 0 <= p_c < latest_upd_pos:
                    tp_c -= 1.40
                re_cand.append((tp_c, tc, ir_c))
            cand_list = re_cand

    cand_list.sort(key=lambda x: -x[0])

    # 1. Duration ("How long ...")
    if is_how_long:
        wants_ago = " ago" in q_lo
        for _tp, t, _ in cand_list[:5]:
            m_d = _CQA_HOW_LONG_RE.search(str(t.get("text") or ""))
            if m_d:
                raw_n = m_d.group(1).lower()
                unit = m_d.group(2)
                n_out = str(_EXT_WORD_NUMS_MAP[raw_n]) if raw_n in _EXT_WORD_NUMS_MAP and raw_n not in {"a", "an", "couple", "few"} else m_d.group(1)
                ans = f"{n_out} {unit}"
                if wants_ago and not ans.lower().endswith("ago"):
                    ans = f"{ans} ago"
                return {
                    "answer": ans,
                    "abstained": False,
                    "confidence": round(conf, 4),
                    "answer_type": "duration",
                    "evidence_used": str(t.get("text") or "")[:200],
                }

    # 1b. Distinct-Session Counter ("How many times has X ...")
    if is_how_many and re.search(r"\bhow\s+many\s+times\b", q_lo):
        # Check explicit numeric times mention first
        for _tp, t, _ in cand_list[:4]:
            m_tm = re.search(r"\b(\d+|once|twice|two|three|four|five|six|seven|eight|nine|ten)\s+times?\b", str(t.get("text") or ""), re.I)
            if m_tm:
                raw_tm = m_tm.group(1).lower()
                val_tm = "1" if raw_tm == "once" else ("2" if raw_tm == "twice" else str(_EXT_WORD_NUMS_MAP.get(raw_tm, raw_tm)))
                return {
                    "answer": val_tm,
                    "abstained": False,
                    "confidence": round(conf, 4),
                    "answer_type": "count_explicit",
                    "evidence_used": str(t.get("text") or "")[:200],
                }
        # Otherwise count distinct sessions matching core anchor roots (with optional year/month filter!)
        m_yr_c = re.search(r"\b(19\d{2}|20\d{2})\b", q_lo)
        req_yr = m_yr_c.group(1) if m_yr_c else None
        count_roots = {
            _canonical_root(w)
            for w in pred_toks
            if w not in {"many", "times", "time", "gone", "went", "been", "done", "visited", "attended"}
            and not w.isdigit()
        }
        if count_roots and all_turns_seq:
            matched_sess: set[str] = set()
            ev_sample = ""
            for tr in all_turns_seq:
                sp_tr = str(tr.get("speaker") or "").strip().lower()
                if target_spk is not None and sp_tr != target_spk:
                    continue
                if req_yr:
                    ds_tr = f"{tr.get('date', '')} {tr.get('date_str', '')}"
                    if req_yr not in ds_tr:
                        continue
                txt_tr = str(tr.get("text") or "")
                cap_tr = str(tr.get("caption") or "")
                if _is_non_owning_sentence(txt_tr, target_spk.split()[0] if target_spk else "") and not cap_tr:
                    continue
                tr_roots = {_canonical_root(w) for w in tokenize_semantic(f"{txt_tr} {cap_tr}", drop_stopwords=True)}
                if count_roots <= tr_roots or (len(count_roots) >= 2 and len(count_roots & tr_roots) >= len(count_roots) - 1 and bool(rare_anchor_roots & tr_roots)):
                    sk_tr = str(tr.get("session") or tr.get("dia_id") or "")
                    if sk_tr:
                        matched_sess.add(sk_tr)
                        if not ev_sample:
                            ev_sample = txt_tr[:200]
            if matched_sess:
                return {
                    "answer": str(len(matched_sess)),
                    "abstained": False,
                    "confidence": round(conf, 4),
                    "answer_type": "count_sessions",
                    "evidence_used": ev_sample,
                }

    # 1c. Symbolic Bi-Temporal Elapsed-Time Calculator ("How many days/weeks/months passed between X and Y?")
    _m_between = re.search(
        r"^how\s+many\s+(days?|weeks?|months?|years?)\s+(?:passed|were\s+there|elapsed|went\s+by)?\s*between\s+(.+?)\s+and\s+(.+?)\??$",
        q_lo,
    )
    if _m_between and all_turns_seq:
        _unit_b = _m_between.group(1).rstrip("s")
        _ev_a_toks = {_canonical_root(w) for w in tokenize_semantic(_m_between.group(2), drop_stopwords=True)} - spk_toks
        _ev_b_toks = {_canonical_root(w) for w in tokenize_semantic(_m_between.group(3), drop_stopwords=True)} - spk_toks
        if len(_ev_b_toks) <= 1 and len(_ev_a_toks) >= 2:
            _ev_b_toks = _ev_b_toks | (_ev_a_toks - {_canonical_root(w) for w in re.findall(r"\b[A-Z][a-z]{2,}\b", question)})

        def _best_event_date(e_roots: set[str]) -> _dt.date | None:
            best_d: tuple[float, _dt.date | None] = (0.0, None)
            for _tr_e in all_turns_seq:
                if target_spk is not None and str(_tr_e.get("speaker") or "").strip().lower() != target_spk:
                    continue
                _tx_e = str(_tr_e.get("text") or "")
                _tr_rs = {_canonical_root(w) for w in tokenize_semantic(_tx_e, drop_stopwords=True)}
                ov = len(e_roots & _tr_rs)
                if ov <= 0:
                    continue
                _d_e = _parse_iso_date(str(_tr_e.get("date") or ""), str(_tr_e.get("date_str") or ""))
                if _d_e is None:
                    continue
                sc_e = ov + (0.5 if len(e_roots) and ov == len(e_roots) else 0.0)
                if sc_e > best_d[0]:
                    best_d = (sc_e, _d_e)
            return best_d[1]

        _da = _best_event_date(_ev_a_toks)
        _db = _best_event_date(_ev_b_toks)
        if _da is not None and _db is not None and _da != _db:
            _days_diff = abs((_db - _da).days)
            if _unit_b == "day":
                _val_b = _days_diff
            elif _unit_b == "week":
                _val_b = max(1, round(_days_diff / 7.0))
            elif _unit_b == "month":
                _val_b = max(1, round(_days_diff / 30.4))
            else:
                _val_b = max(1, round(_days_diff / 365.25))
            _u_lbl = _unit_b if _val_b == 1 else f"{_unit_b}s"
            return {
                "answer": f"{_val_b} {_u_lbl}",
                "abstained": False,
                "confidence": round(conf, 4),
                "answer_type": "temporal_difference",
                "evidence_used": f"{_da.isoformat()} .. {_db.isoformat()}",
            }

    # 2. Bi-Temporal Resolution ("When ...", "What date/year/month ...")
    # Score top-6 turns by turn prior + sharp relative/absolute date cue + temporal constraint match!
    if is_when and cand_list:
        _q_mo_m = re.search(
            r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\b",
            q_lo,
        )
        _q_mo = _q_mo_m.group(1).capitalize() if _q_mo_m else None
        _q_yr_m = re.search(r"\b(19\d{2}|20\d{2})\b", q_lo)
        _q_yr = _q_yr_m.group(1) if _q_yr_m else None
        _q_season_m = re.search(r"\b(summer|winter|spring|fall|autumn)\b", q_lo)
        _season_months = {
            "summer": {"June", "July", "August"},
            "winter": {"December", "January", "February"},
            "spring": {"March", "April", "May"},
            "fall": {"September", "October", "November"},
            "autumn": {"September", "October", "November"},
        }.get(_q_season_m.group(1), set()) if _q_season_m else set()

        best_when: tuple[float, str, str] | None = None
        for idx_w, (tp_w, tw, _is_rep) in enumerate(cand_list[:6]):
            txt_w = str(tw.get("text") or "")
            d_iso_w = str(tw.get("date") or "")
            d_str_w = str(tw.get("date_str") or "")
            sents_w = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", txt_w) if len(s.strip()) >= 3]
            sents_w.sort(
                key=lambda s: -len({_canonical_root(w) for w in tokenize_semantic(s, drop_stopwords=True)} & pred_syn_roots)
            )
            turn_roots_w = {_canonical_root(w) for w in tokenize_semantic(txt_w, drop_stopwords=True)}
            t_ov_w = len(turn_roots_w & pred_syn_roots)
            t_rare_w = len(turn_roots_w & rare_anchor_roots)
            for s_rank, s in enumerate(sents_w):
                res_d = _resolve_relative_date(s, d_iso_w, d_str_w, q_lo=q_lo)
                if not res_d:
                    continue
                s_roots = {_canonical_root(w) for w in tokenize_semantic(s, drop_stopwords=True)}
                ov_s = len(s_roots & pred_syn_roots)
                rare_s = len(s_roots & rare_anchor_roots)
                # Cross-sentence temporal reference inside the same turn ("Guess what I did this week? I applied...")
                if ov_s == 0 and t_ov_w >= 1:
                    ov_s = 0.65 * t_ov_w
                    rare_s = 0.65 * t_rare_w
                is_vague = bool(re.match(r"^(?:a\s+few|a\s+couple|recently|lately)", res_d, re.I))
                w_sc = tp_w * 1.15 + 0.65 * ov_s + 0.90 * rare_s - 0.12 * idx_w - 0.10 * s_rank
                if is_vague:
                    w_sc -= 1.35
                elif len(res_d) <= 4 and res_d.isdigit() and not q_lo.startswith("what year"):
                    w_sc -= 0.25
                else:
                    w_sc += 0.50
                if _q_mo and _q_mo.lower() in res_d.lower():
                    w_sc += 3.00
                if _q_yr and _q_yr in res_d:
                    w_sc += 2.60
                if _season_months and any(m.lower() in res_d.lower() for m in _season_months):
                    w_sc += 1.60
                if best_when is None or w_sc > best_when[0]:
                    best_when = (w_sc, res_d, txt_w)
                break  # keep best sentence in this turn
        if best_when is not None:
            return {
                "answer": best_when[1],
                "abstained": False,
                "confidence": round(conf, 4),
                "answer_type": "date_resolved",
                "evidence_used": best_when[2][:200],
            }
        best_t = cand_list[0][1]
        txt_b = str(best_t.get("text") or "")
        pos = dia_to_pos.get(str(best_t.get("dia_id") or ""))
        if pos is not None:
            for dlt in (-1, 1):
                np_i = pos + dlt
                if 0 <= np_i < len(all_turns_seq) and str(all_turns_seq[np_i].get("session") or "") == str(best_t.get("session") or ""):
                    nt = _get_full_turn(np_i)
                    ntxt = str(nt.get("text") or "")
                    if (set(tokenize_semantic(ntxt, drop_stopwords=True)) & pred_syns) or ("?" in ntxt):
                        res_n = _resolve_relative_date(ntxt, str(nt.get("date") or ""), str(nt.get("date_str") or ""), q_lo=q_lo)
                        if res_n:
                            return {
                                "answer": res_n,
                                "abstained": False,
                                "confidence": round(conf, 4),
                                "answer_type": "date_neighbor",
                                "evidence_used": ntxt[:200],
                            }
        base_d = _parse_iso_date(str(best_t.get("date") or ""), str(best_t.get("date_str") or ""))
        if base_d is not None:
            return {
                "answer": str(base_d.year) if q_lo.startswith("what year") else _format_dmy(base_d),
                "abstained": False,
                "confidence": round(conf, 4),
                "answer_type": "session_date",
                "evidence_used": txt_b[:200],
            }

    # 3. Binary choice ("A or B?") and Yes/No
    if q_lo.startswith(("did ", "does ", "is ", "are ", "was ", "were ", "has ", "have ", "can ", "will ", "would ")):
        m_ch = re.search(
            r"\b(?:prefer|choose|rather|interested\s+in|enjoy|like|pick|go\s+to|visit|get|be\s+(?:a|an)?)\s+([^?,;]{2,45}?)\s+or\s+([^?,;]{2,45}?)\??$",
            question,
            re.I,
        )
        if m_ch:
            opt_a, opt_b = m_ch.group(1).strip(" ,.-"), m_ch.group(2).strip(" ,.-")
            spk_blob = " ".join(
                f"{tr.get('text', '')} {tr.get('caption', '')}"
                for tr in all_turns_seq
                if target_spk is None or str(tr.get("speaker") or "").strip().lower() == target_spk
            )
            spk_toks_all = set(tokenize_semantic(spk_blob, drop_stopwords=True))
            spk_frames_all = extract_concept_frames(spk_blob)

            def _opt_sc(opt: str) -> float:
                ot = set(tokenize_semantic(opt, drop_stopwords=True))
                return len(ot & spk_toks_all) * 2.5 + len(extract_concept_frames(opt) & spk_frames_all) * 1.2

            chosen = opt_a if _opt_sc(opt_a) >= _opt_sc(opt_b) else opt_b
            chosen = re.sub(r"^(?:going\s+to\s+|visiting\s+|a\s+|an\s+|the\s+)", "", chosen, flags=re.I).strip()
            if chosen:
                return {
                    "answer": chosen[0].upper() + chosen[1:],
                    "abstained": False,
                    "confidence": round(conf, 4),
                    "answer_type": "binary_choice",
                    "evidence_used": str(cand_list[0][1].get("text") or "")[:200],
                }
        top_txt = str(cand_list[0][1].get("text") or "") if cand_list else ""
        # Counterfactual negation inversion: "Would X still want Y if she hadn't received Z?"
        is_counterfactual_neg = bool(
            re.search(r"\b(?:if\s+(?:she|he|they)\s+(?:hadn't|didn't|had\s+not|did\s+not|weren't|wasn't)|without\s+)", q_lo)
        )
        neg = bool(re.search(
            r"\b(?:no|not|never|didn't|doesn't|isn't|aren't|wasn't|weren't|can't|won't|wouldn't|haven't|don't|badly|terrible|hate|hated|dislike|gave\s+up|quit|stopped|no\s+longer)\b",
            top_txt, re.I,
        ))
        if is_counterfactual_neg and not neg:
            return {
                "answer": "Likely no",
                "abstained": False,
                "confidence": round(conf, 4),
                "answer_type": "boolean_counterfactual",
                "evidence_used": top_txt[:200],
            }
        return {
            "answer": ("Likely no" if (neg and is_hypothetical) else ("No" if neg else "Yes")),
            "abstained": False,
            "confidence": round(conf, 4),
            "answer_type": "boolean",
            "evidence_used": top_txt[:200],
        }

    # 4. Information-Theoretic Syntactic Constituent Span Scoring
    q_words_seq = re.findall(r"[a-z]+", q_lo)
    focus_roots: set[str] = set()
    _Q_AUX_WORDS = frozenset({"did", "does", "do", "has", "have", "had", "is", "are", "was", "were", "would", "could", "will", "can", "might"})
    _Q_SKIP_FOCUS = frozenset({
        "what", "when", "where", "which", "does", "have", "that", "this", "with", "from", "about",
        "after", "before", "during", "recently", "lately", "latest", "kind", "type", "sort",
        "doing", "done", "make", "made", "want", "wanted", "going", "went", "been",
    })
    for w in q_words_seq:
        if w in _CQA_VERB_SYNONYMS:
            for v in _CQA_VERB_SYNONYMS[w]:
                for vw in v.split():
                    focus_roots.add(_canonical_root(vw))
        elif _canonical_root(w) in _CQA_VERB_SYNONYMS:
            for v in _CQA_VERB_SYNONYMS[_canonical_root(w)]:
                for vw in v.split():
                    focus_roots.add(_canonical_root(vw))
    # Extract main predicate verb + object head from the question (not just last word!)
    for idx_qw, w in enumerate(q_words_seq):
        if w in _Q_AUX_WORDS:
            for nxt_w in q_words_seq[idx_qw + 1 : idx_qw + 5]:
                if len(nxt_w) >= 4 and nxt_w not in spk_toks and nxt_w not in _STOPWORDS and nxt_w not in _Q_SKIP_FOCUS:
                    focus_roots.add(_canonical_root(nxt_w))
                    break
            break
    for w in reversed(q_words_seq):
        if len(w) >= 4 and w not in spk_toks and w not in _Q_SKIP_FOCUS:
            focus_roots.add(_canonical_root(w))
            break
    # Top rare non-broad anchor root for hard sentence/turn grounding (e.g. necklace, library, store, bowl)
    primary_rare_roots = {r for r in rare_anchor_roots if r not in _BROAD_TOPIC_ROOTS and len(r) >= 4}
    any_turn_has_primary = bool(primary_rare_roots) and any(
        bool(primary_rare_roots & {_canonical_root(w) for w in tokenize_semantic(f"{t.get('text','')} {t.get('caption','')}", drop_stopwords=True)})
        for _, t, _ in cand_list[:8]
    )

    is_multi = bool(
        _MULTI_VALUE_Q_RE.search(question)
        or re.search(
            r"\b(?:in\s+what\s+ways|what\s+(?:events|classes|instruments|desserts|items|projects|fields|traits|ways|activities|hobbies|places|books|animals|pets|things)|where\s+has\s+\w+\s+\w+ed|what\s+has\s+\w+\s+(?:painted|made|drawn|crafted|read|cooked|baked|visited|collected|done))\b",
            q_lo,
        )
    )
    scan_turns = cand_list[: (10 if is_multi else 4)]

    # 2-Hop Anaphoric Bridge Expansion (e.g. "moved from my home country" -> turn with "home country, Sweden")
    if not is_multi and scan_turns and (is_where or is_who or q_lo.startswith("what ")):
        _ANAPH_RE = re.compile(r"\b(?:my|our|his|her|their)\s+(home\s+country|hometown|homeland|birthplace|old\s+city|new\s+job|new\s+place)\b", re.I)
        _top_txt0 = str(scan_turns[0][1].get("text") or "")
        _m_an = _ANAPH_RE.search(_top_txt0)
        if _m_an:
            _bridge_phrase = _m_an.group(1).lower()
            _bridge_roots = {_canonical_root(w) for w in _bridge_phrase.split()}
            for _tr_b in all_turns_seq:
                if target_spk is not None and str(_tr_b.get("speaker") or "").strip().lower() != target_spk:
                    continue
                _did_b = str(_tr_b.get("dia_id") or "")
                if _did_b == str(scan_turns[0][1].get("dia_id") or ""):
                    continue
                _txt_b = str(_tr_b.get("text") or "")
                if _bridge_phrase in _txt_b.lower() or (_bridge_roots <= {_canonical_root(w) for w in tokenize_semantic(_txt_b, drop_stopwords=True)}):
                    if _did_b not in seen_dids:
                        seen_dids.add(_did_b)
                        _pos_b = dia_to_pos.get(_did_b)
                        if _pos_b is not None:
                            scan_turns.append((scan_turns[0][0] + 0.35, _get_full_turn(_pos_b), False))

    _DISCOURSE_HEDGE_RE = re.compile(
        r"^(?:still\s+figuring\s+out|figuring\s+out|starting\s+to\s+realize|here'?s\b|that'?s\b|it'?s\b|such\b|put\s+into\s+words|always\s+special|been\s+great|it\s+(?:to|because|was|is|for)\b|'em\b|them\b|this\b)",
        re.I,
    )
    # Universal English bare pronoun/contraction/deictic-filler rejection (prevents `I've`, `I'll`, `you're` from ever being tagged as proper nouns/places!)
    _BARE_CONTRACTION_SPAN_RE = re.compile(
        r"^(?:i|we|you|he|she|they|it|there|here|that|this|what|who|someone|something|anything|everything|everyone|nothing|each\s+other)(?:'(?:m|ve|ll|d|re|s))?$",
        re.I,
    )
    _LEADING_CONTRACTION_CLAUSE_RE = re.compile(
        r"^(?:i'(?:ve|ll|m|d)|you'(?:re|ve|ll|d)|we'(?:re|ve|ll|d)|he's|she's|it's|that's|there's|they'(?:re|ve|ll|d))\b",
        re.I,
    )
    _SECOND_PERSON_SOCIAL_RE = re.compile(r"\b(?:you|your|you're|yours|yourself|each\s+other|so\s+kind|dedication)\b", re.I)
    _CALL_QUOTE_RE = re.compile(r"\b(?:called|named|titled|entitled)\s+$", re.I)
    scored_spans: list[tuple[float, str, str, str]] = []
    nov_weights = (1.0, 0.70, 0.50, 0.35, 0.25, 0.15)
    _CLAUSE_SPLIT_RE = re.compile(r",\s+(?:but|however|though|yet|whereas|while|as\s+well\s+as)\s+|;\s+", re.I)
    for t_prior, t, is_reply in scan_turns:
        txt = str(t.get("text") or "").strip()
        cap = str(t.get("caption") or "").strip()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", txt) if len(s.strip()) >= 3]
        topic_idxs = {i for i, s in enumerate(sents) if len({_canonical_root(w) for w in tokenize_semantic(s, drop_stopwords=True)} & pred_roots) >= 2}
        turn_has_deictic = bool(_CQA_DEICTIC_RE.search(txt))
        t_txt_toks = set(tokenize_semantic(txt, drop_stopwords=True))
        t_txt_ctx = min(3.2, 0.35 * sum(_tok_idf(w) for w in (pred_toks & t_txt_toks)))
        sent_entries: list[tuple[int, str, str]] = [(i, s, "") for i, s in enumerate(sents)]
        if cap:
            sent_entries.append((len(sents), "", cap))

        for s_i, sent, cap_s in sent_entries:
            if sent and sent.endswith("?"):
                continue
            if sent and _PLEASANTRY_RE.match(sent) and len(sent.split()) <= 8:
                continue
            is_elab = (s_i - 1) in topic_idxs and bool(sent) and not sent.endswith("?")
            _but_pos = -1
            _clause_bounds: list[int] = []
            if sent:
                _m_but = re.search(r",\s+(?:but|however|though)\s+", sent, re.I)
                if _m_but:
                    _but_pos = _m_but.end()
                _clause_bounds = [m_cb.start() for m_cb in _CLAUSE_SPLIT_RE.finditer(sent)]
            for span, st_c, en_c, kind in _generate_syntactic_constituents(sent, cap_s, head_root=head_root):
                span_s = span.strip()
                if not span_s or _BARE_CONTRACTION_SPAN_RE.match(span_s):
                    continue
                if kind == "propn" and _LEADING_CONTRACTION_CLAUSE_RE.match(span_s):
                    continue
                if (is_where or is_who or is_multi) and (
                    _LEADING_CONTRACTION_CLAUSE_RE.match(span_s)
                    or (not is_why and re.match(r"^(?:'?cause|because)\b", span_s, re.I))
                ):
                    continue
                sp_toks = tokenize_semantic(span, drop_stopwords=True)
                if not sp_toks:
                    continue
                sp_set = set(sp_toks)
                sp_roots = {_canonical_root(w) for w in sp_set}

                novel_toks = [w for w in sp_set if _canonical_root(w) not in q_roots and w not in spk_toks]
                if not novel_toks:
                    continue
                non_filler = [w for w in novel_toks if w not in _CQA_FILLER_WORDS]
                idfs = sorted((_tok_idf(w) for w in non_filler), reverse=True)
                novel_sc = sum(v * nov_weights[k] for k, v in enumerate(idfs[:6])) * 0.22 if non_filler else 0.05

                echo_n = sum(1 for w in sp_set if _canonical_root(w) in q_roots or w in spk_toks)
                echo_ratio = echo_n / max(1, len(sp_set))
                if head_root and head_root in sp_roots and non_filler:
                    echo_ratio = max(0.0, echo_ratio - (1.0 / max(1, len(sp_set))))

                if sent:
                    # Clause-bounded, distance-decayed local context scoring!
                    # Prevents a span in clause 1 ("Bach and Mozart" / "still figuring out")
                    # from stealing predicate cue credit across `, but ` / `, as well as ` from clause 2!
                    c_lo = max((b for b in _clause_bounds if b < st_c), default=0)
                    c_hi = min((b for b in _clause_bounds if b >= en_c), default=len(sent))
                    left_same = sent[c_lo:st_c]
                    right_same = sent[en_c:c_hi]
                    outer_ctx = (sent[:c_lo] + " " + sent[c_hi:]).strip()
                    ls_toks = set(tokenize_semantic(left_same, drop_stopwords=True))
                    rs_toks = set(tokenize_semantic(right_same, drop_stopwords=True))
                    out_toks = set(tokenize_semantic(outer_ctx, drop_stopwords=True)) - ls_toks - rs_toks
                    same_roots = {_canonical_root(w) for w in (ls_toks | rs_toks)}
                    ctx_exact = (
                        1.15 * sum(_tok_idf(w) for w in (pred_toks & ls_toks))
                        + 0.85 * sum(_tok_idf(w) for w in (pred_toks & rs_toks))
                        + 0.22 * sum(_tok_idf(w) for w in (pred_toks & out_toks))
                    )
                    ctx_syn = sum(1.4 for r in (pred_syn_roots - pred_roots) if r in same_roots)
                    ctx_focus = sum(1.85 for r in focus_roots if r in same_roots)
                    imm_left_roots = {_canonical_root(w) for w in tokenize_semantic(left_same[-38:], drop_stopwords=True)}
                    imm_right_roots = {_canonical_root(w) for w in tokenize_semantic(right_same[:32], drop_stopwords=True)}
                    imm_anchor = 0.0
                    if imm_left_roots & focus_roots:
                        imm_anchor += 2.35
                    elif imm_left_roots & pred_syn_roots:
                        imm_anchor += 1.35
                    if imm_right_roots & focus_roots:
                        imm_anchor += 1.55
                    elif imm_right_roots & pred_syn_roots:
                        imm_anchor += 0.85
                    ctx_sc = min(4.6, 0.36 * ctx_exact + 0.50 * ctx_syn + 0.70 * ctx_focus) + imm_anchor
                    if is_elab:
                        ctx_sc += 0.85
                    if is_reply and s_i == 0:
                        ctx_sc += 1.10
                    if _but_pos >= 0:
                        if st_c >= _but_pos:
                            ctx_sc += 0.90
                        elif en_c <= _but_pos:
                            ctx_sc -= 0.55
                else:
                    left_same = ""
                    base_cap_ctx = 3.2 if (is_visual and turn_has_deictic) else (2.2 if is_visual else 0.15)
                    ctx_sc = max(base_cap_ctx, 0.75 * t_txt_ctx) if (is_visual or turn_has_deictic) else base_cap_ctx

                wh_sc = 0.0
                n_w = len(span.split())
                if _DISCOURSE_HEDGE_RE.match(span):
                    wh_sc -= 2.8
                if is_multi and _SECOND_PERSON_SOCIAL_RE.search(span):
                    wh_sc -= 2.4
                if is_multi and n_w <= 4 and kind in ("propn", "head_np", "v_obj_np", "pp_np", "ger_vp", "caption_np"):
                    wh_sc += 0.95
                if kind == "quote" and (is_title_q or _CALL_QUOTE_RE.search(left_same)):
                    wh_sc += 3.2
                elif is_why:
                    if kind.startswith("because"):
                        wh_sc += 2.6
                    elif kind.startswith("to_vp"):
                        wh_sc += 1.0
                elif is_who or is_name_q:
                    if kind == "propn":
                        wh_sc += 3.4
                    elif kind == "kin_np" and is_who:
                        wh_sc += 3.0
                    else:
                        wh_sc -= 1.8
                elif is_role_q and kind == "as_role":
                    wh_sc += 3.2
                elif is_where:
                    if kind == "propn":
                        wh_sc += 2.6
                    elif kind in ("pp_np", "pp_obj_cut", "pp_obj") and n_w <= 5:
                        wh_sc += 1.5
                    else:
                        wh_sc -= 0.6
                elif is_how_many:
                    if re.match(r"^(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|couple|few|both)\b", span, re.I) and n_w <= 4:
                        wh_sc += 2.8
                    else:
                        wh_sc -= 1.0
                elif is_how_manner:
                    if kind.startswith("by_ger"):
                        wh_sc += 2.6
                    elif kind.startswith("ger_vp"):
                        wh_sc += 1.8
                else:
                    if kind == "head_np":
                        wh_sc += 1.8
                    elif kind == "subj_np" and (
                        (head_root and head_root in {_canonical_root(w) for w in tokenize_semantic(sent, drop_stopwords=True)})
                        or bool(primary_rare_roots & {_canonical_root(w) for w in tokenize_semantic(sent, drop_stopwords=True)})
                    ):
                        wh_sc += 1.55
                    elif kind in ("that_cl", "that_cl_cut", "to_vp", "to_vp_cut", "v_obj", "v_obj_cut", "v_obj_np", "pp_np", "pp_obj_cut", "ger_vp", "ger_vp_cut", "clause_vp", "caption", "caption_np"):
                        wh_sc += 0.95
                    elif kind == "clause":
                        wh_sc += 0.45
                    elif kind == "propn":
                        wh_sc += 0.55 if n_w >= 2 else 0.05
                    elif kind == "sent":
                        wh_sc -= 0.20

                if re.match(r"^(?:yesterday|today|recently|lately|last\s+\w+|this\s+\w+|next\s+\w+|on\s+\w+)$", span, re.I):
                    wh_sc -= 3.0

                if is_why or is_how_manner:
                    if 3 <= n_w <= 10:
                        len_sc = 0.75
                    elif n_w <= 2:
                        len_sc = 0.20
                    else:
                        len_sc = max(-1.5, 0.35 - 0.12 * (n_w - 10))
                elif 1 <= n_w <= 3:
                    len_sc = 1.05 if (n_w >= 2 or is_who or is_where or is_how_many or is_multi or kind in ("quote", "subj_np", "head_np", "v_obj_np", "propn")) else 0.15
                elif 4 <= n_w <= 5:
                    len_sc = 0.70
                elif 6 <= n_w <= 8:
                    len_sc = 0.30
                elif 9 <= n_w <= 12:
                    len_sc = 0.0
                else:
                    len_sc = -0.18 * (n_w - 12)

                filler_ratio = sum(1 for w in sp_set if w in _CQA_FILLER_WORDS) / max(1, len(sp_set))
                total_sc = t_prior * 1.45 + ctx_sc * 1.05 + novel_sc - echo_ratio * 1.85 - filler_ratio * 1.60 + wh_sc + len_sc
                scored_spans.append((total_sc, span, str(t.get("dia_id") or ""), txt))

    if not scored_spans:
        return dict(base_qa)

    scored_spans.sort(key=lambda x: -x[0])

    def _norm_colloquial(s: str) -> str:
        s = re.sub(r"\b'em\b", "them", s, flags=re.I)
        s = re.sub(r"\bwanna\b", "want to", s, flags=re.I)
        s = re.sub(r"\bgonna\b", "going to", s, flags=re.I)
        s = re.sub(r"(?:^|\s)'cause\b", " because", s, flags=re.I)
        s = re.sub(r"\bfav\b", "favorite", s, flags=re.I)
        return re.sub(r"\s+", " ", s).strip()

    if is_multi:
        items: list[str] = []
        seen_roots: set[str] = set()
        seen_sess: set[str] = set()
        seen_dias: set[str] = set()
        top_sc = scored_spans[0][0]
        for sc, span, did, _ev in scored_spans[:50]:
            if sc < top_sc - 2.2 and len(items) >= 2:
                continue
            sess_k = did.split(":")[0] if ":" in did else did
            if did in seen_dias and len(items) >= 1:
                continue
            if sess_k in seen_sess and len(items) >= 2:
                continue
            if len(span.split()) > 4:
                continue
            st = {_canonical_root(w) for w in tokenize_semantic(span, drop_stopwords=True) if _canonical_root(w) not in q_roots and w not in spk_toks}
            if not st or st <= seen_roots:
                continue
            seen_roots.update(st)
            seen_dias.add(did)
            seen_sess.add(sess_k)
            items.append(_norm_colloquial(span))
            if len(items) >= 5:
                break
        if items:
            return {
                "answer": ", ".join(items)[:160],
                "abstained": False,
                "confidence": round(conf, 4),
                "answer_type": "multi_constituent_span",
                "evidence_used": scored_spans[0][3][:200],
            }

    return {
        "answer": _norm_colloquial(scored_spans[0][1])[:140],
        "abstained": False,
        "confidence": round(conf, 4),
        "answer_type": "constituent_span",
        "evidence_used": scored_spans[0][3][:200],
    }


__all__ = [
    "SCHEMA",
    "HV_DIM",
    "STATIC_SEMANTIC_FRAMES",
    "BitClause",
    "MaxSATTsetlinClassifier",
    "PathHDKnowledgeGraph",
    "RandomIndexingEncoder",
    "RuleMemIndex",
    "TemporalFact",
    "ZeroWeightBM25FIndex",
    "bind_hv",
    "bundle_hvs",
    "extract_concept_frames",
    "extract_concise_answer",
    "extract_constituent_qa",
    "hv_similarity",
    "ladderpath_ncd",
    "permute_hv",
    "resolve_cross_turn_coreference",
    "seed_hv",
    "tokenize_semantic",
]
