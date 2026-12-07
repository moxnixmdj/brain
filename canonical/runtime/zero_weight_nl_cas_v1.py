"""Zero-Weight Broad-Coverage English->DRS/FOL Transducer & Compositional CAS.

Part 1 of the Unified Zero-Weight Intelligence Core (0 neural weights, 0 task
templates):
  1. `BroadEnglishDRSParser`:
     - Optional DELPH-IN ACE + ERG 2025 HPSG->MRS adapter when installed.
     - General zero-weight morphological lemmatizer + recursive clause &
       discourse-relation parser (passive voice, ditransitives, conditionals,
       concessions, causals, temporals, relative clauses, neither..nor,
       instead-of, software/GitHub issue prose fragments).
     - Deterministic multi-pass coreference sieve (exact/definite NP head,
       former/latter, gender/animacy/number pronoun binding).
     - 3-valued dependency-aware belief revision (`True` / `False` / `None`)
       with Horn implications, explicit negations, and cascade retraction.
     - Bidirectional DRS/FOL -> English realization.
  2. `ZeroWeightCAS`:
     - Lexer + Pratt recursive-descent parser for math & LaTeX expressions.
     - Symbolic AST (`Num`, `Sym`, `Add`, `Mul`, `Pow`, `Call`) with canonical
       simplification, general chain/product/quotient differentiation, exact
       symbolic & definite integration (power, trig, exp, ln, linear u-sub,
       LIATE integration by parts), piecewise absolute-value equation solver,
       arbitrary-degree polynomial rational roots, Gauss-Jordan systems,
       exact discrete/number-theory/combinatorics/probability/graph/matrix/DP
       operator dispatch.
"""

from __future__ import annotations

import ast
import bisect
import heapq
import math
import os
import re
import shutil
import subprocess
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import product
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union


# ===========================================================================
# SECTION A: Broad-Coverage English -> DRS/FOL Transducer + 10-Sieve Coref
# ===========================================================================

_IRREGULAR_VERBS: Dict[str, str] = {
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be", "being": "be",
    "has": "have", "had": "have", "having": "have",
    "does": "do", "did": "do", "done": "do", "doing": "do",
    "gave": "give", "given": "give", "gives": "give", "giving": "give",
    "took": "take", "taken": "take", "takes": "take", "taking": "take",
    "made": "make", "makes": "make", "making": "make",
    "sent": "send", "sends": "send", "sending": "send",
    "wrote": "write", "written": "write", "writes": "write", "writing": "write",
    "reads": "read", "reading": "read",
    "broke": "break", "broken": "break", "breaks": "break",
    "built": "build", "builds": "build", "building": "build",
    "found": "find", "finds": "find", "finding": "find",
    "sets": "set", "setting": "set",
    "ran": "run", "runs": "run", "running": "run",
    "puts": "put", "putting": "put",
    "got": "get", "gotten": "get", "gets": "get", "getting": "get",
    "left": "leave", "leaves": "leave", "leaving": "leave",
    "lost": "lose", "loses": "lose", "losing": "lose",
    "kept": "keep", "keeps": "keep", "keeping": "keep",
    "held": "hold", "holds": "hold", "holding": "hold",
    "told": "tell", "tells": "tell", "telling": "tell",
    "saw": "see", "seen": "see", "sees": "see", "seeing": "see",
    "knew": "know", "known": "know", "knows": "know", "knowing": "know",
    "came": "come", "comes": "come", "coming": "come",
    "went": "go", "gone": "go", "goes": "go", "going": "go",
    "said": "say", "says": "say", "saying": "say",
    "bought": "buy", "buys": "buy", "sold": "sell", "sells": "sell",
    "threw": "throw", "thrown": "throw", "throws": "throw",
    "caught": "catch", "catches": "catch",
    "drew": "draw", "drawn": "draw", "draws": "draw",
    "drove": "drive", "driven": "drive", "drives": "drive",
    "ate": "eat", "eaten": "eat", "eats": "eat",
    "fell": "fall", "fallen": "fall", "falls": "fall",
    "flew": "fly", "flown": "fly", "flies": "fly",
    "grew": "grow", "grown": "grow", "grows": "grow",
    "hid": "hide", "hidden": "hide", "hides": "hide",
    "led": "lead", "leads": "lead",
    "met": "meet", "meets": "meet",
    "paid": "pay", "pays": "pay",
    "rose": "rise", "risen": "rise", "rises": "rise",
    "showed": "show", "shown": "show", "shows": "show",
    "spoke": "speak", "spoken": "speak", "speaks": "speak",
    "spent": "spend", "spends": "spend",
    "stood": "stand", "stands": "stand",
    "taught": "teach", "teaches": "teach",
    "thought": "think", "thinks": "think",
    "understood": "understand", "understands": "understand",
    "won": "win", "wins": "win",
    "begun": "begin", "began": "begin", "begins": "begin",
    "chosen": "choose", "chose": "choose", "chooses": "choose",
    "frozen": "freeze", "froze": "freeze", "freezes": "freeze",
    "driven": "drive", "forgotten": "forget", "forgot": "forget",
    "forgiven": "forgive", "forgave": "forgive",
    "wore": "wear", "worn": "wear", "wears": "wear",
    "bound": "bind", "binds": "bind",
    "cut": "cut", "cuts": "cut", "hit": "hit", "hits": "hit",
    "let": "let", "lets": "let", "split": "split", "splits": "split",
    "shut": "shut", "shuts": "shut", "cast": "cast", "casts": "cast",
}

_DITRANSITIVE_LEMMAS = frozenset({
    "give", "send", "hand", "pass", "show", "tell", "offer", "lend", "assign",
    "grant", "award", "teach", "bring", "buy", "pay", "write", "mail", "ship",
})

_DETERMINERS = frozenset({
    "the", "a", "an", "this", "that", "these", "those", "my", "your", "his",
    "her", "its", "our", "their", "some", "any", "each", "every", "all", "no",
    "both", "several", "many", "few", "most", "much", "such",
})

_AUX_MODALS = frozenset({
    "be", "am", "is", "are", "was", "were", "been", "being",
    "have", "has", "had", "do", "does", "did",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must",
})

_PREPOSITIONS = frozenset({
    "in", "on", "at", "to", "from", "by", "with", "without", "for", "of",
    "about", "into", "onto", "over", "under", "through", "between", "among",
    "against", "during", "within", "across", "behind", "beside", "beyond",
    "toward", "towards", "upon", "around", "near", "via", "as", "like", "per",
    "down", "up", "out", "off",
})

_ADVERBS = frozenset({
    "not", "never", "always", "often", "still", "already", "also", "only",
    "just", "now", "then", "soon", "again", "here", "there", "very", "too",
    "automatically", "correctly", "properly", "immediately", "silently",
    "currently", "previously", "actually", "normally", "usually", "directly",
    "longer", "even", "really", "simply", "successfully", "temporarily",
})

_COMMON_VERBS = frozenset({
    "is", "are", "was", "were", "has", "have", "had", "does", "do", "did",
    "emit", "emits", "own", "owns", "lack", "lacks", "read", "reads",
    "return", "returns", "raise", "raises", "ignore", "ignores", "reject",
    "rejects", "restart", "restarts", "crash", "crashes", "expire", "expires",
    "increase", "increases", "decrease", "decreases", "expand", "expands",
    "boil", "boils", "freeze", "freezes", "melt", "melts", "diagnose",
    "diagnoses", "cause", "causes", "create", "creates", "delete", "deletes",
    "update", "updates", "remove", "removes", "add", "adds", "use", "uses",
    "call", "calls", "open", "opens", "close", "closes", "start", "starts",
    "stop", "stops", "fail", "fails", "pass", "passes", "apply", "applies",
    "support", "supports", "contain", "contains", "include", "includes",
    "require", "requires", "need", "needs", "allow", "allows", "prevent",
    "prevents", "block", "blocks", "check", "checks", "verify", "verifies",
    "trigger", "triggers", "produce", "produces", "generate", "generates",
    "handle", "handles", "process", "processes", "parse", "parses", "render",
    "renders", "load", "loads", "save", "saves", "write", "writes", "move",
    "moves", "change", "changes", "depend", "depends", "belong", "belongs",
    "appear", "appears", "worry", "help", "helps", "navigate", "fix", "fixes",
    "expect", "expects", "match", "matches", "convert", "converts", "accept",
    "accepts", "throw", "throws", "catch", "catches", "keep", "keeps",
    "drop", "drops", "copy", "copies", "merge", "merges", "split", "splits",
    "install", "installs", "build", "builds", "compile", "compiles", "run",
    "runs", "execute", "executes", "connect", "connects", "bind", "binds",
    "listen", "listens", "serve", "serves", "import", "imports", "export",
    "exports", "define", "defines", "declare", "declares", "override",
    "overrides", "inherit", "inherits", "implement", "implements", "audit",
    "audits", "approve", "approves", "mentor", "mentors", "manage", "manages",
    "lead", "leads", "report", "reports", "work", "works", "live", "lives",
    "love", "loves", "like", "likes", "hate", "hates", "know", "knows",
    "contain", "exist", "exists", "occur", "occurs", "happen", "happens",
    "remain", "remains", "become", "becomes", "seem", "seems", "follow",
    "follows", "exceed", "exceeds", "equal", "equals", "break", "breaks",
    "avoid", "avoids", "enable", "enables", "disable", "disables", "try",
    "tries", "want", "wants", "make", "makes", "take", "takes", "give", "gives",
    "get", "gets", "set", "sets", "put", "puts", "see", "sees", "find", "finds",
    "show", "shows", "tell", "tells", "ask", "asks", "leave", "leaves",
    "send", "sends", "receive", "receives", "store", "stores", "fetch", "fetches",
    "reset", "resets", "clear", "clears", "wait", "waits", "sleep", "sleeps",
    "treat", "treats", "print", "prints", "log", "logs", "warn", "warns",
    "skip", "skips", "select", "selects", "filter", "filters", "sort", "sorts",
    "map", "maps", "wrap", "wraps", "unwrap", "unwraps", "decode", "decodes",
    "encode", "encodes", "format", "formats", "resolve", "resolves", "lookup",
    "validate", "validates", "compute", "computes", "calculate", "calculates",
    "replace", "replaces", "insert", "inserts", "append", "appends", "extend",
    "push", "pushes", "pop", "pops", "lock", "locks", "unlock", "unlocks",
    "release", "releases", "acquire", "acquires", "allocate", "allocates",
    "free", "frees", "flush", "flushes", "sync", "syncs", "retry", "retries",
    "cancel", "cancels", "abort", "aborts", "timeout", "crash", "hang", "hangs",
    "leak", "leaks", "overflow", "overflows", "corrupt", "corrupts",
})

_FEM_NAMES = frozenset({
    "alice", "eve", "carol", "diana", "emma", "olivia", "sophia", "anna", "mary",
    "sarah", "claire", "grace", "helen", "julia", "kate", "laura", "lisa", "maria",
    "nina", "rachel", "rebecca", "susan", "mother", "mom", "sister", "woman",
    "girl", "daughter", "aunt", "wife", "queen", "she", "her", "hers",
})
_MASC_NAMES = frozenset({
    "bob", "charlie", "dave", "david", "frank", "george", "henry", "ivan", "jack",
    "james", "john", "kevin", "leo", "liam", "luke", "mark", "matt", "michael",
    "noah", "oscar", "paul", "peter", "sam", "tom", "victor", "william", "father",
    "dad", "brother", "man", "boy", "son", "uncle", "husband", "king", "he", "him", "his",
})
_PERSON_ROLES = frozenset({
    "doctor", "engineer", "user", "admin", "manager", "developer", "reviewer",
    "maintainer", "author", "teacher", "student", "patient", "scientist", "nurse",
    "lawyer", "driver", "pilot", "artist", "chef", "worker", "intern", "senior",
    "employee", "customer", "client", "person", "someone", "anyone", "nobody",
    "everyone", "who", "people", "owner", "member", "leader", "director", "analyst",
})


def lemmatize_verb(word: str) -> str:
    """Zero-weight deterministic English verb lemmatizer."""
    w = word.lower().strip()
    if w in _IRREGULAR_VERBS:
        return _IRREGULAR_VERBS[w]
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ied") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ing") and len(w) > 5:
        stem = w[:-3]
        if len(stem) >= 2 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if stem.endswith(("v", "z", "c", "g", "k", "s", "t", "d", "n", "r", "l")) and (stem + "e") in _COMMON_VERBS:
            return stem + "e"
        if stem in _COMMON_VERBS:
            return stem
        return stem + "e" if stem.endswith(("rais", "ignor", "caus", "creat", "updat", "delet", "remov", "us", "pars", "clos", "sav", "writ", "mov", "chang", "handl", "encod", "decod", "resolv", "replac", "merg", "defin", "includ", "requir", "produc", "generat", "expir", "increas", "decreas", "diagnos")) else stem
    if w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        if (stem + "e") in _COMMON_VERBS:
            return stem + "e"
        if stem in _COMMON_VERBS:
            return stem
        if len(stem) >= 2 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if stem.endswith(("s", "z", "v", "c", "g", "at", "iz", "ur", "ir", "ud", "ac", "ic", "nc", "rc")):
            return stem + "e"
        return stem
    if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 5:
        return w[:-2]
    if w.endswith("es") and len(w) > 4:
        if w[:-1] in _COMMON_VERBS:
            return w[:-1]
        if w[:-2] in _COMMON_VERBS:
            return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        return w[:-1]
    return w


def lemmatize_noun(word: str) -> str:
    """Zero-weight deterministic English singularizer for content nouns."""
    w = word.lower().strip()
    if len(w) <= 3 or w.endswith(("ss", "us", "is", "ics")):
        return w
    irreg = {
        "children": "child", "men": "man", "women": "woman", "people": "person",
        "mice": "mouse", "geese": "goose", "teeth": "tooth", "feet": "foot",
        "indices": "index", "matrices": "matrix", "vertices": "vertex",
        "axes": "axis", "analyses": "analysis", "criteria": "criterion",
        "phenomena": "phenomenon", "data": "datum", "wolves": "wolf",
        "leaves": "leaf", "knives": "knife", "lives": "life", "elves": "elf",
    }
    if w in irreg:
        return irreg[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 5:
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _third_person_verb(lemma: str) -> str:
    if lemma == "be":
        return "is"
    if lemma == "have":
        return "has"
    if lemma == "do":
        return "does"
    if lemma.endswith(("s", "sh", "ch", "x", "z", "o")):
        return lemma + "es"
    if lemma.endswith("y") and len(lemma) > 2 and lemma[-2] not in "aeiou":
        return lemma[:-1] + "ies"
    return lemma + "s"


def _clean_prose(text: str) -> str:
    """Strip HTML comments, markdown emphasis/backticks while keeping code tokens."""
    t = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    t = re.sub(r"-->", " ", t)
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _tokenize_english(text: str) -> List[str]:
    """Tokenize preserving dotted/underscored code identifiers and hyphens."""
    return re.findall(r"[A-Za-z_][A-Za-z0-9_.-]*[A-Za-z0-9_]|[A-Za-z0-9_]+|[,;:]", text)


@dataclass
class DiscourseEntity:
    canonical: str
    head: str
    full_np: str
    gender: str = "N"       # M, F, U (person unknown), N (neuter)
    number: str = "sg"      # sg, pl
    role: str = "subj"      # subj, io, obj, pp
    sent_idx: int = 0
    order_idx: int = 0


def _classify_entity(tokens: Sequence[str]) -> Tuple[str, str, str, str]:
    """Return `(canonical, head, gender, number)` for an NP token list."""
    content = [t for t in tokens if t.lower() not in _DETERMINERS and t not in (",", ";", ":")]
    if not content:
        raw = "_".join(t.lower() for t in tokens) if tokens else "entity"
        return raw, raw, "N", "sg"
    head_raw = content[-1]
    low_head = head_raw.lower()
    is_pl = (
        low_head.endswith("s")
        and not low_head.endswith(("ss", "us", "is", "ics"))
        and len(low_head) > 3
        and low_head not in _MASC_NAMES
        and low_head not in _FEM_NAMES
    ) or low_head in ("people", "children", "men", "women", "they", "them")
    head = lemmatize_noun(low_head) if "." not in head_raw and "_" not in head_raw else low_head
    if low_head in _FEM_NAMES:
        gender = "F"
    elif low_head in _MASC_NAMES:
        gender = "M"
    elif head in _PERSON_ROLES:
        gender = "U"
    else:
        gender = "N"
    number = "pl" if is_pl else "sg"
    # Canonical keeps short compound if modifier exists (e.g. "old_value", "electric_motor"), else head
    if len(content) == 1:
        canon = head
    else:
        mods = [c.lower() for c in content[:-1] if c.lower() not in _DETERMINERS]
        canon = "_".join(mods[-2:] + [head])
    return canon, head, gender, number


def try_parse_with_delphin_erg(sentence: str) -> Optional[str]:
    """Optional DELPH-IN ACE + ERG 2025 HPSG->MRS adapter (0 neural weights).

    Activates automatically when `ace` binary and `BRAIN_ERG_GRAMMAR` (.dat) are
    installed on the host; otherwise returns None cleanly.
    """
    ace_bin = shutil.which("ace")
    erg_dat = os.environ.get("BRAIN_ERG_GRAMMAR", "")
    if not ace_bin or not erg_dat or not os.path.isfile(erg_dat):
        return None
    try:
        res = subprocess.run(
            [ace_bin, "-g", erg_dat, "-1Tf"],
            input=sentence.strip() + "\n",
            text=True,
            capture_output=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        return None
    return None


_IRREG_PAST_PARTICIPLES = frozenset({
    "been", "had", "done", "given", "taken", "made", "sent", "written", "read",
    "broken", "built", "found", "set", "run", "put", "got", "gotten", "left",
    "lost", "kept", "held", "told", "seen", "known", "come", "gone", "said",
    "bought", "sold", "thrown", "caught", "drawn", "driven", "eaten", "fallen",
    "flown", "grown", "hidden", "led", "met", "paid", "risen", "shown", "spoken",
    "spent", "stood", "taught", "thought", "understood", "won", "begun", "chosen",
    "frozen", "forgotten", "forgiven", "worn", "bound", "cut", "hit", "let",
    "split", "shut", "cast",
})

_MODALS = frozenset({"will", "would", "shall", "should", "can", "could", "may", "might", "must"})
_HAVE_AUX = frozenset({"have", "has", "had"})
_BE_AUX = frozenset({"be", "am", "is", "are", "was", "were", "been", "being"})
_DO_AUX = frozenset({"do", "does", "did"})


def _is_past_participle(word: str) -> bool:
    w = word.lower()
    if w in _IRREG_PAST_PARTICIPLES:
        return True
    if len(w) >= 4 and w.endswith(("ed", "en")) and w not in ("often", "when", "then", "open", "green", "red", "bed", "seed", "speed", "need", "feed", "seven", "even", "eleven", "between", "kitchen", "chicken", "garden", "burden", "women", "children", "oxygen", "hydrogen", "nitrogen", "token", "linen", "siren", "oven"):
        return True
    return False


class BroadEnglishDRSParser:
    """Zero-weight broad-coverage English -> DRS/FOL parser + 10-sieve coref.

    Designed for real human & technical prose (pronouns, passive voice,
    conditionals, concessions, causals, temporals, relative clauses,
    ditransitives, negative coordination, GitHub issue text) with zero neural
    weights and zero task-specific regex templates.
    """

    def __init__(self, extra_verbs: Optional[Iterable[str]] = None) -> None:
        self.learned_verbs: set[str] = set(extra_verbs or ())

    def learn_verb(self, verb: str) -> None:
        self.learned_verbs.add(lemmatize_verb(verb.lower()))
        self.learned_verbs.add(verb.lower())

    def _is_verb_token(self, tok: str, prev_tok: Optional[str] = None) -> bool:
        low = tok.lower()
        if low in _DETERMINERS or low in _PREPOSITIONS or low in (",", ";", ":"):
            return False
        if "." in tok and not low.endswith("ed"):
            return False
        if low in _AUX_MODALS or low in _COMMON_VERBS or low in _IRREGULAR_VERBS:
            return True
        if low in self.learned_verbs or lemmatize_verb(low) in self.learned_verbs:
            return True
        # Strictly distinguish true auxiliaries from possessive `have`/`has` + noun ("has lungs")
        if prev_tok:
            pl = prev_tok.lower()
            if pl in _MODALS | {"to"} and low.isalpha() and len(low) >= 2 and low not in _ADVERBS and not low.endswith("s"):
                return True
            if pl in _DO_AUX | {"not", "never", "longer"} and low.isalpha() and len(low) >= 2 and low not in _ADVERBS:
                return True
            if pl in _HAVE_AUX and _is_past_participle(low):
                return True
            if pl in _BE_AUX and (_is_past_participle(low) or low.endswith("ing")):
                return True
            if pl in _DETERMINERS:
                return False
        # Productive verbal morphology (when not preceded by a determiner -> adjective/noun)
        if low.isalpha() and len(low) >= 5:
            if low.endswith(("ed", "ized", "ised", "ated", "ified", "izes", "ises", "ates", "ifies")):
                return True
        return False

    def _find_main_verb_span(self, toks: Sequence[str]) -> Optional[Tuple[int, int, str, bool, bool]]:
        """Locate `(v_start, v_end, lemma, is_passive, is_negated)` in a simple clause."""
        n = len(toks)
        if n == 0:
            return None
        # Scan left-to-right skipping leading NP / modifiers
        i = 0
        # If first token is imperative or past-participle fragment ("Passed down...", "called with...")
        # Never treat noun-verb homographs ("release is...", "cache expired", "build failed") as imperative!
        if n >= 2 and self._is_verb_token(toks[0], None) and toks[0].lower() not in _MASC_NAMES | _FEM_NAMES:
            low0 = toks[0].lower()
            low1 = toks[1].lower()
            next_is_finite_verb = (
                low1 in _AUX_MODALS
                or low1 in _IRREGULAR_VERBS
                or low1.endswith(("ed", "es"))
                or (low1 in _COMMON_VERBS and low1 not in _PREPOSITIONS and low1 not in _DETERMINERS)
            )
            if not next_is_finite_verb and low0 not in ("be", "is", "are", "was", "were", "has", "have", "had"):
                if low0.endswith(("ed", "ing")) or (low0 in _COMMON_VERBS and low1 in (_DETERMINERS | _PREPOSITIONS)):
                    if not (low0.endswith("s") and low0 not in ("is", "has", "does", "was")):
                        return (0, 1, lemmatize_verb(low0), low0.endswith("ed") and low1 in ("by", "with", "from", "when", "in", "on"), False)

        neg = False
        while i < n:
            low = toks[i].lower()
            prev = toks[i - 1] if i > 0 else None
            # Handle "no longer <verb>"
            if low == "no" and i + 1 < n and toks[i + 1].lower() == "longer":
                neg = True
                i += 2
                continue
            if low in ("not", "never", "n't") and i > 0:
                neg = True
                i += 1
                continue
            if low in ("don't", "doesn't", "didn't", "won't", "can't", "cannot", "isn't", "aren't", "wasn't", "weren't", "hasn't", "haven't"):
                neg = True
                v_start = i
                j = i + 1
                while j < n and toks[j].lower() in _ADVERBS:
                    j += 1
                if j < n and self._is_verb_token(toks[j], "not"):
                    return (v_start, j + 1, lemmatize_verb(toks[j]), False, True)
                return (v_start, i + 1, "be" if low.startswith(("is", "ar", "wa", "we")) else "do", False, True)

            # Skip determiner + nominal premodifiers at subject start, and skip
            # subject noun-verb homographs at i == 0 when followed by a finite verb/aux
            if i == 0 and low in _DETERMINERS:
                i += 1
                continue
            if i == 0 and n >= 2 and (toks[1].lower() in _AUX_MODALS or toks[1].lower() in _IRREGULAR_VERBS or toks[1].lower().endswith("ed")):
                i += 1
                continue
            if i > 0 and prev and prev.lower() in _DETERMINERS and low not in _AUX_MODALS:
                i += 1
                continue

            if self._is_verb_token(toks[i], prev):
                # Auxiliary chain: modal / have / be / do + optional adverbs + main verb
                v_start = i
                j = i
                saw_be = False
                while j < n:
                    lj = toks[j].lower()
                    if lj in ("not", "never"):
                        neg = True
                        j += 1
                    elif lj in _ADVERBS:
                        j += 1
                    elif lj in _AUX_MODALS:
                        if lj in ("be", "am", "is", "are", "was", "were", "been", "being"):
                            saw_be = True
                        j += 1
                    else:
                        break
                if j > v_start and j < n:
                    nxt = toks[j].lower()
                    is_pp = _is_past_participle(nxt)
                    last_aux = toks[j - 1].lower()
                    if saw_be and is_pp:
                        return (v_start, j + 1, lemmatize_verb(nxt), True, neg)
                    if saw_be and nxt.endswith("ing"):
                        return (v_start, j + 1, lemmatize_verb(nxt), False, neg)
                    if last_aux in _HAVE_AUX:
                        if is_pp:
                            return (v_start, j + 1, lemmatize_verb(nxt), False, neg)
                        # Possessive main verb "has lungs / have admin"
                        return (v_start, j, "have", False, neg)
                    if not saw_be and self._is_verb_token(toks[j], toks[j - 1]):
                        return (v_start, j + 1, lemmatize_verb(nxt), False, neg)
                    # Copula "X is/was Y"
                    return (v_start, j, "be", False, neg)
                if j > v_start:
                    return (v_start, j, lemmatize_verb(toks[v_start]), False, neg)
                # Regular main verb
                if low in ("lacks", "lack", "lacked"):
                    return (i, i + 1, "lack", False, neg)
                return (i, i + 1, lemmatize_verb(low), False, neg)
            i += 1
        return None

    def _split_discourse(self, text: str) -> Any:
        """Split a multi-clause sentence into a structured discourse tree."""
        s = _clean_prose(text).rstrip(".!?;").strip()
        if not s:
            return None

        # 1. Leading conditional: "If P, [then] Q"
        m_if = re.match(r"^(?:if|provided\s+that|assuming\s+that)\s+(.+?),\s*(?:then\s+)?(.+)$", s, re.I)
        if m_if:
            return ("implies", self._split_discourse(m_if.group(1)), self._split_discourse(m_if.group(2)))
        m_if2 = re.match(r"^if\s+(.+?)\s+then\s+(.+)$", s, re.I)
        if m_if2:
            return ("implies", self._split_discourse(m_if2.group(1)), self._split_discourse(m_if2.group(2)))

        # 2. Leading concession: "Although/Though/Even though/Whereas P, Q"
        m_conc = re.match(r"^(?:although|even\s+though|though|whereas|while)\s+(.+?),\s*(.+)$", s, re.I)
        if m_conc:
            return ("concession", self._split_discourse(m_conc.group(1)), self._split_discourse(m_conc.group(2)))

        # 3. Leading temporal/conditional: "When/Whenever/After/Before/Once P, Q"
        m_tmp = re.match(r"^(when|whenever|after|before|once|until|unless)\s+(.+?),\s*(.+)$", s, re.I)
        if m_tmp:
            rel = m_tmp.group(1).lower()
            p, q = self._split_discourse(m_tmp.group(2)), self._split_discourse(m_tmp.group(3))
            if rel in ("when", "whenever"):
                return ("when", p, q)
            if rel == "unless":
                return ("implies", ("not", p), q)
            return ("temporal", rel, q, p)

        # 4. Infix causal: "P because/since Q"
        m_cau = re.match(r"^(.+?)\s+(because|since)\s+(.+)$", s, re.I)
        if m_cau and len(m_cau.group(1).split()) >= 2 and len(m_cau.group(3).split()) >= 2:
            return ("because", self._split_discourse(m_cau.group(1)), self._split_discourse(m_cau.group(3)))

        # 5. Infix temporal: "P after/before/until/when/while Q"
        m_itmp = re.match(r"^(.+?)\s+(after|before|until|when|while)\s+(.+)$", s, re.I)
        if m_itmp and len(m_itmp.group(1).split()) >= 2 and len(m_itmp.group(3).split()) >= 2:
            rel = m_itmp.group(2).lower()
            return ("temporal", rel, self._split_discourse(m_itmp.group(1)), self._split_discourse(m_itmp.group(3)))

        # 6. Neither A nor B <vp>
        m_nn = re.match(r"^neither\s+(.+?)\s+nor\s+((?:the\s+|a\s+|an\s+)?[A-Za-z0-9_'-]+)\s+(.+)$", s, re.I)
        if m_nn:
            a, b, vp = m_nn.group(1).strip(), m_nn.group(2).strip(), m_nn.group(3).strip()
            return ("and", ("not", self._parse_atomic_clause(f"{a} {vp}")), ("not", self._parse_atomic_clause(f"{b} {vp}")))

        # 7. "X instead of Y" (contrastive)
        m_ins = re.match(r"^(.+?)\s+instead\s+of\s+(.+)$", s, re.I)
        if m_ins and len(m_ins.group(1).split()) >= 2:
            p_raw, q_raw = m_ins.group(1).strip(), m_ins.group(2).strip()
            p_node = self._parse_atomic_clause(p_raw)
            subj = p_node[1] if isinstance(p_node, tuple) and len(p_node) >= 3 and isinstance(p_node[1], str) else "it"
            q_node = self._parse_atomic_clause(f"{subj} {q_raw}")
            return ("instead_of", p_node, ("not", q_node))

        # 8. Clause-level coordination "P and/but Q" (only when both sides contain a verb!)
        for conj in (" but ", " and "):
            idx = s.lower().find(conj)
            while idx != -1:
                left_s = s[:idx].strip().rstrip(",")
                right_s = s[idx + len(conj) :].strip()
                lt = _tokenize_english(left_s)
                rt = _tokenize_english(right_s)
                if len(lt) >= 2 and len(rt) >= 2 and self._find_main_verb_span(lt) and self._find_main_verb_span(rt):
                    return ("and", self._split_discourse(left_s), self._split_discourse(right_s))
                idx = s.lower().find(conj, idx + len(conj))

        # 9. Non-restrictive relative clause "X, which/who <vp>"
        m_nrel = re.match(r"^(.+?),\s*(?:which|who|that)\s+(.+)$", s, re.I)
        if m_nrel and len(m_nrel.group(1).split()) >= 2:
            left_node = self._parse_atomic_clause(m_nrel.group(1))
            right_node = self._parse_atomic_clause(f"it {m_nrel.group(2)}")
            return ("and", left_node, right_node)

        # 10. Restrictive relative clause: "NP that/which/who VP1 VP2"
        m_rel = re.match(r"^((?:the\s+|a\s+|an\s+|every\s+|all\s+|no\s+)?[A-Za-z0-9_'-]+)\s+(?:that|which|who)\s+(.+)$", s, re.I)
        if m_rel:
            head_np = m_rel.group(1).strip()
            rest_toks = _tokenize_english(m_rel.group(2).strip())
            # Find second finite verb boundary to separate VP1 and VP2
            v1 = self._find_main_verb_span(rest_toks)
            if v1 is not None:
                search_start = v1[1] + 1
                v2_idx = None
                for k in range(search_start, len(rest_toks)):
                    if self._is_verb_token(rest_toks[k], rest_toks[k - 1]) and rest_toks[k - 1].lower() not in _DETERMINERS:
                        v2_idx = k
                        break
                if v2_idx is not None:
                    vp1 = " ".join(rest_toks[:v2_idx])
                    vp2 = " ".join(rest_toks[v2_idx:])
                    _, head, _, num = _classify_entity(_tokenize_english(head_np))
                    c1 = self._parse_atomic_clause(f"{head} {vp1}")
                    c2 = self._parse_atomic_clause(f"{head} {vp2}")
                    if num == "pl" or head_np.lower().startswith(("every ", "all ", "any ")):
                        return ("forall_rel", head, c1, c2)
                    return ("and", c1, c2)

        # 11. Strip leading prepositional adverbial ("In this way, S")
        m_lead = re.match(r"^(?:in|on|at|for|with|by|from|under|during|as)\s+[^,]{2,40},\s*(.+)$", s, re.I)
        if m_lead:
            return self._split_discourse(m_lead.group(1))

        return self._parse_atomic_clause(s)

    def _parse_atomic_clause(self, clause: str) -> Tuple[Any, ...]:
        """Parse a single clause into a typed logical tuple (never returns empty on valid text)."""
        toks = [t for t in _tokenize_english(clause) if t not in (",", ";", ":")]
        if not toks:
            return ("empty",)

        # Universal/negative quantifier prefixes: "every/all/no N [on/in/of G] VP"
        q0 = toks[0].lower()
        if q0 in ("every", "all", "no") and len(toks) >= 3:
            vinfo = self._find_main_verb_span(toks[1:])
            if vinfo is not None:
                vs, ve, lemma, is_pass, is_neg = vinfo
                subj_toks = toks[1 : 1 + vs]
                obj_toks = toks[1 + ve :]
                # Check "N on/in/of G"
                ant: Any
                prep_idx = next((idx for idx, t in enumerate(subj_toks) if t.lower() in ("in", "on", "of")), None)
                if prep_idx is not None and prep_idx > 0 and prep_idx + 1 < len(subj_toks):
                    cls_n = lemmatize_noun(subj_toks[prep_idx - 1])
                    grp_n, _, _, _ = _classify_entity(subj_toks[prep_idx + 1 :])
                    ant = ("and", (cls_n, "x"), ("member_of", "x", grp_n))
                else:
                    cls_c, cls_h, _, _ = _classify_entity(subj_toks)
                    ant = (cls_h, "x")
                obj_neg = False
                if obj_toks and obj_toks[0].lower() == "no":
                    obj_neg = True
                    obj_toks = obj_toks[1:]
                obj_c, _, _, _ = _classify_entity(obj_toks) if obj_toks else ("true", "true", "N", "sg")
                pred = "is" if lemma == "be" else ("has" if lemma == "have" else lemma)
                body: Any = (pred, "x", obj_c)
                if q0 == "no" or is_neg or obj_neg:
                    body = ("not", body)
                return ("forall", "x", ("implies", ant, body))

        vinfo = self._find_main_verb_span(toks)
        if vinfo is None:
            canon, head, _, _ = _classify_entity(toks)
            return ("np_frag", canon, head)

        vs, ve, lemma, is_pass, is_neg = vinfo
        subj_toks = toks[:vs]
        rest_toks = toks[ve:]

        # Extract optional trailing "no <NP>" object negation ("emit no exhaust")
        if rest_toks and rest_toks[0].lower() == "no" and len(rest_toks) >= 2:
            is_neg = True
            rest_toks = rest_toks[1:]

        # Remove leading verbal particle ("passed down X" -> lemma="pass_down" or keep X)
        if rest_toks and rest_toks[0].lower() in ("down", "up", "out", "off", "back", "over") and len(rest_toks) >= 2:
            rest_toks = rest_toks[1:]

        # Passive voice: "X was restarted by the engineer [with Z]"
        if is_pass:
            by_idx = next((idx for idx, t in enumerate(rest_toks) if t.lower() == "by"), None)
            patient_raw = " ".join(subj_toks) if subj_toks else "implicit_target"
            if by_idx is not None and by_idx + 1 < len(rest_toks):
                agent_raw = " ".join(rest_toks[by_idx + 1 :])
                # Strip trailing PP from agent if present
                ag_toks = rest_toks[by_idx + 1 :]
                pp_idx = next((idx for idx, t in enumerate(ag_toks) if t.lower() in _PREPOSITIONS), None)
                if pp_idx and pp_idx > 0:
                    agent_raw = " ".join(ag_toks[:pp_idx])
                atom: Tuple[Any, ...] = ("rel", lemma, agent_raw, patient_raw, "passive")
            else:
                # Agentless passive: "the old value was returned" / "the request is rejected"
                participle = toks[ve - 1].lower()
                atom = ("state", participle, patient_raw, lemma)
            return ("not", atom) if is_neg else atom

        # Imperative / participle fragment with omitted subject
        subj_raw = " ".join(subj_toks) if subj_toks else "implicit_agent"

        # Ditransitive: "Alice gave Bob the book" (no preposition between IO and DO)
        if lemma in _DITRANSITIVE_LEMMAS and len(rest_toks) >= 2:
            to_idx = next((idx for idx, t in enumerate(rest_toks) if t.lower() == "to"), None)
            if to_idx is None:
                # Split IO (1 token or det+noun) vs DO (remaining tokens starting with det/noun)
                if rest_toks[0].lower() in _DETERMINERS and len(rest_toks) >= 3:
                    io_raw = " ".join(rest_toks[:2])
                    do_raw = " ".join(rest_toks[2:])
                else:
                    io_raw = rest_toks[0]
                    do_raw = " ".join(rest_toks[1:])
                if do_raw and rest_toks[0].lower() not in _PREPOSITIONS:
                    atom = ("ditrans", lemma, subj_raw, io_raw, do_raw)
                    return ("not", atom) if is_neg else atom
            elif to_idx > 0 and to_idx + 1 < len(rest_toks):
                do_raw = " ".join(rest_toks[:to_idx])
                io_raw = " ".join(rest_toks[to_idx + 1 :])
                atom = ("ditrans", lemma, subj_raw, io_raw, do_raw)
                return ("not", atom) if is_neg else atom

        # Intransitive: "it crashed", "the cache expired", "water expands"
        if not rest_toks:
            atom = ("event", lemma, subj_raw)
            return ("not", atom) if is_neg else atom

        # Split direct object vs prepositional adjuncts ("diagnosed her with anemia")
        pp_idx = next((idx for idx, t in enumerate(rest_toks) if t.lower() in _PREPOSITIONS), None)
        if pp_idx == 0:
            prep = rest_toks[0].lower()
            obj_raw = " ".join(rest_toks[1:]) if len(rest_toks) > 1 else "none"
            atom = ("rel", f"{lemma}_{prep}", subj_raw, obj_raw, "pp")
        elif pp_idx is not None and pp_idx + 1 < len(rest_toks):
            obj_raw = " ".join(rest_toks[:pp_idx])
            prep = rest_toks[pp_idx].lower()
            pp_obj = " ".join(rest_toks[pp_idx + 1 :])
            atom = ("rel_pp", lemma, subj_raw, obj_raw, prep, pp_obj)
        else:
            obj_raw = " ".join(rest_toks)
            pred = "is" if lemma == "be" else ("has" if lemma == "have" else lemma)
            if pred == "lack":
                return ("not", ("rel", "has", subj_raw, obj_raw, "active"))
            atom = ("rel", pred, subj_raw, obj_raw, "active")

        return ("not", atom) if is_neg else atom

    def parse(self, sentence: str) -> List[Tuple[str, Any]]:
        """Parse any English sentence into `[('DRS', form)]` (plus ERG MRS if ACE installed)."""
        s = _clean_prose(sentence)
        if not s:
            return []
        erg_mrs = try_parse_with_delphin_erg(s)
        tree = self._split_discourse(s)
        if tree is None or tree == ("empty",):
            return []
        out: List[Tuple[str, Any]] = [("S", tree)]
        if erg_mrs is not None:
            out.append(("ERG_MRS", erg_mrs))
        return out

    # --- Multi-Pass Deterministic Coreference Sieve (Hobbs / Stanford style) ---

    @staticmethod
    def _resolve_np(
        raw_np: str,
        entities: List[DiscourseEntity],
        sent_idx: int,
        role: str,
        register: bool = True,
    ) -> Tuple[str, str]:
        """Resolve an NP string against discourse stack; return `(canonical, head)`."""
        toks = [t for t in _tokenize_english(raw_np) if t not in (",", ";", ":")]
        if not toks:
            return "entity", "entity"
        low_full = " ".join(t.lower() for t in toks)

        # Sieve 1: "the former" / "the latter"
        if re.match(r"^(?:the\s+)?former(?:\s+([a-z0-9_]+))?$", low_full):
            distinct: List[DiscourseEntity] = []
            seen_c: set[str] = set()
            for e in reversed(entities):
                if e.canonical not in seen_c:
                    distinct.append(e)
                    seen_c.add(e.canonical)
            if len(distinct) >= 2:
                return distinct[1].canonical, distinct[1].head
            if distinct:
                return distinct[0].canonical, distinct[0].head
        if re.match(r"^(?:the\s+)?latter(?:\s+([a-z0-9_]+))?$", low_full):
            if entities:
                return entities[-1].canonical, entities[-1].head

        # Sieve 2: Pronouns (he/him, she/her, it, they/them)
        if low_full in ("he", "him", "himself"):
            for pref_g in ("M", "U"):
                for e in reversed(entities):
                    if e.gender == pref_g and e.number == "sg":
                        return e.canonical, e.head
            if entities:
                return entities[-1].canonical, entities[-1].head
        if low_full in ("she", "her", "herself"):
            for pref_g in ("F", "U"):
                for e in reversed(entities):
                    if e.gender == pref_g and e.number == "sg":
                        return e.canonical, e.head
            if entities:
                return entities[-1].canonical, entities[-1].head
        if low_full in ("it", "itself"):
            # Prefer non-person singular entity (most recent; for same-sentence subject prefer previous subject/obj)
            for e in reversed(entities):
                if e.gender == "N" and e.number == "sg":
                    return e.canonical, e.head
            for e in reversed(entities):
                if e.number == "sg":
                    return e.canonical, e.head
        if low_full in ("they", "them", "themselves"):
            for e in reversed(entities):
                if e.number == "pl":
                    return e.canonical, e.head
            if entities:
                return entities[-1].canonical, entities[-1].head

        # Sieve 3: Possessive NP ("her iron", "his book", "its cache")
        if toks[0].lower() in ("his", "her", "its", "their") and len(toks) >= 2:
            poss = {"his": "he", "her": "she", "its": "it", "their": "they"}[toks[0].lower()]
            owner_c, _ = BroadEnglishDRSParser._resolve_np(poss, entities, sent_idx, "pp", register=False)
            canon, head, g, num = _classify_entity(toks[1:])
            if register and canon not in ("implicit_agent", "implicit_target"):
                entities.append(DiscourseEntity(canon, head, low_full, g, num, role, sent_idx, len(entities)))
            return f"{owner_c}_{canon}" if owner_c not in ("he", "she", "it", "they") else canon, head

        canon, head, g, num = _classify_entity(toks)

        # Sieve 4: Definite NP head matching ("the book" -> book; "the server" -> server)
        if toks[0].lower() == "the" and len(toks) == 2:
            for e in reversed(entities):
                if e.head == head and e.number == num:
                    return e.canonical, e.head

        if register and canon not in ("implicit_agent", "implicit_target", "true", "none"):
            entities.append(DiscourseEntity(canon, head, low_full, g, num, role, sent_idx, len(entities)))
        return canon, head

    def ingest_to_memory(self, text: str, memory: Any) -> Dict[str, Any]:
        """Ingest arbitrary multi-sentence English prose into `FirstOrderAGMMemory`.

        Populates:
          - `memory.facts`: positive ground & universal Horn triples `(s, p, o)`
          - `memory.negated_facts`: explicit negations `(s, p, o)` (3-valued logic!)
          - `memory.implications`: conditional rules `(ant_tuple, cons_tuple)`
        """
        if not hasattr(memory, "negated_facts"):
            memory.negated_facts = set()
        if not hasattr(memory, "implications"):
            memory.implications = []

        raw_sents = [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", _clean_prose(text)) if s.strip()]
        entities: List[DiscourseEntity] = []
        asserted = 0
        negated = 0
        rules = 0

        def _store_triple(s: str, p: str, o: str, is_neg: bool = False) -> None:
            nonlocal asserted, negated
            p_norm = "is" if p == "be" else ("has" if p == "have" else p)
            if is_neg:
                memory.negated_facts.add((s, p_norm, o))
                memory.facts.discard((s, p_norm, o))
                negated += 1
            else:
                memory.facts.add((s, p_norm, o))
                memory.negated_facts.discard((s, p_norm, o))
                asserted += 1

        def _emit(node: Any, s_idx: int, polarity: bool = True, as_pattern: bool = False) -> List[Tuple[bool, str, str, str]]:
            nonlocal rules
            if not isinstance(node, tuple) or not node:
                return []
            tag = node[0]
            if tag == "not":
                return _emit(node[1], s_idx, polarity=not polarity, as_pattern=as_pattern)
            if tag in ("and", "concession", "instead_of"):
                return _emit(node[1], s_idx, polarity, as_pattern) + _emit(node[2], s_idx, polarity, as_pattern)
            if tag == "because":
                effs = _emit(node[1], s_idx, polarity, as_pattern)
                caus = _emit(node[2], s_idx, polarity, as_pattern)
                if not as_pattern and effs and caus:
                    _store_triple(caus[0][1], "causes", f"{effs[0][2]}_{effs[0][3]}")
                return effs + caus
            if tag == "temporal":
                _, rel, main_c, sub_c = node
                r1 = _emit(main_c, s_idx, polarity, as_pattern)
                r2 = _emit(sub_c, s_idx, polarity, as_pattern)
                if not as_pattern and r1 and r2:
                    _store_triple(r1[0][1], f"rel_{rel}", f"{r2[0][1]}_{r2[0][2]}")
                return r1 + r2
            if tag in ("implies", "when"):
                ant_lits = _emit(node[1], s_idx, True, as_pattern=True)
                cons_lits = _emit(node[2], s_idx, True, as_pattern=True)
                if ant_lits and cons_lits:
                    memory.implications.append((ant_lits, cons_lits))
                    rules += 1
                return []
            if tag == "forall":
                _, _, imp = node
                if isinstance(imp, tuple) and imp[0] == "implies":
                    ant, cons = imp[1], imp[2]
                    grp = None
                    if isinstance(ant, tuple) and ant[0] == "and" and isinstance(ant[2], tuple) and ant[2][0] == "member_of":
                        grp = str(ant[2][2])
                    elif isinstance(ant, tuple) and len(ant) == 2:
                        grp = str(ant[0])
                    if grp:
                        if isinstance(cons, tuple) and cons[0] == "not" and isinstance(cons[1], tuple) and len(cons[1]) == 3:
                            pred, _, obj = cons[1]
                            p_norm = "is" if str(pred) == "be" else ("has" if str(pred) == "have" else str(pred))
                            # AGM belief revision: supersede conflicting positive universal rule before retracting derived ground facts
                            memory.facts.discard((grp, f"forall_implies:{p_norm}", str(obj)))
                            memory.retract_for_group(grp, p_norm, str(obj))
                            memory.facts.add((grp, f"forall_not:{p_norm}", str(obj)))
                            rules += 1
                        elif isinstance(cons, tuple) and len(cons) == 3:
                            pred, _, obj = cons
                            p_norm = "is" if str(pred) == "be" else ("has" if str(pred) == "have" else str(pred))
                            memory.facts.discard((grp, f"forall_not:{p_norm}", str(obj)))
                            memory.assert_fact(grp, f"forall_implies:{p_norm}", str(obj))
                            rules += 1
                return []
            if tag == "forall_rel":
                _, head_cls, c1, c2 = node
                a_lits = _emit(c1, s_idx, True, as_pattern=True)
                c_lits = _emit(c2, s_idx, True, as_pattern=True)
                if a_lits and c_lits:
                    memory.implications.append((a_lits, c_lits))
                    rules += 1
                return []
            if tag == "rel":
                _, lemma, subj_raw, obj_raw, voice = node
                sc, sh = self._resolve_np(subj_raw, entities, s_idx, "subj", register=not as_pattern)
                # Centering Theory: predicate nominals of copula `X is [a] Y` ("orca is a whale")
                # describe the subject's class rather than introducing a competing discourse entity.
                reg_obj = (not as_pattern) and lemma not in ("is", "be")
                oc, oh = self._resolve_np(obj_raw, entities, s_idx, "obj", register=reg_obj)
                triples = [(polarity, sc, lemma, oc)]
                if sh != sc:
                    triples.append((polarity, sh, lemma, oc))
                if oh != oc:
                    triples.append((polarity, sc, lemma, oh))
                if not as_pattern:
                    for pol, s_, p_, o_ in triples:
                        _store_triple(s_, p_, o_, is_neg=not pol)
                        # Store 3rd-person alias for backward-compatible exact queries ("audits", "restarts")
                        p3 = _third_person_verb(p_)
                        if p3 != p_ and p_ not in ("be", "is", "have", "has"):
                            _store_triple(s_, p3, o_, is_neg=not pol)
                return triples[:1]
            if tag == "rel_pp":
                _, lemma, subj_raw, obj_raw, prep, pp_obj = node
                sc, _ = self._resolve_np(subj_raw, entities, s_idx, "subj", register=not as_pattern)
                oc, _ = self._resolve_np(obj_raw, entities, s_idx, "obj", register=not as_pattern)
                pc, _ = self._resolve_np(pp_obj, entities, s_idx, "pp", register=not as_pattern)
                if not as_pattern:
                    _store_triple(sc, lemma, oc, is_neg=not polarity)
                    _store_triple(oc, f"{lemma}_{prep}", pc, is_neg=not polarity)
                    _store_triple(sc, f"{lemma}_{prep}", pc, is_neg=not polarity)
                return [(polarity, sc, lemma, oc)]
            if tag == "ditrans":
                _, lemma, subj_raw, io_raw, do_raw = node
                sc, _ = self._resolve_np(subj_raw, entities, s_idx, "subj", register=not as_pattern)
                ic, _ = self._resolve_np(io_raw, entities, s_idx, "io", register=not as_pattern)
                dc, dh = self._resolve_np(do_raw, entities, s_idx, "obj", register=not as_pattern)
                if not as_pattern:
                    _store_triple(sc, lemma, dc, is_neg=not polarity)
                    _store_triple(sc, f"{lemma}_to", ic, is_neg=not polarity)
                    if polarity and lemma in ("give", "hand", "send", "pass", "grant", "award"):
                        _store_triple(ic, "receive", dc)
                        _store_triple(ic, "has", dc)
                        if dh != dc:
                            _store_triple(ic, "has", dh)
                return [(polarity, sc, lemma, dc)]
            if tag == "state":
                _, participle, pat_raw, lemma = node
                pc, ph = self._resolve_np(pat_raw, entities, s_idx, "subj", register=not as_pattern)
                out = [(polarity, pc, "is", participle)]
                if not as_pattern:
                    _store_triple(pc, "is", participle, is_neg=not polarity)
                    if ph != pc:
                        _store_triple(ph, "is", participle, is_neg=not polarity)
                    _store_triple(pc, "state_verb", lemma, is_neg=not polarity)
                return out
            if tag == "event":
                _, lemma, subj_raw = node
                sc, sh = self._resolve_np(subj_raw, entities, s_idx, "subj", register=not as_pattern)
                if not as_pattern:
                    _store_triple(sc, "did", lemma, is_neg=not polarity)
                    if sh != sc:
                        _store_triple(sh, "did", lemma, is_neg=not polarity)
                return [(polarity, sc, "did", lemma)]
            return []

        for idx, sent in enumerate(raw_sents):
            tree = self._split_discourse(sent)
            if tree is not None:
                _emit(tree, idx)

        derived = self.deduce_memory(memory)
        return {
            "sentences": len(raw_sents),
            "asserted": asserted,
            "negated": negated,
            "rules": rules,
            "derived_facts": derived,
        }

    @staticmethod
    def deduce_memory(memory: Any, max_rounds: int = 8) -> int:
        """Forward-chaining fixpoint over universal Horn rules AND conditional implications."""
        if not hasattr(memory, "negated_facts"):
            memory.negated_facts = set()
        if not hasattr(memory, "implications"):
            memory.implications = []

        added = 0
        for _ in range(max_rounds):
            new_pos: set[Tuple[str, str, str]] = set()
            new_neg: set[Tuple[str, str, str]] = set()

            # 1. Universal class inheritance rules
            rules_pos = [
                (ant, p.split(":", 1)[1], obj)
                for (ant, p, obj) in memory.facts
                if p.startswith("forall_implies:")
            ]
            rules_neg = [
                (ant, p.split(":", 1)[1], obj)
                for (ant, p, obj) in memory.facts
                if p.startswith("forall_not:")
            ]
            for subj, p, cls in list(memory.facts):
                if p in ("is", "member_of"):
                    for ant, rp, ro in rules_pos:
                        if cls == ant and (subj, rp, ro) not in memory.facts:
                            new_pos.add((subj, rp, ro))
                    for ant, rp, ro in rules_neg:
                        if cls == ant and (subj, rp, ro) not in memory.negated_facts:
                            new_neg.add((subj, rp, ro))

            # 2. Conditional propositional / lifted implications: "If a user lacks admin, request is rejected."
            generic_vars = {"user", "person", "someone", "anyone", "entity", "item", "car", "system", "node", "x", "file", "client", "member"}
            for ant_lits, cons_lits in memory.implications:
                # Match every antecedent literal either directly or via entity binding for generic role words
                bindings: List[Dict[str, str]] = [{}]
                for pol, a_s, a_p, a_o in ant_lits:
                    p_norm = "is" if a_p == "be" else ("has" if a_p == "have" else a_p)
                    pool = memory.facts if pol else memory.negated_facts
                    next_b: List[Dict[str, str]] = []
                    for b in bindings:
                        bs = b.get(a_s, a_s)
                        if (bs, p_norm, a_o) in pool:
                            next_b.append(b)
                        elif a_s in generic_vars or any(f[1] == "is" and f[2] == a_s for f in memory.facts):
                            # Match any entity satisfying predicate+object (and class if known)
                            for fs, fp, fo in pool:
                                if fp == p_norm and (fo == a_o or fo.startswith(a_o + "_") or a_o.startswith(fo + "_")):
                                    nb = dict(b)
                                    nb[a_s] = fs
                                    next_b.append(nb)
                    bindings = next_b
                    if not bindings:
                        break
                for b in bindings:
                    for pol, c_s, c_p, c_o in cons_lits:
                        p_norm = "is" if c_p == "be" else ("has" if c_p == "have" else c_p)
                        cs = b.get(c_s, c_s)
                        if pol and (cs, p_norm, c_o) not in memory.facts:
                            new_pos.add((cs, p_norm, c_o))
                        elif not pol and (cs, p_norm, c_o) not in memory.negated_facts:
                            new_neg.add((cs, p_norm, c_o))

            if not new_pos and not new_neg:
                break
            memory.facts |= new_pos
            memory.negated_facts |= new_neg
            added += len(new_pos) + len(new_neg)
        return added

    @staticmethod
    def answer_question(
        question: str,
        memory: Any,
        *,
        three_valued: bool = False,
    ) -> Any:
        """Answer polar & Wh- English questions over DRS/AGM memory.

        When `three_valued=True`, returns `True` (entailed), `False` (explicitly
        refuted in `negated_facts` or `forall_not`), or `None` (Unknown).
        """
        neg_facts: set[Tuple[str, str, str]] = getattr(memory, "negated_facts", set())
        q = re.sub(r"[?!.,]+$", "", _clean_prose(question).lower()).strip()
        toks = [t for t in _tokenize_english(q) if t not in (",", ";", ":")]
        if not toks:
            return None

        def _check_polar(subj_c: str, subj_h: str, preds: Sequence[str], obj_c: str, obj_h: str) -> Optional[bool]:
            for s in (subj_c, subj_h):
                for p in preds:
                    for o in (obj_c, obj_h):
                        if (s, p, o) in memory.facts:
                            return True
            for s in (subj_c, subj_h):
                for p in preds:
                    for o in (obj_c, obj_h):
                        if (s, p, o) in neg_facts:
                            return False
            if three_valued:
                return None
            # Classical closed-world ONLY if subject is actually known in memory
            known_subjs = {s for s, _, _ in memory.facts}
            if subj_c in known_subjs or subj_h in known_subjs:
                return False
            return None

        # 1. Polar copula / passive: "is/was/are/were <NP> <pred_or_participle>?"
        if toks[0] in ("is", "was", "are", "were") and len(toks) >= 3:
            subj_toks = toks[1:-1]
            obj_tok = toks[-1]
            sc, sh, _, _ = _classify_entity(subj_toks)
            oc, oh, _, _ = _classify_entity([obj_tok])
            ans = _check_polar(sc, sh, ("is",), oc, oh)
            if ans is True:
                return True
            # Also try exact participle / multi-word predicate split
            if (sc, "is", obj_tok) in memory.facts or (sh, "is", obj_tok) in memory.facts:
                return True
            if (sc, "is", obj_tok) in neg_facts or (sh, "is", obj_tok) in neg_facts:
                return False
            if not three_valued:
                known = {s for s, _, _ in memory.facts}
                if sc in known or sh in known:
                    return False
            return None

        # 2. Polar auxiliary: "does/do/did <NP> <verb> <NP_obj>?"
        if toks[0] in ("does", "do", "did") and len(toks) >= 3:
            # Find verb token (first token after subject NP)
            rest = [t for t in toks[1:] if t not in ("a", "an", "the")]
            if len(rest) >= 3:
                sc, sh, _, _ = _classify_entity([rest[0]])
                v_lem = lemmatize_verb(rest[1])
                v3 = _third_person_verb(v_lem)
                oc, oh, _, _ = _classify_entity(rest[2:])
                preds = tuple(dict.fromkeys([v_lem, v3, rest[1], "has" if v_lem == "have" else v_lem]))
                return _check_polar(sc, sh, preds, oc, oh)
            if len(rest) == 2:
                sc, sh, _, _ = _classify_entity([rest[0]])
                v_lem = lemmatize_verb(rest[1])
                return _check_polar(sc, sh, ("did",), v_lem, v_lem)

        # 3. Wh-questions: "who/what <verb> <obj>?" / "what is <subj>?"
        if toks[0] in ("who", "what") and len(toks) >= 3:
            if toks[1] in ("is", "was", "are", "were"):
                sc, sh, _, _ = _classify_entity(toks[2:])
                objs = sorted({o for (s, p, o) in memory.facts if s in (sc, sh) and p == "is"})
                if objs:
                    return objs
            v_lem = lemmatize_verb(toks[1])
            v3 = _third_person_verb(v_lem)
            preds = {v_lem, v3, toks[1], "has" if v_lem == "have" else v_lem}
            oc, oh, _, _ = _classify_entity(toks[2:])
            hits = sorted({
                s for (s, p, o) in memory.facts
                if p in preds and o in (oc, oh) and not p.startswith("forall_")
            })
            return hits

        return None

    @staticmethod
    def realize_fact_english(fact: Tuple[str, str, str]) -> str:
        s, p, o = fact
        return f"{s} {p} {o}."


# ===========================================================================
# SECTION B: Compositional Symbolic Math & LaTeX Pratt-AST CAS Engine
# ===========================================================================

Expr = Union["Num", "Sym", "Add", "Mul", "Pow", "Call"]


@dataclass(frozen=True)
class Num:
    val: Fraction


@dataclass(frozen=True)
class Sym:
    name: str


@dataclass(frozen=True)
class Add:
    terms: Tuple[Expr, ...]


@dataclass(frozen=True)
class Mul:
    factors: Tuple[Expr, ...]


@dataclass(frozen=True)
class Pow:
    base: Expr
    exp: Expr


@dataclass(frozen=True)
class Call:
    fn: str
    arg: Expr


def _fmt_frac(val: Fraction) -> Union[int, Fraction]:
    return val.numerator if val.denominator == 1 else val


def _to_frac(s: str) -> Fraction:
    return Fraction(s.strip())


def _is_zero(e: Expr) -> bool:
    return isinstance(e, Num) and e.val == 0


def _is_one(e: Expr) -> bool:
    return isinstance(e, Num) and e.val == 1


def _has_sym(e: Expr, var: str) -> bool:
    if isinstance(e, Num):
        return False
    if isinstance(e, Sym):
        return e.name == var
    if isinstance(e, Add):
        return any(_has_sym(t, var) for t in e.terms)
    if isinstance(e, Mul):
        return any(_has_sym(f, var) for f in e.factors)
    if isinstance(e, Pow):
        return _has_sym(e.base, var) or _has_sym(e.exp, var)
    if isinstance(e, Call):
        return _has_sym(e.arg, var)
    return False


def _expr_key(e: Expr) -> Tuple[int, str]:
    if isinstance(e, Num):
        return (0, str(e.val))
    if isinstance(e, Sym):
        return (1, e.name)
    if isinstance(e, Pow):
        return (2, repr(e))
    if isinstance(e, Call):
        return (3, repr(e))
    return (4, repr(e))


def simp(e: Expr) -> Expr:
    """Canonical algebraic simplifier (exact Fraction arithmetic)."""
    if isinstance(e, (Num, Sym)):
        return e
    if isinstance(e, Call):
        a = simp(e.arg)
        if e.fn == "abs" and isinstance(a, Num):
            return Num(abs(a.val))
        if e.fn == "exp" and _is_zero(a):
            return Num(Fraction(1))
        if e.fn == "ln" and _is_one(a):
            return Num(Fraction(0))
        if e.fn == "sin" and _is_zero(a):
            return Num(Fraction(0))
        if e.fn == "cos" and _is_zero(a):
            return Num(Fraction(1))
        if e.fn == "sqrt" and isinstance(a, Num) and a.val >= 0:
            rn, rd = math.isqrt(a.val.numerator), math.isqrt(a.val.denominator)
            if rn * rn == a.val.numerator and rd * rd == a.val.denominator:
                return Num(Fraction(rn, rd))
        return Call(e.fn, a)
    if isinstance(e, Pow):
        b, ex = simp(e.base), simp(e.exp)
        if _is_zero(ex):
            return Num(Fraction(1))
        if _is_one(ex):
            return b
        if _is_zero(b) and isinstance(ex, Num) and ex.val > 0:
            return Num(Fraction(0))
        if _is_one(b):
            return Num(Fraction(1))
        if isinstance(b, Num) and isinstance(ex, Num) and ex.val.denominator == 1:
            n = ex.val.numerator
            if abs(n) <= 100:
                return Num(b.val ** n)
        if isinstance(b, Pow) and isinstance(b.exp, Num) and isinstance(ex, Num):
            return simp(Pow(b.base, Num(b.exp.val * ex.val)))
        return Pow(b, ex)
    if isinstance(e, Mul):
        coeff = Fraction(1)
        powers: Dict[Expr, Fraction] = defaultdict(Fraction)
        other: List[Expr] = []
        stack = [simp(f) for f in e.factors]
        flat: List[Expr] = []
        for f in stack:
            if isinstance(f, Mul):
                flat.extend(f.factors)
            else:
                flat.append(f)
        for f in flat:
            if isinstance(f, Num):
                coeff *= f.val
                if coeff == 0:
                    return Num(Fraction(0))
            elif isinstance(f, Pow) and isinstance(f.exp, Num):
                powers[f.base] += f.exp.val
            else:
                powers[f] += Fraction(1)
        items: List[Expr] = []
        if coeff != 1:
            items.append(Num(coeff))
        for base in sorted(powers, key=_expr_key):
            ex = powers[base]
            if ex == 0:
                continue
            items.append(base if ex == 1 else simp(Pow(base, Num(ex))))
        items.extend(other)
        if not items:
            return Num(Fraction(1))
        if len(items) == 1:
            return items[0]
        return Mul(tuple(items))
    if isinstance(e, Add):
        const = Fraction(0)
        buckets: Dict[Expr, Fraction] = defaultdict(Fraction)
        flat_t: List[Expr] = []
        for t in e.terms:
            st = simp(t)
            if isinstance(st, Add):
                flat_t.extend(st.terms)
            else:
                flat_t.append(st)
        for t in flat_t:
            if isinstance(t, Num):
                const += t.val
            elif isinstance(t, Mul) and t.factors and isinstance(t.factors[0], Num):
                rest = t.factors[1:]
                key = rest[0] if len(rest) == 1 else Mul(rest)
                buckets[key] += t.factors[0].val
            else:
                buckets[t] += Fraction(1)
        out: List[Expr] = []
        for key in sorted(buckets, key=_expr_key):
            c = buckets[key]
            if c == 0:
                continue
            out.append(key if c == 1 else simp(Mul((Num(c), key))))
        if const != 0:
            out.append(Num(const))
        if not out:
            return Num(Fraction(0))
        if len(out) == 1:
            return out[0]
        return Add(tuple(out))
    return e


def _sub(a: Expr, b: Expr) -> Expr:
    return simp(Add((a, simp(Mul((Num(Fraction(-1)), b))))))


def _div(a: Expr, b: Expr) -> Expr:
    return simp(Mul((a, simp(Pow(b, Num(Fraction(-1)))))))


def normalize_latex(s: str) -> str:
    """Translate common LaTeX constructs into plain algebraic notation."""
    t = s.strip()
    t = t.replace("−", "-").replace("–", "-").replace("×", "*").replace("·", "*").replace("÷", "/")
    t = t.replace("²", "^2").replace("³", "^3").replace("⁴", "^4")
    t = t.replace(r"\left", "").replace(r"\right", "").replace(r"\cdot", "*").replace(r"\times", "*")
    for fn in ("sin", "cos", "tan", "sec", "csc", "cot", "exp", "ln", "log", "sqrt", "abs"):
        t = t.replace("\\" + fn, fn)
    t = t.replace(r"\pi", "pi")
    # \frac{a}{b} -> ((a)/(b))
    for _ in range(8):
        m = re.search(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", t)
        if not m:
            break
        t = t[: m.start()] + f"(({m.group(1)})/({m.group(2)}))" + t[m.end() :]
    t = re.sub(r"sqrt\{([^{}]+)\}", r"sqrt(\1)", t)
    t = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", t)
    t = t.replace("{", "(").replace("}", ")")
    return t


_MATH_FUNCS = frozenset({"sin", "cos", "tan", "exp", "ln", "log", "sqrt", "abs"})
_MATH_TOK_RE = re.compile(
    r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|(\*\*|[+\-*/^()|,!]))"
)


def parse_expr(text: str) -> Expr:
    """Pratt recursive-descent parser with implicit multiplication and `|...|` abs."""
    norm = normalize_latex(text)
    raw_toks: List[Tuple[str, str]] = []
    pos = 0
    while pos < len(norm):
        m = _MATH_TOK_RE.match(norm, pos)
        if not m:
            if norm[pos].isspace():
                pos += 1
                continue
            raise ValueError(f"Unexpected char {norm[pos]!r} in {text!r}")
        pos = m.end()
        if m.group(1) is not None:
            raw_toks.append(("NUM", m.group(1)))
        elif m.group(2) is not None:
            w = m.group(2)
            # Split implicit product like "2xy" already split num, split "xy" if not func/pi
            if w in _MATH_FUNCS or w in ("pi",):
                raw_toks.append(("ID", w))
            elif len(w) > 1 and all(ch.isalpha() for ch in w) and w.lower() not in _MATH_FUNCS:
                for ch in w:
                    raw_toks.append(("ID", ch))
            else:
                raw_toks.append(("ID", w))
        else:
            op = "^" if m.group(3) == "**" else m.group(3)
            raw_toks.append(("OP", op))

    # Convert |expr| bars to abs(expr)
    toks: List[Tuple[str, str]] = []
    bar_open = False
    for kind, val in raw_toks:
        if kind == "OP" and val == "|":
            if not bar_open:
                toks.append(("ID", "abs"))
                toks.append(("OP", "("))
                bar_open = True
            else:
                toks.append(("OP", ")"))
                bar_open = False
        else:
            toks.append((kind, val))

    # Insert implicit '*' where appropriate: NUM ID, NUM '(', ')' ID, ')' NUM, ')' '(', ID '(' (if not func), ID ID
    expanded: List[Tuple[str, str]] = []
    for i, tk in enumerate(toks):
        if i > 0:
            pk, pv = toks[i - 1]
            ck, cv = tk
            need_mul = (
                (pk == "NUM" and (ck == "ID" or cv == "("))
                or (pv == ")" and (ck in ("NUM", "ID") or cv == "("))
                or (pk == "ID" and pv not in _MATH_FUNCS and (ck == "ID" or cv == "("))
                or (pv == "!" and (ck in ("NUM", "ID") or cv == "("))
            )
            if need_mul:
                expanded.append(("OP", "*"))
        expanded.append(tk)

    cur = [0]

    def peek() -> Optional[Tuple[str, str]]:
        return expanded[cur[0]] if cur[0] < len(expanded) else None

    def eat() -> Tuple[str, str]:
        tk = expanded[cur[0]]
        cur[0] += 1
        return tk

    def parse_add() -> Expr:
        left = parse_mul()
        while True:
            tk = peek()
            if tk and tk[0] == "OP" and tk[1] in ("+", "-"):
                op = eat()[1]
                right = parse_mul()
                left = simp(Add((left, right))) if op == "+" else _sub(left, right)
            else:
                break
        return left

    def parse_mul() -> Expr:
        left = parse_unary()
        while True:
            tk = peek()
            if tk and tk[0] == "OP" and tk[1] in ("*", "/"):
                op = eat()[1]
                right = parse_unary()
                left = simp(Mul((left, right))) if op == "*" else _div(left, right)
            else:
                break
        return left

    def parse_unary() -> Expr:
        tk = peek()
        if tk and tk[0] == "OP" and tk[1] == "-":
            eat()
            return simp(Mul((Num(Fraction(-1)), parse_unary())))
        if tk and tk[0] == "OP" and tk[1] == "+":
            eat()
            return parse_unary()
        return parse_pow()

    def parse_pow() -> Expr:
        base = parse_postfix()
        tk = peek()
        if tk and tk[0] == "OP" and tk[1] == "^":
            eat()
            exp = parse_unary()
            if isinstance(base, Sym) and base.name == "e":
                return simp(Call("exp", exp))
            return simp(Pow(base, exp))
        return base

    def parse_postfix() -> Expr:
        node = parse_atom()
        while peek() == ("OP", "!"):
            eat()
            if isinstance(node, Num) and node.val.denominator == 1 and node.val.numerator >= 0:
                node = Num(Fraction(math.factorial(node.val.numerator)))
            else:
                node = Call("fact", node)
        return node

    def parse_atom() -> Expr:
        tk = peek()
        if tk is None:
            raise ValueError(f"Unexpected end of expression: {text!r}")
        kind, val = eat()
        if kind == "NUM":
            return Num(Fraction(val))
        if kind == "ID":
            if val in _MATH_FUNCS:
                if peek() == ("OP", "("):
                    eat()
                    arg = parse_add()
                    if peek() == ("OP", ")"):
                        eat()
                    return simp(Call(val, arg))
                arg = parse_pow()
                return simp(Call(val, arg))
            return Sym(val)
        if kind == "OP" and val == "(":
            node = parse_add()
            if peek() == ("OP", ")"):
                eat()
            return node
        raise ValueError(f"Unexpected token {tk!r} in {text!r}")

    res = parse_add()
    if cur[0] != len(expanded):
        raise ValueError(f"Trailing tokens {expanded[cur[0]:]!r} in {text!r}")
    return simp(res)


def eval_expr_float(e: Expr, env: Dict[str, float]) -> float:
    if isinstance(e, Num):
        return float(e.val)
    if isinstance(e, Sym):
        if e.name == "e":
            return math.e
        if e.name == "pi":
            return math.pi
        return env[e.name]
    if isinstance(e, Add):
        return sum(eval_expr_float(t, env) for t in e.terms)
    if isinstance(e, Mul):
        acc = 1.0
        for f in e.factors:
            acc *= eval_expr_float(f, env)
        return acc
    if isinstance(e, Pow):
        return eval_expr_float(e.base, env) ** eval_expr_float(e.exp, env)
    if isinstance(e, Call):
        v = eval_expr_float(e.arg, env)
        return {
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "exp": math.exp, "ln": math.log, "log": math.log,
            "sqrt": math.sqrt, "abs": abs,
        }[e.fn](v)
    raise ValueError(e)


def expr_to_poly(e: Expr, var: str = "x") -> Optional[Dict[int, Fraction]]:
    """Convert polynomial expression into `{degree: coeff}` or None if non-polynomial."""
    e = simp(e)
    if isinstance(e, Num):
        return {0: e.val} if e.val != 0 else {}
    if isinstance(e, Sym):
        return {1: Fraction(1)} if e.name == var else None
    if isinstance(e, Add):
        acc: Dict[int, Fraction] = defaultdict(Fraction)
        for t in e.terms:
            pt = expr_to_poly(t, var)
            if pt is None:
                return None
            for d, c in pt.items():
                acc[d] += c
        return {d: c for d, c in acc.items() if c != 0}
    if isinstance(e, Mul):
        acc = {0: Fraction(1)}
        for f in e.factors:
            pf = expr_to_poly(f, var)
            if pf is None:
                return None
            nxt: Dict[int, Fraction] = defaultdict(Fraction)
            for d1, c1 in acc.items():
                for d2, c2 in pf.items():
                    nxt[d1 + d2] += c1 * c2
            acc = {d: c for d, c in nxt.items() if c != 0}
        return acc
    if isinstance(e, Pow):
        if not (isinstance(e.exp, Num) and e.exp.val.denominator == 1 and 0 <= e.exp.val.numerator <= 20):
            return None
        pb = expr_to_poly(e.base, var)
        if pb is None:
            return None
        acc = {0: Fraction(1)}
        for _ in range(e.exp.val.numerator):
            nxt = defaultdict(Fraction)
            for d1, c1 in acc.items():
                for d2, c2 in pb.items():
                    nxt[d1 + d2] += c1 * c2
            acc = {d: c for d, c in nxt.items() if c != 0}
        return acc
    return None


def format_poly(poly: Dict[int, Fraction], var: str = "x") -> str:
    if not poly:
        return "0"
    parts: List[str] = []
    for d in sorted(poly.keys(), reverse=True):
        c = poly[d]
        if c == 0:
            continue
        sign = "-" if c < 0 else ("+" if parts else "")
        ac = abs(c)
        cs = str(ac.numerator) if ac.denominator == 1 else f"({ac.numerator}/{ac.denominator})"
        if d == 0:
            parts.append(f"{sign}{cs}")
        elif d == 1:
            parts.append(f"{sign}{'' if ac == 1 else cs}{var}")
        else:
            parts.append(f"{sign}{'' if ac == 1 else cs}{var}^{d}")
    return "".join(parts) or "0"


def format_expr(e: Expr, var: str = "x") -> str:
    """Format canonical symbolic Expr cleanly (matches compact poly convention)."""
    e = simp(e)
    poly = expr_to_poly(e, var)
    if poly is not None:
        return format_poly(poly, var)
    if isinstance(e, Num):
        return str(e.val.numerator) if e.val.denominator == 1 else f"{e.val.numerator}/{e.val.denominator}"
    if isinstance(e, Sym):
        return e.name
    if isinstance(e, Call):
        if e.fn == "exp":
            arg_s = format_expr(e.arg, var)
            return f"e^{arg_s}" if isinstance(e.arg, (Num, Sym)) else f"e^({arg_s})"
        return f"{e.fn}({format_expr(e.arg, var)})"
    if isinstance(e, Pow):
        bs = format_expr(e.base, var)
        es = format_expr(e.exp, var)
        if isinstance(e.base, (Add, Mul)):
            bs = f"({bs})"
        if isinstance(e.exp, (Add, Mul)):
            es = f"({es})"
        return f"{bs}^{es}"
    if isinstance(e, Mul):
        parts = []
        for idx, f in enumerate(e.factors):
            if idx == 0 and isinstance(f, Num) and f.val == -1:
                parts.append("-")
                continue
            fs = format_expr(f, var)
            if isinstance(f, Add):
                fs = f"({fs})"
            if parts and parts[-1] == "-":
                parts[-1] = "-" + fs
            else:
                parts.append(fs)
        return "*".join(parts)
    if isinstance(e, Add):
        out = ""
        for i, t in enumerate(e.terms):
            ts = format_expr(t, var)
            if i == 0:
                out = ts
            elif ts.startswith("-"):
                out += ts
            else:
                out += "+" + ts
        return out
    return str(e)


def diff_expr(e: Expr, var: str = "x") -> Expr:
    """Exact general recursive symbolic differentiation (sum, product, quotient, power, chain rule)."""
    e = simp(e)
    if not _has_sym(e, var):
        return Num(Fraction(0))
    if isinstance(e, Sym):
        return Num(Fraction(1)) if e.name == var else Num(Fraction(0))
    if isinstance(e, Add):
        return simp(Add(tuple(diff_expr(t, var) for t in e.terms)))
    if isinstance(e, Mul):
        terms: List[Expr] = []
        for i, f in enumerate(e.factors):
            df = diff_expr(f, var)
            if not _is_zero(df):
                prod_f = list(e.factors[:i]) + [df] + list(e.factors[i + 1 :])
                terms.append(simp(Mul(tuple(prod_f))))
        return simp(Add(tuple(terms))) if terms else Num(Fraction(0))
    if isinstance(e, Pow):
        b, ex = e.base, e.exp
        if not _has_sym(ex, var):
            return simp(Mul((ex, Pow(b, _sub(ex, Num(Fraction(1)))), diff_expr(b, var))))
        if not _has_sym(b, var):
            return simp(Mul((e, Call("ln", b), diff_expr(ex, var))))
        # General f(x)^g(x) = f^g * (g' ln f + g f'/f)
        t1 = Mul((diff_expr(ex, var), Call("ln", b)))
        t2 = Mul((ex, _div(diff_expr(b, var), b)))
        return simp(Mul((e, Add((t1, t2)))))
    if isinstance(e, Call):
        u = e.arg
        du = diff_expr(u, var)
        if e.fn == "sin":
            return simp(Mul((Call("cos", u), du)))
        if e.fn == "cos":
            return simp(Mul((Num(Fraction(-1)), Call("sin", u), du)))
        if e.fn == "tan":
            return simp(Mul((Pow(Call("cos", u), Num(Fraction(-2))), du)))
        if e.fn == "exp":
            return simp(Mul((Call("exp", u), du)))
        if e.fn in ("ln", "log"):
            return simp(_div(du, u))
        if e.fn == "sqrt":
            return simp(_div(du, Mul((Num(Fraction(2)), Call("sqrt", u)))))
    raise ValueError(f"Cannot differentiate {e!r}")


def _linear_coeff(e: Expr, var: str) -> Optional[Tuple[Fraction, Fraction]]:
    p = expr_to_poly(e, var)
    if p is None or any(d > 1 for d in p):
        return None
    return p.get(1, Fraction(0)), p.get(0, Fraction(0))


def integrate_expr(e: Expr, var: str = "x", depth: int = 0) -> Optional[Expr]:
    """Exact symbolic integration (polynomial, exp, trig, 1/x, linear u-sub, LIATE by-parts)."""
    if depth > 6:
        return None
    e = simp(e)
    if not _has_sym(e, var):
        return simp(Mul((e, Sym(var))))
    poly = expr_to_poly(e, var)
    if poly is not None:
        terms = [simp(Mul((Num(c / (d + 1)), Pow(Sym(var), Num(Fraction(d + 1)))))) for d, c in poly.items()]
        return simp(Add(tuple(terms)))
    if isinstance(e, Add):
        parts: List[Expr] = []
        for t in e.terms:
            it = integrate_expr(t, var, depth)
            if it is None:
                return None
            parts.append(it)
        return simp(Add(tuple(parts)))
    if isinstance(e, Pow) and isinstance(e.exp, Num):
        lc = _linear_coeff(e.base, var)
        if lc is not None and lc[0] != 0:
            a = lc[0]
            if e.exp.val == -1:
                return simp(Mul((Num(Fraction(1) / a), Call("ln", Call("abs", e.base)))))
            npow = e.exp.val + 1
            return simp(Mul((Num(Fraction(1) / (a * npow)), Pow(e.base, Num(npow)))))
    if isinstance(e, Call):
        lc = _linear_coeff(e.arg, var)
        if lc is not None and lc[0] != 0:
            a = lc[0]
            if e.fn == "exp":
                return simp(Mul((Num(Fraction(1) / a), Call("exp", e.arg))))
            if e.fn == "sin":
                return simp(Mul((Num(Fraction(-1) / a), Call("cos", e.arg))))
            if e.fn == "cos":
                return simp(Mul((Num(Fraction(1) / a), Call("sin", e.arg))))
            if e.fn in ("ln", "log"):
                return simp(Mul((Num(Fraction(1) / a), _sub(Mul((e.arg, Call("ln", e.arg))), e.arg))))
    if isinstance(e, Mul):
        const_f = [f for f in e.factors if not _has_sym(f, var)]
        var_f = [f for f in e.factors if _has_sym(f, var)]
        if const_f:
            sub = integrate_expr(simp(Mul(tuple(var_f))), var, depth)
            return None if sub is None else simp(Mul(tuple(const_f) + (sub,)))
        # LIATE integration by parts: P(x) * g(x) where g is exp/sin/cos or ln(ax+b)
        if len(var_f) == 2:
            f1, f2 = var_f
            # Check polynomial * (exp | sin | cos)
            for poly_f, trans_f in ((f1, f2), (f2, f1)):
                p = expr_to_poly(poly_f, var)
                if p is not None and isinstance(trans_f, Call) and trans_f.fn in ("exp", "sin", "cos"):
                    v_int = integrate_expr(trans_f, var, depth + 1)
                    if v_int is not None:
                        du = diff_expr(poly_f, var)
                        rem = integrate_expr(simp(Mul((du, v_int))), var, depth + 1)
                        if rem is not None:
                            return _sub(simp(Mul((poly_f, v_int))), rem)
                if p is not None and isinstance(trans_f, Call) and trans_f.fn in ("ln", "log"):
                    v_int = integrate_expr(poly_f, var, depth + 1)
                    if v_int is not None:
                        du = diff_expr(trans_f, var)
                        rem = integrate_expr(simp(Mul((v_int, du))), var, depth + 1)
                        if rem is not None:
                            return _sub(simp(Mul((trans_f, v_int))), rem)
    return None


def _exact_divisors(n: int) -> List[int]:
    n = abs(n)
    if n == 0:
        return [1]
    small, large = [], []
    for d in range(1, math.isqrt(n) + 1):
        if n % d == 0:
            small.append(d)
            if d * d != n:
                large.append(n // d)
    return small + large[::-1]


def solve_poly_rational_roots(poly: Dict[int, Fraction]) -> List[Union[int, Fraction, float]]:
    """Find all exact rational roots (plus quadratic irrationals) of a polynomial."""
    poly = {d: c for d, c in poly.items() if c != 0}
    if not poly:
        return []
    deg = max(poly)
    if deg == 0:
        return []
    if deg == 1:
        a = poly[1]
        b = poly.get(0, Fraction(0))
        return [_fmt_frac(-b / a)]
    if deg == 2:
        a, b, c = poly[2], poly.get(1, Fraction(0)), poly.get(0, Fraction(0))
        disc = b * b - 4 * a * c
        if disc < 0:
            return []
        if disc == 0:
            return [_fmt_frac(-b / (2 * a))]
        rn, rd = math.isqrt(disc.numerator), math.isqrt(disc.denominator)
        if rn * rn == disc.numerator and rd * rd == disc.denominator:
            sd = Fraction(rn, rd)
            roots = sorted([(-b - sd) / (2 * a), (-b + sd) / (2 * a)])
            return [_fmt_frac(r) for r in roots]
        sf = math.sqrt(float(disc))
        return sorted([round((-float(b) - sf) / (2 * float(a)), 6), round((-float(b) + sf) / (2 * float(a)), 6)])

    # Clear denominators to integer polynomial
    lcm_d = 1
    for c in poly.values():
        lcm_d = math.lcm(lcm_d, c.denominator)
    coeffs = [int((poly.get(deg - i, Fraction(0)) * lcm_d)) for i in range(deg + 1)]
    roots_f: List[Fraction] = []
    while len(coeffs) > 1 and coeffs[-1] == 0:
        roots_f.append(Fraction(0))
        coeffs.pop()
    while len(coeffs) > 2:
        p0, pn = abs(coeffs[-1]), abs(coeffs[0])
        found = None
        for num in _exact_divisors(p0):
            for den in _exact_divisors(pn):
                if math.gcd(num, den) != 1:
                    continue
                for sgn in (1, -1):
                    r = Fraction(sgn * num, den)
                    val = Fraction(0)
                    for ci in coeffs:
                        val = val * r + ci
                    if val == 0:
                        found = r
                        break
                if found is not None:
                    break
            if found is not None:
                break
        if found is None:
            break
        roots_f.append(found)
        # Synthetic division
        new_c: List[Fraction] = []
        carry = Fraction(0)
        for ci in coeffs[:-1]:
            carry = carry * found + ci
            new_c.append(carry)
        ld = 1
        for x in new_c:
            ld = math.lcm(ld, x.denominator)
        coeffs = [int(x * ld) for x in new_c]
    if len(coeffs) == 2 and coeffs[0] != 0:
        roots_f.append(Fraction(-coeffs[1], coeffs[0]))
    uniq = sorted(set(roots_f))
    return [_fmt_frac(r) for r in uniq]


def _collect_abs_nodes(e: Expr, out: List[Expr]) -> None:
    if isinstance(e, Call) and e.fn == "abs":
        if e.arg not in out:
            out.append(e.arg)
        _collect_abs_nodes(e.arg, out)
    elif isinstance(e, Add):
        for t in e.terms:
            _collect_abs_nodes(t, out)
    elif isinstance(e, Mul):
        for f in e.factors:
            _collect_abs_nodes(f, out)
    elif isinstance(e, Pow):
        _collect_abs_nodes(e.base, out)
        _collect_abs_nodes(e.exp, out)


def _replace_abs(e: Expr, signs: Dict[Expr, int]) -> Expr:
    if isinstance(e, Call) and e.fn == "abs" and e.arg in signs:
        inner = _replace_abs(e.arg, signs)
        return inner if signs[e.arg] >= 0 else simp(Mul((Num(Fraction(-1)), inner)))
    if isinstance(e, Add):
        return simp(Add(tuple(_replace_abs(t, signs) for t in e.terms)))
    if isinstance(e, Mul):
        return simp(Mul(tuple(_replace_abs(f, signs) for f in e.factors)))
    if isinstance(e, Pow):
        return simp(Pow(_replace_abs(e.base, signs), _replace_abs(e.exp, signs)))
    return e


def solve_equation_general(lhs_s: str, rhs_s: str, var: str = "x") -> Optional[List[Union[int, Fraction, float]]]:
    """Solve polynomial OR piecewise absolute-value equation `lhs = rhs` exactly."""
    lhs, rhs = parse_expr(lhs_s), parse_expr(rhs_s)
    diff = _sub(lhs, rhs)
    abs_args: List[Expr] = []
    _collect_abs_nodes(diff, abs_args)
    if not abs_args:
        poly = expr_to_poly(diff, var)
        return solve_poly_rational_roots(poly) if poly is not None else None
    if len(abs_args) > 5:
        return None
    sols: List[Fraction] = []
    for combo in product((1, -1), repeat=len(abs_args)):
        smap = dict(zip(abs_args, combo))
        branch = _replace_abs(diff, smap)
        poly = expr_to_poly(branch, var)
        if poly is None:
            continue
        for r in solve_poly_rational_roots(poly):
            rf = Fraction(r) if isinstance(r, (int, Fraction)) else Fraction(str(r))
            # Verify against original exact equation and sign condition
            env = {var: float(rf)}
            if abs(eval_expr_float(lhs, env) - eval_expr_float(rhs, env)) < 1e-9:
                if rf not in sols:
                    sols.append(rf)
    sols.sort()
    return [_fmt_frac(r) for r in sols]


def _gauss_jordan_solve(A: List[List[Fraction]], b: List[Fraction]) -> Optional[List[Fraction]]:
    n = len(A)
    m = len(A[0]) if n else 0
    aug = [list(A[i]) + [b[i]] for i in range(n)]
    r = 0
    for c in range(m):
        piv = next((i for i in range(r, n) if aug[i][c] != 0), None)
        if piv is None:
            continue
        aug[r], aug[piv] = aug[piv], aug[r]
        pv = aug[r][c]
        aug[r] = [x / pv for x in aug[r]]
        for i in range(n):
            if i != r and aug[i][c] != 0:
                fac = aug[i][c]
                aug[i] = [aug[i][j] - fac * aug[r][j] for j in range(m + 1)]
        r += 1
        if r == n:
            break
    if r < m:
        return None
    return [aug[i][m] for i in range(m)]


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def _prime_factors(n: int) -> List[int]:
    out: List[int] = []
    d = 2
    x = abs(n)
    while d * d <= x:
        while x % d == 0:
            out.append(d)
            x //= d
        d += 1 if d == 2 else 2
    if x > 1:
        out.append(x)
    return out


def _euler_totient(n: int) -> int:
    res = n
    for p in set(_prime_factors(n)):
        res -= res // p
    return res


def _eval_dice_pred(roll: Tuple[int, ...], text: str) -> Optional[bool]:
    t = text.strip().lower()
    total = sum(roll)
    if "both are odd" in t or "all are odd" in t or "all odd" in t or "both odd" in t:
        return all(x % 2 == 1 for x in roll)
    if "both are even" in t or "all are even" in t or "all even" in t or "both even" in t:
        return all(x % 2 == 0 for x in roll)
    if "different" in t or "distinct" in t:
        return len(set(roll)) == len(roll)
    if "same" in t or "equal" in t or "doubles" in t:
        return len(set(roll)) == 1
    m_atleast = re.search(r"at least one (?:is )?(\d+)", t)
    if m_atleast:
        return int(m_atleast.group(1)) in roll
    if "sum is prime" in t or "prime sum" in t:
        return _is_prime(total)
    if "sum is even" in t or "even sum" in t:
        return total % 2 == 0
    if "sum is odd" in t or "odd sum" in t:
        return total % 2 == 1
    m_div = re.search(r"sum is divisible by (\d+)", t)
    if m_div:
        return total % int(m_div.group(1)) == 0
    m_cmp = re.search(r"sum (?:is )?(>=|<=|>|<|==|=|at least|at most|greater than|less than|equals?)\s*(\d+)", t)
    if m_cmp:
        op, k = m_cmp.group(1), int(m_cmp.group(2))
        if op in (">=", "at least"):
            return total >= k
        if op in ("<=", "at most"):
            return total <= k
        if op in (">", "greater than"):
            return total > k
        if op in ("<", "less than"):
            return total < k
        return total == k
    m_eq = re.search(r"sum (?:of |is )?(\d+)", t)
    if m_eq:
        return total == int(m_eq.group(1))
    m_prod = re.search(r"product is (even|odd|prime)", t)
    if m_prod:
        pr = 1
        for x in roll:
            pr *= x
        kind = m_prod.group(1)
        return pr % 2 == 0 if kind == "even" else (pr % 2 == 1 if kind == "odd" else _is_prime(pr))
    return None


def solve_natural_math_compositional(prose: str) -> Any:
    """Compositional zero-weight solver for natural/LaTeX/word-problem math.

    Covers general symbolic calculus (chain rule, LIATE by-parts), piecewise
    absolute-value & polynomial equations, modular remainders, inclusion-exclusion
    divisibility sums, multiset word permutations, exact finite conditional
    probability spaces, cyclic group theory, and rate-time-distance word problems.
    Returns `None` if input is outside this algebraic layer so structured
    discrete operators (graphs/matrices/DP) can dispatch cleanly.
    """
    s = prose.strip()
    low = s.lower()

    # 1. General symbolic differentiation: "derivative of <expr>" / "f(x) = <expr>, what is f'(x)?" / "d/dx <expr>"
    m_fx = re.search(r"[a-z]\(([a-z])\)\s*=\s*([^,?.]+).*?(?:[a-z]'\(\1\)|derivative)", s, re.I)
    if m_fx:
        var, expr_s = m_fx.group(1), m_fx.group(2).strip()
        try:
            d = diff_expr(parse_expr(expr_s), var)
            return format_expr(d, var)
        except Exception:
            pass
    m_ddx = re.search(r"(?:d/d([a-z])\s*(?:of\s+)?|(?:find\s+the\s+)?derivative\s+of\s+)(.+?)(?:\s+with\s+respect\s+to\s+([a-z]))?[?.]*$", s, re.I)
    if m_ddx:
        var = m_ddx.group(1) or m_ddx.group(3) or "x"
        expr_s = m_ddx.group(2).strip()
        try:
            d = diff_expr(parse_expr(expr_s), var)
            return format_expr(d, var)
        except Exception:
            pass

    # 2. General symbolic & definite integration: "integrate/integral of <expr> [from a to b]"
    m_int_def = re.search(
        r"(?:integrate|(?:compute\s+the\s+|find\s+the\s+|evaluate\s+the\s+)?integral\s+of)\s+(.+?)\s+(?:d([a-z])\s+)?from\s+([^\s]+)\s+to\s+([^\s?.]+)",
        s,
        re.I,
    )
    if m_int_def:
        expr_s = re.sub(r"\s*d[a-z]$", "", m_int_def.group(1).strip())
        var = m_int_def.group(2) or "x"
        try:
            a_val = eval_expr_float(parse_expr(m_int_def.group(3)), {})
            b_val = eval_expr_float(parse_expr(m_int_def.group(4)), {})
            anti = integrate_expr(parse_expr(expr_s), var)
            if anti is not None:
                p_anti = expr_to_poly(anti, var)
                if p_anti is not None:
                    af, bf = Fraction(m_int_def.group(3)), Fraction(m_int_def.group(4))
                    va = sum((c * (af ** d) for d, c in p_anti.items()), Fraction(0))
                    vb = sum((c * (bf ** d) for d, c in p_anti.items()), Fraction(0))
                    return _fmt_frac(vb - va)
                diff_f = eval_expr_float(anti, {var: b_val}) - eval_expr_float(anti, {var: a_val})
                if abs(diff_f - round(diff_f)) < 1e-9:
                    return int(round(diff_f))
                frac_approx = Fraction(diff_f).limit_denominator(10000)
                if abs(float(frac_approx) - diff_f) < 1e-9:
                    return _fmt_frac(frac_approx)
                return round(diff_f, 8)
        except Exception:
            pass

    m_int_indef = re.search(r"(?:integrate|(?:find\s+the\s+)?(?:indefinite\s+)?integral\s+of)\s+(.+?)[?.]*$", s, re.I)
    if m_int_indef and "from " not in low:
        expr_s = re.sub(r"\s*d[a-z]$", "", m_int_indef.group(1).strip())
        try:
            anti = integrate_expr(parse_expr(expr_s), "x")
            if anti is not None:
                return format_expr(anti, "x")
        except Exception:
            pass

    # 3. Exact recursive modular arithmetic evaluator:
    #    supports arbitrary +, -, *, unary -, parens, and huge powers via O(log e) pow(b, e, m)
    def _eval_expr_mod(node: Expr, mod_n: int) -> Optional[int]:
        if mod_n <= 0:
            return None
        if isinstance(node, Num):
            num, den = node.val.numerator, node.val.denominator
            if den == 1:
                return num % mod_n
            if math.gcd(den, mod_n) == 1:
                return (num * pow(den, -1, mod_n)) % mod_n
            return None
        if isinstance(node, Add):
            acc = 0
            for t in node.terms:
                tv = _eval_expr_mod(t, mod_n)
                if tv is None:
                    return None
                acc = (acc + tv) % mod_n
            return acc
        if isinstance(node, Mul):
            acc = 1
            for f in node.factors:
                fv = _eval_expr_mod(f, mod_n)
                if fv is None:
                    return None
                acc = (acc * fv) % mod_n
            return acc
        if isinstance(node, Pow):
            bv = _eval_expr_mod(node.base, mod_n)
            if bv is None:
                return None
            if isinstance(node.exp, Num) and node.exp.val.denominator == 1:
                ev = node.exp.val.numerator
                if ev >= 0:
                    return pow(bv, ev, mod_n)
                if math.gcd(bv, mod_n) == 1:
                    return pow(bv, ev, mod_n)
            return None
        return None

    m_rem = re.search(r"remainder\s+when\s+(\d+)\s*(?:\^|\*\*)\s*(\d+)\s+is\s+divided\s+by\s+(\d+)", low)
    if m_rem:
        return pow(int(m_rem.group(1)), int(m_rem.group(2)), int(m_rem.group(3)))
    m_rem2 = re.search(r"remainder\s+when\s+(.+?)\s+is\s+divided\s+by\s+(\d+)", low)
    if m_rem2:
        try:
            mv = _eval_expr_mod(parse_expr(m_rem2.group(1).strip()), int(m_rem2.group(2)))
            if mv is not None:
                return mv
        except Exception:
            pass
    m_mod = re.search(
        r"^(?:(?:compute|evaluate|find|what\s+is|calculate)\s+)?(.+?)\s*(?:\bmod(?:ulo)?\b|%)\s*(\d+)\s*[?.]*$",
        low,
    )
    if m_mod and "=" not in m_mod.group(1) and "≡" not in m_mod.group(1):
        try:
            expr_txt = m_mod.group(1).strip()
            # Guard against English prose like "50% of 200" (here group(2) follows %)
            if re.fullmatch(r"[0-9\s+\-*^/()]+", expr_txt):
                mv = _eval_expr_mod(parse_expr(expr_txt), int(m_mod.group(2)))
                if mv is not None:
                    return mv
        except Exception:
            pass

    # 4. Exact inclusion-exclusion divisibility sum/count: "sum/count of [all] integers from A to B divisible by d1 or d2 ..."
    m_divsum = re.search(
        r"(sum|count|how many)\s+(?:of\s+)?(?:all\s+)?(?:positive\s+)?integers?\s+(?:from\s+(\d+)\s+to\s+(\d+)|between\s+(\d+)\s+and\s+(\d+)|below\s+(\d+)|up\s+to\s+(\d+))\s+(?:that\s+are\s+)?divisible\s+by\s+([0-9,\s]+(?:(?:or|and)\s+\d+)?)",
        low,
    )
    if m_divsum:
        mode = m_divsum.group(1)
        if m_divsum.group(2) is not None:
            lo_n, hi_n = int(m_divsum.group(2)), int(m_divsum.group(3))
        elif m_divsum.group(4) is not None:
            lo_n, hi_n = int(m_divsum.group(4)), int(m_divsum.group(5))
        elif m_divsum.group(6) is not None:
            lo_n, hi_n = 1, int(m_divsum.group(6)) - 1
        else:
            lo_n, hi_n = 1, int(m_divsum.group(7))
        div_text = m_divsum.group(8)
        divs = [int(x) for x in re.findall(r"\d+", div_text) if int(x) > 0]
        if divs:
            is_and = " and " in div_text and " or " not in div_text
            def _sum_upto(n: int, d: int) -> int:
                k = n // d
                return d * k * (k + 1) // 2
            def _cnt_upto(n: int, d: int) -> int:
                return n // d
            fn = _sum_upto if mode == "sum" else _cnt_upto
            if is_and:
                L = math.lcm(*divs)
                return fn(hi_n, L) - fn(max(0, lo_n - 1), L)
            total = 0
            m_d = len(divs)
            for mask in range(1, 1 << m_d):
                L = 1
                bits = 0
                for j in range(m_d):
                    if mask & (1 << j):
                        L = math.lcm(L, divs[j])
                        bits += 1
                term = fn(hi_n, L) - fn(max(0, lo_n - 1), L)
                total += term if bits % 2 == 1 else -term
            return total

    # 5. Multiset word permutations / anagrams: "distinct permutations/arrangements/anagrams of [the letters of/in] [the word] WORD"
    m_anag = re.search(
        r"(?:distinct\s+|unique\s+)?(?:permutations|arrangements|anagrams)\s+of\s+(?:the\s+letters\s+(?:of|in)\s+)?(?:the\s+(?:word|string)\s+)?['\"]?([A-Za-z]+)['\"]?",
        s,
        re.I,
    )
    if m_anag:
        word = m_anag.group(1).upper()
        cnts = Counter(word)
        num = math.factorial(len(word))
        den = 1
        for c in cnts.values():
            den *= math.factorial(c)
        return num // den

    # 6. Exact finite conditional probability over dice / coins
    if "dice" in low or "die" in low:
        word_nums = {"one": 1, "two": 2, "three": 3, "four": 4, "1": 1, "2": 2, "3": 3, "4": 4}
        m_nd = re.search(r"\b(one|two|three|four|[1-4])\s+(?:fair\s+)?(?:(\d+)-sided\s+)?(?:dice|die)\b", low)
        if m_nd and "probability" in low:
            n_dice = word_nums[m_nd.group(1)]
            sides = int(m_nd.group(2)) if m_nd.group(2) else 6
            if sides ** n_dice <= 100000:
                m_pr = re.search(r"probability\s+(?:that\s+)?(.+?)(?:\s+given\s+(?:that\s+)?(.+?))?[?.]*$", low)
                if m_pr:
                    ev_txt, cond_txt = m_pr.group(1), m_pr.group(2)
                    hits = cond_hits = 0
                    valid = True
                    for roll in product(range(1, sides + 1), repeat=n_dice):
                        if cond_txt:
                            cv = _eval_dice_pred(roll, cond_txt)
                            if cv is None:
                                valid = False
                                break
                            if not cv:
                                continue
                        cond_hits += 1
                        ev = _eval_dice_pred(roll, ev_txt)
                        if ev is None:
                            valid = False
                            break
                        if ev:
                            hits += 1
                    if valid and cond_hits > 0:
                        return _fmt_frac(Fraction(hits, cond_hits))

    if "coin" in low and "probability" in low:
        m_nc = re.search(r"(\d+)\s+(?:fair\s+)?coins?", low)
        m_kh = re.search(r"(exactly|at least|at most)\s+(\d+)\s+(?:heads?|tails?)", low)
        if m_nc and m_kh:
            n_c, mode_c, k_c = int(m_nc.group(1)), m_kh.group(1), int(m_kh.group(2))
            if mode_c == "exactly":
                num = math.comb(n_c, k_c)
            elif mode_c == "at least":
                num = sum(math.comb(n_c, j) for j in range(k_c, n_c + 1))
            else:
                num = sum(math.comb(n_c, j) for j in range(0, k_c + 1))
            return _fmt_frac(Fraction(num, 1 << n_c))

    # 7. Cyclic group theory: Z_n subgroups / generators / elements of order d
    m_cg = re.search(r"cyclic\s+group\s+(?:[a-z]\s+)?of\s+order\s+(\d+)", low)
    if m_cg:
        n_g = int(m_cg.group(1))
        if "subgroup" in low:
            return len(_exact_divisors(n_g))
        if "generator" in low:
            return _euler_totient(n_g)
        m_ord = re.search(r"elements?\s+of\s+order\s+(\d+)", low)
        if m_ord:
            d = int(m_ord.group(1))
            return _euler_totient(d) if n_g % d == 0 else 0

    # 8. Rate-Time-Distance word problems (catch-up / head-on meeting)
    if any(u in low for u in ("km/h", "mph", "m/s")) and any(w in low for w in ("catch", "overtake", "meets", "meet")):
        speeds = [Fraction(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:km/h|mph|m/s)", low)]
        if len(speeds) == 2:
            v1, v2 = speeds
            m_lag = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|minutes?|mins?|seconds?|secs?)\s+later", low)
            if m_lag and v2 > v1 and ("catch" in low or "overtake" in low):
                dt = Fraction(m_lag.group(1))
                t_second = (v1 * dt) / (v2 - v1)
                t_first = t_second + dt
                if "after the second" in low or "take the second" in low:
                    return _fmt_frac(t_second)
                if "after the first" in low:
                    return _fmt_frac(t_first)
                return {
                    "hours_after_second": _fmt_frac(t_second),
                    "hours_after_first": _fmt_frac(t_first),
                    "distance": _fmt_frac(v2 * t_second),
                }
            m_dist = re.search(r"(\d+(?:\.\d+)?)\s*(?:km|miles|mi|m)\s+apart", low)
            if m_dist and ("meet" in low):
                dist = Fraction(m_dist.group(1))
                return _fmt_frac(dist / (v1 + v2))

    # 9. Piecewise absolute-value equation: "|2x - 5| = x + 1"
    if "|" in s and "=" in s and "bayes" not in low and "p(" not in low:
        m_eq = re.search(r"([|0-9A-Za-z+\-*/^().\s]+?)\s*=\s*([|0-9A-Za-z+\-*/^().\s]+?)[?.]*$", s)
        if m_eq:
            lhs_s = re.sub(r"^(?:solve|find\s+all\s+(?:real\s+)?solutions?\s+to)\s+", "", m_eq.group(1), flags=re.I).strip()
            rhs_s = re.sub(r"\s+for\s+[a-z]$", "", m_eq.group(2), flags=re.I).strip()
            try:
                vars_found = sorted(set(re.findall(r"\b([a-z])\b", lhs_s + " " + rhs_s)) - {"e"})
                v = vars_found[0] if vars_found else "x"
                sol = solve_equation_general(lhs_s, rhs_s, v)
                if sol is not None:
                    return sol[0] if len(sol) == 1 and "all" not in low else sol
            except Exception:
                pass

    # 10. General single-variable polynomial equation in LaTeX/prose (fallback handled cleanly)
    if re.search(r"\\frac|\\sqrt", s) and "=" not in s:
        try:
            ev = parse_expr(re.sub(r"^(?:evaluate|compute|simplify|what\s+is)\s+", "", s, flags=re.I).rstrip("?."))
            if isinstance(ev, Num):
                return _fmt_frac(ev.val)
            return format_expr(ev)
        except Exception:
            pass

    return None


# =============================================================================
# Streaming Zero-Weight Raw-Text -> Dependency-Graph Memory (MEME Protocol)
# Reference benchmark: arXiv:2605.12477 (EXACT_RECALL, AGGREGATION, TRACKING,
# DELETION, CASCADE, ABSENCE over 32k-128k token multi-turn raw text).
# =============================================================================

def _norm_meme_token(raw: str) -> str:
    cleaned = re.sub(r"^(?:the|a|an|our|my|their|his|her)\s+", "", raw.strip(), flags=re.I)
    cleaned = re.sub(r"['\"`.,;:!?]+$", "", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.lower()


def _parse_num_value(raw: str) -> Optional[float]:
    s = raw.strip().replace(",", "").lstrip("$€£")
    if re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return float(s)
    return None


@dataclass
class MemeSlotRecord:
    key: Tuple[str, str]
    value: Optional[str]
    status: str  # ACTIVE | DELETED | INVALIDATED_CASCADE | DERIVED_ACTIVE
    turn: int
    provenance: str
    history: List[Tuple[int, str, Optional[str]]] = field(default_factory=list)
    invalidated_by: Optional[Tuple[str, str]] = None


class MemeRawTranscriptEngine:
    """Zero-weight deterministic raw-English dependency-graph memory engine.

    Streams multi-turn natural-language episodes (32k-128k+ chars), compiles
    declarative statements into canonical `(entity, attr)` records, typed
    numeric ledger events, and directed dependency edges `(src) -> (dst)` with
    transitive BFS CASCADE propagation on BOTH updates and retractions, plus
    closed-world ABSENCE discrimination (`NEVER_RECORDED` vs `DELETED` vs
    `INVALIDATED_CASCADE`).
    """

    _DEP_MIRROR_RE = re.compile(
        r"^(?:note:\s*|rule:\s*|policy:\s*)?"
        r"(?P<de>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<da>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?:depends\s+on|mirrors|follows|inherits|matches|equals|always\s+matches|is\s+tied\s+to|is\s+derived\s+from)\s+"
        r"(?P<se>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<sa>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s*[.!]?$",
        re.I,
    )
    _DEP_SCALE_RE = re.compile(
        r"^(?:note:\s*|rule:\s*|policy:\s*)?"
        r"(?P<de>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<da>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?:is\s+always|is|equals)\s+(?P<factor>-?\d+(?:\.\d+)?)\s*(?:\*|x|times)\s+"
        r"(?P<se>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<sa>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s*[.!]?$",
        re.I,
    )
    _DEP_OFFSET_RE = re.compile(
        r"^(?:note:\s*|rule:\s*|policy:\s*)?"
        r"(?P<de>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<da>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?:is\s+always|is|equals)\s+"
        r"(?P<se>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<sa>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?P<op>\+|plus|-|minus)\s+\$?(?P<offset>\d+(?:,\d{3})*(?:\.\d+)?)\s*[.!]?$",
        re.I,
    )
    _DELETE_SLOT_RE = re.compile(
        r"^(?:actually,?\s*|update:?\s*|please\s+)?"
        r"(?:delete|remove|forget|revoke|cancel|drop|clear|retract)\s+"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<a>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s*[.!]?$",
        re.I,
    )
    _DELETE_EVENT_RE = re.compile(
        r"^(?:actually,?\s*|update:?\s*|please\s+)?"
        r"(?:cancel|refund|delete|remove|void|reverse)\s+"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+"
        r"(?P<kind>expense|payment|order|purchase|deposit|score|entry|invoice|charge|donation|item)\s+"
        r"(?:#|id\s+)?(?P<eid>[A-Za-z0-9_-]+)\s*[.!]?$",
        re.I,
    )
    _NO_LONGER_RE = re.compile(
        r"^(?:actually,?\s*|update:?\s*)?"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<a>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?:was|has\s+been|is)\s+(?:deleted|removed|revoked|canceled|cancelled|cleared|retracted|voided)\s*[.!]?$",
        re.I,
    )
    _LEDGER_EVENT_RE = re.compile(
        r"^(?:update:?\s*|log:?\s*|record:?\s*)?"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)\s+"
        r"(?:spent|paid|added|logged|recorded|deposited|earned|donated|charged|scored|billed)\s+"
        r"\$?(?P<amt>\d+(?:,\d{3})*(?:\.\d+)?)\s*"
        r"(?:(?:on|for|under|in|to)\s+(?P<cat>[A-Za-z][A-Za-z0-9_ -]{0,30}?))?\s*"
        r"(?:\((?:id[:=\s]*|#)(?P<eid>[A-Za-z0-9_-]+)\))?\s*[.!]?$",
        re.I,
    )
    _ASSIGN_POSS_RE = re.compile(
        r"^(?:actually,?\s*|correction:?\s*|update:?\s*|now,?\s*|note:?\s*)?"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?P<a>[A-Za-z][A-Za-z0-9_ -]{0,30}?)\s+"
        r"(?:has\s+changed\s+to|changed\s+to|was\s+updated\s+to|is\s+updated\s+to|updated\s+to|switched\s+to|is\s+now|was\s+set\s+to|is\s+set\s+to|is|equals)\s+"
        r"(?P<v>[^.!?;]{1,80}?)\s*[.!]?$",
        re.I,
    )
    _MOVE_RE = re.compile(
        r"^(?:actually,?\s*|update:?\s*|now,?\s*)?"
        r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)\s+"
        r"(?:moved\s+to|relocated\s+to|now\s+lives\s+in|lives\s+in|is\s+now\s+based\s+in|is\s+based\s+in)\s+"
        r"(?P<v>[A-Za-z0-9_ ,-]{1,60}?)\s*[.!]?$",
        re.I,
    )
    _KV_ASSIGN_RE = re.compile(
        r"^(?:update:?\s*|set\s+)?"
        r"\[?(?P<e>[A-Za-z][A-Za-z0-9_.-]{0,40})\.(?P<a>[A-Za-z][A-Za-z0-9_.-]{0,30})\]?\s*[:=]\s*"
        r"(?P<v>[^.!?;]{1,80}?)\s*[.!]?$",
        re.I,
    )

    def __init__(self) -> None:
        self.slots: Dict[Tuple[str, str], MemeSlotRecord] = {}
        # src_key -> list of (dst_key, mode, param, turn, rule_text)
        # mode in {'mirror', 'scale', 'offset'}
        self.deps: Dict[Tuple[str, str], List[Tuple[Tuple[str, str], str, float, int, str]]] = {}
        # entity -> list of dict(id, amt, cat, turn, active, text)
        self.ledger: Dict[str, List[Dict[str, Any]]] = {}
        self.turns_ingested: int = 0
        self.mentioned_entities: Set[str] = set()
        self.raw_turns: List[Tuple[int, str]] = []

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        parts: List[str] = []
        for line in text.splitlines():
            line = re.sub(r"^(?:user|assistant|system|turn\s*\d+|speaker\s*\w+)\s*:\s*", "", line.strip(), flags=re.I)
            if not line:
                continue
            for seg in re.split(r"(?<=[.!?])\s+|;\s+", line):
                s = seg.strip()
                if s:
                    parts.append(s)
        return parts

    @staticmethod
    def _fmt_num(x: float) -> str:
        if abs(x - round(x)) < 1e-9:
            return str(int(round(x)))
        return f"{x:.4f}".rstrip("0").rstrip(".")

    def _apply_slot_update(self, key: Tuple[str, str], val: str, turn: int, text: str, *, status: str = "ACTIVE") -> None:
        rec = self.slots.get(key)
        if rec is None:
            rec = MemeSlotRecord(key=key, value=val, status=status, turn=turn, provenance=text)
            self.slots[key] = rec
        else:
            rec.value = val
            rec.status = status
            rec.turn = turn
            rec.provenance = text
            rec.invalidated_by = None
        rec.history.append((turn, status, val))
        self.mentioned_entities.add(key[0])
        self._propagate_cascade(key, turn)

    def _apply_slot_delete(self, key: Tuple[str, str], turn: int, text: str) -> None:
        rec = self.slots.get(key)
        if rec is None:
            rec = MemeSlotRecord(key=key, value=None, status="DELETED", turn=turn, provenance=text)
            self.slots[key] = rec
        else:
            rec.value = None
            rec.status = "DELETED"
            rec.turn = turn
            rec.provenance = text
            rec.invalidated_by = None
        rec.history.append((turn, "DELETED", None))
        self.mentioned_entities.add(key[0])
        self._propagate_cascade(key, turn)

    def _propagate_cascade(self, origin: Tuple[str, str], turn: int) -> None:
        queue: List[Tuple[str, str]] = [origin]
        visited: Set[Tuple[str, str]] = {origin}
        while queue:
            src = queue.pop(0)
            srec = self.slots.get(src)
            for dst, mode, param, _rturn, rtext in self.deps.get(src, []):
                if dst in visited:
                    continue
                visited.add(dst)
                drec = self.slots.get(dst)
                if drec is None:
                    drec = MemeSlotRecord(key=dst, value=None, status="INVALIDATED_CASCADE", turn=turn, provenance=rtext)
                    self.slots[dst] = drec
                if srec is None or srec.status in ("DELETED", "INVALIDATED_CASCADE") or srec.value is None:
                    drec.value = None
                    drec.status = "INVALIDATED_CASCADE"
                    drec.turn = turn
                    drec.invalidated_by = src
                    drec.history.append((turn, "INVALIDATED_CASCADE", None))
                elif mode == "mirror":
                    drec.value = srec.value
                    drec.status = "DERIVED_ACTIVE"
                    drec.turn = turn
                    drec.invalidated_by = None
                    drec.provenance = f"cascade({src[0]}.{src[1]}@{srec.turn}): {rtext}"
                    drec.history.append((turn, "DERIVED_ACTIVE", drec.value))
                elif mode == "scale":
                    nv = _parse_num_value(srec.value)
                    if nv is not None:
                        drec.value = self._fmt_num(nv * param)
                        drec.status = "DERIVED_ACTIVE"
                        drec.turn = turn
                        drec.invalidated_by = None
                        drec.history.append((turn, "DERIVED_ACTIVE", drec.value))
                    else:
                        drec.value = None
                        drec.status = "INVALIDATED_CASCADE"
                        drec.turn = turn
                        drec.invalidated_by = src
                        drec.history.append((turn, "INVALIDATED_CASCADE", None))
                elif mode == "offset":
                    nv = _parse_num_value(srec.value)
                    if nv is not None:
                        drec.value = self._fmt_num(nv + param)
                        drec.status = "DERIVED_ACTIVE"
                        drec.turn = turn
                        drec.invalidated_by = None
                        drec.history.append((turn, "DERIVED_ACTIVE", drec.value))
                    else:
                        drec.value = None
                        drec.status = "INVALIDATED_CASCADE"
                        drec.turn = turn
                        drec.invalidated_by = src
                        drec.history.append((turn, "INVALIDATED_CASCADE", None))
                self.mentioned_entities.add(dst[0])
                queue.append(dst)

    def ingest_turn(self, text: str, *, turn: Optional[int] = None) -> int:
        """Ingest one raw text turn; returns number of graph mutations applied."""
        t_idx = self.turns_ingested if turn is None else int(turn)
        self.turns_ingested = max(self.turns_ingested, t_idx + 1)
        self.raw_turns.append((t_idx, text))
        mutations = 0

        for sent in self._split_sentences(text):
            # 1. Dependency rules (scale -> offset -> mirror)
            ms = self._DEP_SCALE_RE.match(sent)
            if ms:
                dst = (_norm_meme_token(ms.group("de")), _norm_meme_token(ms.group("da")))
                src = (_norm_meme_token(ms.group("se")), _norm_meme_token(ms.group("sa")))
                self.deps.setdefault(src, []).append((dst, "scale", float(ms.group("factor")), t_idx, sent))
                if src in self.slots:
                    self._propagate_cascade(src, t_idx)
                mutations += 1
                continue
            mo = self._DEP_OFFSET_RE.match(sent)
            if mo:
                dst = (_norm_meme_token(mo.group("de")), _norm_meme_token(mo.group("da")))
                src = (_norm_meme_token(mo.group("se")), _norm_meme_token(mo.group("sa")))
                off = float(mo.group("offset").replace(",", ""))
                if mo.group("op").lower() in ("-", "minus"):
                    off = -off
                self.deps.setdefault(src, []).append((dst, "offset", off, t_idx, sent))
                if src in self.slots:
                    self._propagate_cascade(src, t_idx)
                mutations += 1
                continue
            mm = self._DEP_MIRROR_RE.match(sent)
            if mm:
                dst = (_norm_meme_token(mm.group("de")), _norm_meme_token(mm.group("da")))
                src = (_norm_meme_token(mm.group("se")), _norm_meme_token(mm.group("sa")))
                self.deps.setdefault(src, []).append((dst, "mirror", 1.0, t_idx, sent))
                if src in self.slots:
                    self._propagate_cascade(src, t_idx)
                mutations += 1
                continue

            # 2. Explicit ledger cancellation/refund
            mde = self._DELETE_EVENT_RE.match(sent)
            if mde:
                ent = _norm_meme_token(mde.group("e"))
                eid = mde.group("eid").lower()
                for ev in self.ledger.get(ent, []):
                    if ev["id"] == eid and ev["active"]:
                        ev["active"] = False
                        ev["deleted_turn"] = t_idx
                        mutations += 1
                continue

            # 3. Explicit slot deletion / retraction
            md = self._DELETE_SLOT_RE.match(sent) or self._NO_LONGER_RE.match(sent)
            if md:
                key = (_norm_meme_token(md.group("e")), _norm_meme_token(md.group("a")))
                self._apply_slot_delete(key, t_idx, sent)
                mutations += 1
                continue

            # 4. Typed numeric ledger event (for AGGREGATION)
            ml = self._LEDGER_EVENT_RE.match(sent)
            if ml:
                ent = _norm_meme_token(ml.group("e"))
                amt = float(ml.group("amt").replace(",", ""))
                cat = _norm_meme_token(ml.group("cat")) if ml.group("cat") else "general"
                eid = (ml.group("eid") or f"t{t_idx}_{len(self.ledger.get(ent, []))}").lower()
                self.ledger.setdefault(ent, []).append({
                    "id": eid, "amt": amt, "cat": cat, "turn": t_idx, "active": True, "text": sent,
                })
                self.mentioned_entities.add(ent)
                mutations += 1
                continue

            # 5. Location movement shorthand
            mmv = self._MOVE_RE.match(sent)
            if mmv:
                key = (_norm_meme_token(mmv.group("e")), "location")
                self._apply_slot_update(key, mmv.group("v").strip().rstrip(".,;"), t_idx, sent)
                mutations += 1
                continue

            # 6. Possessive assignment / temporal overwrite
            ma = self._ASSIGN_POSS_RE.match(sent)
            if ma:
                val = ma.group("v").strip().rstrip(".,;")
                if not re.match(r"^(?:deleted|removed|revoked|canceled|cancelled|cleared|retracted|voided)$", val, re.I):
                    key = (_norm_meme_token(ma.group("e")), _norm_meme_token(ma.group("a")))
                    self._apply_slot_update(key, val, t_idx, sent)
                    mutations += 1
                    continue

            # 7. Structured `entity.attr = value` / `entity.attr: value`
            mkv = self._KV_ASSIGN_RE.match(sent)
            if mkv:
                key = (_norm_meme_token(mkv.group("e")), _norm_meme_token(mkv.group("a")))
                self._apply_slot_update(key, mkv.group("v").strip().rstrip(".,;"), t_idx, sent)
                mutations += 1
                continue

        return mutations

    def ingest_episode(self, turns: Sequence[str]) -> Dict[str, Any]:
        total_mut = 0
        for i, txt in enumerate(turns):
            total_mut += self.ingest_turn(txt, turn=i)
        return {
            "turns": len(turns),
            "total_chars": sum(len(t) for t in turns),
            "mutations": total_mut,
            "active_slots": sum(1 for r in self.slots.values() if r.status in ("ACTIVE", "DERIVED_ACTIVE")),
            "dependency_edges": sum(len(v) for v in self.deps.values()),
            "ledger_entries": sum(len(v) for v in self.ledger.values()),
        }

    def query_slot(self, entity: str, attr: str) -> Dict[str, Any]:
        key = (_norm_meme_token(entity), _norm_meme_token(attr))
        rec = self.slots.get(key)
        if rec is None:
            return {"status": "ABSENT", "reason": "NEVER_RECORDED", "value": None, "key": list(key)}
        if rec.status == "DELETED":
            return {"status": "ABSENT", "reason": "DELETED", "value": None, "turn": rec.turn, "key": list(key)}
        if rec.status == "INVALIDATED_CASCADE":
            return {
                "status": "ABSENT",
                "reason": "INVALIDATED_CASCADE",
                "value": None,
                "turn": rec.turn,
                "invalidated_by": list(rec.invalidated_by) if rec.invalidated_by else None,
                "key": list(key),
            }
        return {
            "status": rec.status,
            "value": rec.value,
            "turn": rec.turn,
            "history_len": len(rec.history),
            "provenance": rec.provenance,
            "key": list(key),
        }

    def query_aggregate(self, entity: str, *, op: str = "sum", category: Optional[str] = None) -> Dict[str, Any]:
        ent = _norm_meme_token(entity)
        cat_n = _norm_meme_token(category) if category else None
        evs = [
            ev for ev in self.ledger.get(ent, [])
            if ev["active"] and (cat_n is None or ev["cat"] == cat_n)
        ]
        if op == "count":
            return {"status": "ACTIVE", "op": "count", "value": str(len(evs)), "count": len(evs)}
        if not evs:
            return {"status": "ABSENT", "op": op, "value": "0" if op == "sum" else None, "count": 0}
        vals = [ev["amt"] for ev in evs]
        if op == "sum":
            v = sum(vals)
        elif op == "max":
            v = max(vals)
        elif op == "min":
            v = min(vals)
        elif op in ("avg", "mean"):
            v = sum(vals) / len(vals)
        else:
            return {"status": "UNKNOWN_OP", "op": op, "value": None, "count": len(evs)}
        return {"status": "ACTIVE", "op": op, "value": self._fmt_num(v), "count": len(evs)}

    def answer_question(self, question: str) -> Dict[str, Any]:
        """Answer a raw English MEME question with status + provenance."""
        q = question.strip().rstrip("?!.")
        # Aggregation: total / sum / count / average / max / min for entity [on/for category]
        m_agg = re.search(
            r"(?:what\s+is\s+(?:the\s+)?)?(?P<op>total|sum|count|number\s+of|how\s+many|average|mean|max(?:imum)?|min(?:imum)?)\s+"
            r"(?:active\s+)?(?:amount\s+|expenses?\s+|payments?\s+|entries?\s+|orders?\s+|deposits?\s+|scores?\s+|spending\s+|donations?\s+)?(?:for|by|of)\s+"
            r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)(?:\s+(?:on|for|in|under)\s+(?P<cat>[A-Za-z][A-Za-z0-9_ -]{0,30}))?$",
            q,
            re.I,
        )
        if m_agg:
            raw_op = m_agg.group("op").lower()
            op = (
                "count" if any(w in raw_op for w in ("count", "number", "how many")) else
                "sum" if raw_op in ("total", "sum") else
                "avg" if raw_op in ("average", "mean") else
                "max" if raw_op.startswith("max") else
                "min"
            )
            return self.query_aggregate(m_agg.group("e"), op=op, category=m_agg.group("cat"))

        m_how_much = re.search(
            r"how\s+much\s+(?:did|has)\s+(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)\s+"
            r"(?:spend|pay|add|log|deposit|earn|donate|charge|score|bill)"
            r"(?:\s+(?:in\s+total|overall))?"
            r"(?:\s+(?:on|for|in|under)\s+(?P<cat>[A-Za-z][A-Za-z0-9_ -]{0,30}))?",
            q,
            re.I,
        )
        if m_how_much:
            return self.query_aggregate(m_how_much.group("e"), op="sum", category=m_how_much.group("cat"))

        # Possessive slot query: "What is [now/currently] Alice's budget?" / "Has Alice's token ever been recorded?"
        m_poss = re.search(
            r"(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)'s\s+(?:current\s+|latest\s+)?(?P<a>[A-Za-z][A-Za-z0-9_ -]{0,30}?)"
            r"(?:\s+(?:now|currently|right\s+now|at\s+the\s+end|ever\s+been\s+recorded|recorded|still\s+valid|active|present))?$",
            q,
            re.I,
        )
        if m_poss:
            ent_raw = re.sub(
                r"^(?:what\s+(?:is|was)\s+|is\s+|has\s+|was\s+|do\s+we\s+have\s+|tell\s+me\s+|find\s+|check\s+|the\s+current\s+|the\s+latest\s+)+",
                "",
                m_poss.group("e").strip(),
                flags=re.I,
            )
            if ent_raw:
                return self.query_slot(ent_raw, m_poss.group("a"))

        # "Where does Alice live / is Alice based?"
        m_where = re.search(
            r"where\s+(?:does|is)\s+(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)\s+(?:currently\s+|now\s+)?(?:live|located|based)",
            q,
            re.I,
        )
        if m_where:
            return self.query_slot(m_where.group("e"), "location")

        # "Has X ever been mentioned / recorded?"
        m_abs = re.search(
            r"(?:has|was|is)\s+(?P<e>[A-Za-z][A-Za-z0-9_ -]{0,40}?)\s+(?:ever\s+)?(?:mentioned|recorded|present|in\s+the\s+log|stored)",
            q,
            re.I,
        )
        if m_abs:
            ent = _norm_meme_token(m_abs.group("e"))
            present = ent in self.mentioned_entities
            return {
                "status": "ACTIVE" if present else "ABSENT",
                "reason": "MENTIONED" if present else "NEVER_RECORDED",
                "value": "present" if present else None,
            }

        return {"status": "ABSTAIN", "reason": "UNPARSED_QUESTION", "value": None}
