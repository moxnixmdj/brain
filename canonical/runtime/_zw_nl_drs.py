"""Zero-weight Compositional English DRS Coreference, Morphology, Passive & Horn Reasoner.

Extends `ZeroWeightCCGParser` beyond 1-word single-clause templates:
  - Deterministic morphological lemmatizer (irregular verbs + regular -s/-ed/-ing/-en)
  - Multi-word NP chunking & short-name aliasing ("Dr. Elena Vance" <-> "elena")
  - Discourse Representation Structure (DRS) salience stack:
      * Pronouns (`he`, `she`, `it`, `they`, `him`, `her`, `them`, `its`, `their`)
      * Ordinal anaphors (`the former`, `the latter`)
  - Multi-word passive -> active normalization
    ("The primary database cluster was migrated by the security team"
     -> ("migrate", "security_team", "primary_database_cluster"))
  - Subordinate & relative clauses (`Although ... , ...`, `Because ... , ...`,
    `X, who <VP>, <VP>`, `, which <VP>`, coordinated VPs `X leads Y and holds Z`)
  - Conjunctive & modal universal Horn rules
    ("Every leader with root access can deploy services"
     -> ∀x: is(x, leader) ∧ has(x, root_access) -> can_deploy(x, services))
  - General English agentive noun derivation (`leads(x, _) -> is(x, leader)`, etc.)
  - Arbitrary-length polar, Wh-, and `What is the <prop> of <entity>?` QA backed by
    both `FirstOrderAGMMemory` and the lossless `StructuredWorldKB`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from canonical.runtime._zw_world_kb import get_default_world_kb

_DETERMINERS = frozenset({"the", "a", "an", "this", "that", "these", "those", "some", "any"})
_TITLES = frozenset({"dr", "mr", "mrs", "ms", "prof", "sir", "rev", "capt", "gen", "st"})
_STOP_ADJ_SKIP = frozenset({"very", "also", "still", "always", "currently", "already", "now", "recently", "often"})

_IRREGULAR_VERBS: Dict[str, str] = {
    "was": "be", "were": "be", "is": "be", "are": "be", "am": "be", "been": "be", "being": "be",
    "has": "have", "had": "have", "having": "have",
    "does": "do", "did": "do", "done": "do",
    "led": "lead", "leads": "lead", "leading": "lead",
    "held": "hold", "holds": "hold", "holding": "hold",
    "wrote": "write", "written": "write", "writes": "write",
    "built": "build", "builds": "build",
    "made": "make", "makes": "make",
    "ran": "run", "runs": "run",
    "sent": "send", "sends": "send",
    "lent": "lend", "lends": "lend",
    "bent": "bend", "bends": "bend",
    "spent": "spend", "spends": "spend",
    "brought": "bring", "brings": "bring",
    "read": "read", "reads": "read",
    "gave": "give", "given": "give", "gives": "give",
    "took": "take", "taken": "take", "takes": "take",
    "saw": "see", "seen": "see", "sees": "see",
    "knew": "know", "known": "know", "knows": "know",
    "found": "find", "finds": "find",
    "kept": "keep", "keeps": "keep",
    "left": "leave", "leaves": "leave",
    "told": "tell", "tells": "tell",
    "bought": "buy", "buys": "buy",
    "sold": "sell", "sells": "sell",
    "broke": "break", "broken": "break", "breaks": "break",
    "chose": "choose", "chosen": "choose", "chooses": "choose",
    "drove": "drive", "driven": "drive", "drives": "drive",
    "drew": "draw", "drawn": "draw", "draws": "draw",
    "spoke": "speak", "spoken": "speak", "speaks": "speak",
    "won": "win", "wins": "win",
    "lost": "lose", "loses": "lose",
    "taught": "teach", "teaches": "teach",
    "caught": "catch", "catches": "catch",
    "paid": "pay", "pays": "pay",
    "set": "set", "sets": "set",
    "put": "put", "puts": "put",
    "cut": "cut", "cuts": "cut",
    "got": "get", "gotten": "get", "gets": "get",
    "became": "become", "becomes": "become",
    "began": "begin", "begun": "begin", "begins": "begin",
    "designed": "design", "migrated": "migrate", "created": "create",
    "developed": "develop", "managed": "manage", "deployed": "deploy",
    "authored": "author", "approved": "approve", "reviewed": "review",
    "audited": "audit", "founded": "found", "invented": "invent",
    "discovered": "discover", "fixed": "fix", "patched": "patch",
    "updated": "update", "deleted": "delete", "archived": "archive",
    "encrypted": "encrypt", "signed": "sign", "verified": "verify",
    "trained": "train", "compiled": "compile", "executed": "execute",
    "launched": "launch", "tested": "test", "merged": "merge",
    "owned": "own", "mentored": "mentor", "trusted": "trust",
    "accessed": "access", "blocked": "block", "revoked": "revoke",
    "installed": "install", "configured": "configure", "restarted": "restart",
}

_POSSESSION_VERBS = frozenset({"have", "hold", "possess", "carry", "retain", "own"})

_CONJ_RULE_PREFIX = "forall_conj:"



def _alpha_words(text: str) -> List[str]:
    out: List[str] = []
    cur: List[str] = []
    for ch in text:
        if "a" <= ch <= "z":
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur.clear()
    if cur:
        out.append("".join(cur))
    return out


def _has_neg_tok(low_text: str) -> bool:
    if "did not" in low_text or "were not" in low_text or "didn't" in low_text or "wasn't" in low_text:
        return True
    return any(w in ("not", "never", "no") for w in _alpha_words(low_text))

def lemmatize_verb(word: str) -> str:
    w = "".join(ch for ch in word.lower() if "a" <= ch <= "z")
    if not w:
        return w
    if w in _IRREGULAR_VERBS:
        return _IRREGULAR_VERBS[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ied") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 4:
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        return w[:-1]
    if w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        if len(stem) >= 2 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if stem.endswith(("at", "iz", "ut", "iv", "ag", "ur", "or", "ud", "ad", "id", "od", "et", "ov", "os", "as", "nc", "rc", "rg", "pl", "bl", "tl", "dl", "kl", "gl", "av", "ev", "lv", "rv", "us", "dg", "ng", "rs", "ac", "uc", "ak", "am", "om", "op", "ir")):
            return stem + "e"
        return stem
    if w.endswith("ing") and len(w) > 5:
        stem = w[:-3]
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            return stem[:-1]
        return stem
    return w


def lemmatize_noun(word: str) -> str:
    w = "".join(ch for ch in word.lower() if ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_")
    if not w:
        return w
    if w in ("has", "is", "was", "this", "access", "boss", "class", "pass", "status", "bus", "gas", "series", "species"):
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 4:
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        return w[:-1]
    return w


def verb_to_agent_noun(lemma: str) -> Optional[str]:
    """Derive standard English agent noun from a transitive action verb lemma."""
    irregular = {
        "lead": "leader", "manage": "manager", "write": "writer", "build": "builder",
        "create": "creator", "design": "designer", "develop": "developer",
        "own": "owner", "author": "author", "mentor": "mentor", "audit": "auditor",
        "review": "reviewer", "approve": "approver", "teach": "teacher",
        "supervise": "supervisor", "direct": "director", "found": "founder",
        "invent": "inventor", "operate": "operator", "edit": "editor",
        "administer": "administrator", "maintain": "maintainer", "deploy": "deployer",
        "govern": "governor", "command": "commander", "chair": "chair",
    }
    if lemma in irregular:
        return irregular[lemma]
    if len(lemma) >= 4 and lemma.isalpha() and lemma not in ("be", "have", "do", "hold", "get"):
        return lemma + ("r" if lemma.endswith("e") else "er")
    return None


def norm_np(phrase: str) -> str:
    """Zero-regex normalizer mapping an English NP to a canonical underscore identifier."""
    from canonical.runtime._zw_accel import lex_alnum_lower

    p = phrase.strip().strip(".,;:?!'\"")
    toks = lex_alnum_lower(p)
    while toks and toks[0] in _DETERMINERS:
        toks.pop(0)
    while toks and toks[0] in _STOP_ADJ_SKIP:
        toks.pop(0)
    if not toks:
        return ""
    return "_".join(toks)


def _strip_titles_np(norm_id: str) -> str:
    parts = norm_id.split("_")
    while parts and parts[0] in _TITLES:
        parts.pop(0)
    return "_".join(parts) if parts else norm_id


def _canonical_pred(v_lemma: str) -> str:
    if v_lemma == "be":
        return "is"
    if v_lemma == "have":
        return "has"
    return v_lemma


_NON_ENTITY_TOKENS = frozenset({
    "down", "up", "off", "out", "in", "on", "away", "back", "over", "under",
    "last_week", "next_week", "today", "yesterday", "tomorrow", "event", "_intrans",
})
_INANIMATE_SUFFIXES = (
    "_team", "_group", "_cluster", "_system", "_service", "_department", "_project", "_lab", "_org",
)


class _DRSEntityStack:
    """Salience-ordered discourse entity tracker with alias resolution & former/latter."""

    def __init__(self) -> None:
        self.entities: List[str] = []           # introduction / recency order (latest last)
        self.pair_recent: List[str] = []        # most recent distinct entities for former/latter
        self.last_subject: Optional[str] = None
        self.last_inanimate: Optional[str] = None  # discourse patient / non-agent referent for "it"
        self.last_plural: List[str] = []        # Phase K3: coordinated entities for plural "they"/"them"
        self.aliases: Dict[str, str] = {}       # short alias -> canonical entity id

    def _gender_score(self, ent: str, own_set: frozenset[str], opp_set: frozenset[str]) -> int:
        """+1 if `ent` or any proper-name part is in `own_set`, -1 if in `opp_set` or inanimate, else 0."""
        if not ent or ent in _NON_ENTITY_TOKENS or ent == self.last_inanimate or ent.endswith(_INANIMATE_SUFFIXES):
            return -1
        parts = _strip_titles_np(ent).split("_")
        if ent in own_set or any(p in own_set for p in parts):
            return 1
        if ent in opp_set or any(p in opp_set for p in parts):
            return -1
        return 0

    def register(self, raw_np: str, *, is_subject: bool = False, is_patient: bool = False) -> str:
        low_clean = " ".join(raw_np.strip().lower().strip(".,;:?!").split())
        if low_clean in ("the former", "former", "the latter", "latter", "he", "she", "they", "it", "him", "her", "them"):
            resolved = self.resolve_ref(raw_np)
            if is_subject and resolved:
                self.last_subject = resolved
            if is_patient and resolved:
                self.last_inanimate = resolved
            return resolved
        eid = norm_np(raw_np)
        if not eid:
            return ""
        if eid in _NON_ENTITY_TOKENS:
            return eid
        # Resolve through existing alias if known
        if eid in self.aliases:
            eid = self.aliases[eid]
        else:
            # Register proper-noun short aliases (e.g. "dr_elena_vance" -> "elena", "vance", "elena_vance")
            stripped = _strip_titles_np(eid)
            parts = stripped.split("_")
            if stripped != eid:
                self.aliases.setdefault(stripped, eid)
            # Only register first/last token aliases if phrase looks like a capitalized named entity
            cap_words = [
                w.strip(".,;:?!'\"()") for w in raw_np.split()
                if len(w.strip(".,;:?!'\"()")) >= 2 and w.strip(".,;:?!'\"()")[0].isupper()
            ]
            if len(parts) >= 2 and len(cap_words) >= 2:
                for p in parts:
                    if p not in _TITLES and p not in _DETERMINERS and p not in ("team", "group", "cluster", "system", "service", "department", "project", "lab"):
                        self.aliases.setdefault(p, eid)
        if eid in self.entities:
            self.entities.remove(eid)
        self.entities.append(eid)
        if not self.pair_recent or self.pair_recent[-1] != eid:
            self.pair_recent = [x for x in self.pair_recent if x != eid] + [eid]
        if is_subject:
            self.last_subject = eid
        if is_patient or raw_np.strip().lower().startswith(("the ", "a ", "an ", "this ", "that ")) or eid.endswith(_INANIMATE_SUFFIXES):
            self.last_inanimate = eid
        return eid

    def resolve_ref(self, raw_np: str) -> str:
        low_clean = " ".join(raw_np.strip().lower().strip(".,;:?!").split())
        if low_clean in ("the former", "former") and len(self.pair_recent) >= 2:
            return self.pair_recent[-2]
        if low_clean in ("the latter", "latter") and len(self.pair_recent) >= 1:
            return self.pair_recent[-1]
        if low_clean == "it":
            if self.last_inanimate:
                return self.last_inanimate
            if self.last_subject:
                return self.last_subject
            if self.entities:
                return self.entities[-1]
        if low_clean in ("he", "him"):
            if self.last_subject and self._gender_score(self.last_subject, _MASC_REFS, _FEM_REFS) >= 0:
                return self.last_subject
            for ent in reversed(self.entities):
                if self._gender_score(ent, _MASC_REFS, _FEM_REFS) > 0:
                    return ent
            for ent in reversed(self.entities):
                if self._gender_score(ent, _MASC_REFS, _FEM_REFS) >= 0:
                    return ent
            if self.last_subject:
                return self.last_subject
            if self.entities:
                return self.entities[-1]
        if low_clean in ("she", "her"):
            if self.last_subject and self._gender_score(self.last_subject, _FEM_REFS, _MASC_REFS) >= 0:
                return self.last_subject
            for ent in reversed(self.entities):
                if self._gender_score(ent, _FEM_REFS, _MASC_REFS) > 0:
                    return ent
            for ent in reversed(self.entities):
                if self._gender_score(ent, _FEM_REFS, _MASC_REFS) >= 0:
                    return ent
            if self.last_subject:
                return self.last_subject
            if self.entities:
                return self.entities[-1]
        if low_clean in ("they", "them"):
            if self.last_subject:
                return self.last_subject
            if self.entities:
                return self.entities[-1]
        nid = norm_np(raw_np)
        return self.aliases.get(nid, nid)


_MASC_REFS = frozenset({
    "bob", "dave", "david", "john", "james", "mike", "michael", "tom", "thomas",
    "dan", "daniel", "paul", "mark", "luke", "jack", "sam", "ben", "alex",
    "charlie", "frank", "george", "henry", "ivan", "kevin", "leo", "max",
    "nick", "oscar", "peter", "robert", "steve", "tim", "victor", "will", "adam",
    "man", "boy", "father", "dad", "brother", "son", "uncle", "husband", "king",
    "prince", "actor", "waiter", "policeman", "gentleman", "grandfather", "guy",
})

_FEM_REFS = frozenset({
    "alice", "carol", "eve", "anna", "anne", "beth", "claire", "diana", "elena",
    "emily", "emma", "fiona", "grace", "hannah", "helen", "irene", "jane", "julia",
    "kate", "karen", "laura", "linda", "lisa", "lucy", "maria", "mary", "megan",
    "nina", "olivia", "paula", "rachel", "sarah", "sara", "sophia", "susan", "zoe",
    "woman", "girl", "mother", "mom", "sister", "daughter", "aunt", "wife", "queen",
    "princess", "actress", "waitress", "lady", "grandmother",
})


_ABBREV_DOTS = ("dr.", "mr.", "mrs.", "ms.", "prof.", "st.", "sr.", "jr.", "vs.", "e.g.", "i.e.")

# Phase K3: Compact GL-VerbNet / FrameNet transfer & inverse valency tables (0 neural weights, 0 regex!)
_VERBNET_TRANSFER_VERBS = frozenset({
    "give", "grant", "send", "hand", "assign", "award", "issue",
    "transfer", "deliver", "pass", "lend", "sell", "provide", "supply",
})
_VERBNET_INVERSE_FRAMES: Dict[str, str] = {
    "precede": "follow",
    "preced": "follow",
    "follow": "precede",
    "contain": "inside",
    "inside": "contain",
    "mentor": "mentored_by",
    "supervise": "supervised_by",
    "supervis": "supervised_by",
    "manage": "managed_by",
    "manag": "managed_by",
    "lead": "led_by",
    "own": "owned_by",
    "employ": "employed_by",
}


def linearize_fact_english(
    subj: str,
    pred: str,
    obj: Optional[str] = None,
    *,
    neg: bool = False,
    tense: str = "present",
) -> str:
    """Phase K3: Grammatical-Framework (GF) style concrete English linearizer (0 weights, 0 regex).

    Maps an abstract `(subj, pred, obj)` meaning tuple back to clean grammatical English.
    """
    s_txt = subj.replace("_", " ").strip()
    if s_txt and s_txt[0].islower():
        s_txt = s_txt[0].upper() + s_txt[1:]
    p_clean = pred.strip().lower()
    if p_clean.startswith("not:"):
        neg = True
        p_clean = p_clean[4:]
    p_clean = p_clean.replace("_", " ")
    o_txt = "" if (not obj or obj in ("_intrans", "event")) else obj.replace("_", " ").strip()

    if p_clean in ("is", "is a", "type", "isa"):
        cop = "was" if tense == "past" else "is"
        pol = " not" if neg else ""
        art = ""
        if o_txt and not o_txt.startswith(("a ", "an ", "the ")) and not o_txt.endswith("s"):
            art = "an " if o_txt[0].lower() in "aeiou" else "a "
        return f"{s_txt} {cop}{pol} {art}{o_txt}." if o_txt else f"{s_txt} {cop}{pol}."
    if p_clean == "has":
        if neg:
            aux = "did not have" if tense == "past" else "does not have"
            return f"{s_txt} {aux} {o_txt}.".replace(" .", ".")
        v = "had" if tense == "past" else "has"
        return f"{s_txt} {v} {o_txt}.".replace(" .", ".")
    if p_clean.startswith("can "):
        base = p_clean[4:].strip()
        aux = "cannot" if neg else "can"
        return f"{s_txt} {aux} {base}{(' ' + o_txt) if o_txt else ''}."
    if neg:
        aux = "did not" if tense == "past" else "does not"
        return f"{s_txt} {aux} {p_clean}{(' ' + o_txt) if o_txt else ''}."
    if tense == "past":
        v = p_clean + ("d" if p_clean.endswith("e") else "ed")
    elif p_clean.endswith(("s", "x", "z", "ch", "sh")):
        v = p_clean + "es"
    elif p_clean.endswith("y") and len(p_clean) > 1 and p_clean[-2] not in "aeiou":
        v = p_clean[:-1] + "ies"
    else:
        v = p_clean + "s"
    return f"{s_txt} {v}{(' ' + o_txt) if o_txt else ''}."


def linearize_drs_english(
    facts: Sequence[Tuple[str, str, Optional[str]]],
    *,
    connective: str = "and",
    tense: str = "present",
) -> str:
    """Phase L3: Multi-clause GF-style compositional English realization (0 weights, 0 regex)."""
    clauses = [
        linearize_fact_english(s, p, o, tense=tense).rstrip(".")
        for s, p, o in facts
        if s and p
    ]
    if not clauses:
        return ""
    if len(clauses) == 1:
        return clauses[0] + "."
    if len(clauses) == 2:
        c2 = clauses[1][0].lower() + clauses[1][1:] if len(clauses[1]) > 1 and not clauses[1].split()[0].isupper() else clauses[1]
        return f"{clauses[0]}, {connective} {c2}."
    head = "; ".join(clauses[:-1])
    last = clauses[-1]
    return f"{head}; {connective} {last[0].lower() + last[1:] if len(last) > 1 else last}."


def _try_ingest_ditransitive(cl: str, memory: Any, stack: _DRSEntityStack) -> bool:
    """Zero-regex GL-VerbNet ditransitive alternation parser + transfer subevent postcondition:
      - Prepositional: `Alice gave the key to Bob`
      - Double-object: `Alice gave Bob the key`
    Emits `(agent, verb, theme)`, `(recipient, 'receive', theme)`, and postcondition
    `(recipient, 'has', theme)` unless negated!
    """
    words = [w.strip(",;:?!") for w in cl.strip().split() if w.strip(",;:?!")]
    if len(words) < 4:
        return False
    # Skip quantified / conditional / question clauses
    if words[0].lower() in ("every", "all", "no", "some", "only", "if", "not", "before", "after", "who", "what", "does", "did", "is", "are", "can"):
        return False
    neg = False
    v_idx = -1
    v_lemma = ""
    for i in range(1, min(len(words) - 1, 5)):
        wl = words[i].lower()
        if wl in ("did", "does", "do") and i + 1 < len(words) and words[i + 1].lower() == "not":
            neg = True
            continue
        if wl in ("didn't", "doesn't", "never", "not"):
            neg = True
            continue
        lem = lemmatize_verb(wl)
        if lem in _VERBNET_TRANSFER_VERBS or (lem + "e") in _VERBNET_TRANSFER_VERBS:
            v_idx = i
            v_lemma = lem if lem in _VERBNET_TRANSFER_VERBS else (lem + "e")
            break
    if v_idx < 1 or v_idx >= len(words) - 2:
        return False
    subj_raw = " ".join(w for w in words[:v_idx] if w.lower() not in ("did", "does", "do", "not", "didn't", "doesn't", "never"))
    rest = words[v_idx + 1 :]
    if not subj_raw or len(rest) < 2:
        return False
    low_rest = [w.lower() for w in rest]
    recip_raw = ""
    theme_raw = ""
    if "to" in low_rest:
        ti = low_rest.index("to")
        if ti >= 1 and ti + 1 < len(rest):
            theme_raw = " ".join(rest[:ti])
            recip_raw = " ".join(rest[ti + 1 :])
    else:
        # Double-object: split right before determiner `the`/`a`/`an`/`every` if present, else 1st NP token
        det_i = next((j for j in range(1, len(low_rest)) if low_rest[j] in ("the", "a", "an", "this", "that")), -1)
        if det_i >= 1:
            recip_raw = " ".join(rest[:det_i])
            theme_raw = " ".join(rest[det_i:])
        elif len(rest) == 2:
            recip_raw, theme_raw = rest[0], rest[1]
    if not recip_raw or not theme_raw:
        return False
    s_id = stack.register(subj_raw, is_subject=True)
    r_id = stack.register(recip_raw, is_subject=False)
    t_id = stack.register(theme_raw, is_patient=True)
    if not (s_id and r_id and t_id):
        return False
    if neg:
        memory.facts.add((s_id, f"not:{v_lemma}", t_id))
        memory.facts.add((r_id, "not:receive", t_id))
    else:
        memory.facts.add((s_id, v_lemma, t_id))
        memory.facts.add((r_id, "receive", t_id))
        memory.facts.add((r_id, "has", t_id))
        if hasattr(memory, "events"):
            memory.events.append((s_id, v_lemma, t_id))
    return True


def _split_sentences_safe(text: str) -> List[str]:
    """Zero-regex sentence splitter preserving abbreviations like `Dr.`, `Mr.`, `e.g.`."""
    out: List[str] = []
    buf: List[str] = []
    for line in text.splitlines():
        toks = line.split()
        for tok in toks:
            low = tok.lower().lstrip("\"'(")
            is_abbr = low in _ABBREV_DOTS
            if not is_abbr and tok.endswith((".", "!", ";")):
                clean = tok.rstrip(".!;")
                if clean:
                    buf.append(clean)
                s = " ".join(buf).strip()
                if s:
                    out.append(s)
                buf.clear()
            elif ";" in tok and not is_abbr:
                parts = tok.split(";")
                for pi, p in enumerate(parts):
                    if p:
                        buf.append(p)
                    if pi < len(parts) - 1:
                        s = " ".join(buf).strip()
                        if s:
                            out.append(s)
                        buf.clear()
            else:
                buf.append(tok)
        s = " ".join(buf).strip()
        if s:
            out.append(s)
        buf.clear()
    return out


_SUBORDINATORS = (
    "although", "though", "even though", "while", "whereas", "because",
    "since", "when", "whenever", "after", "before", "once", "unless", "if",
)

_MODALS = frozenset({"can", "may", "must", "could", "should", "will", "would", "might"})


def _expand_clauses(sent: str) -> List[str]:
    """Decompose subordinate clauses, appositive relative clauses, and coordinated VPs."""
    s = sent.strip()
    if not s:
        return []
    out: List[str] = []
    sl = s.lower()
    sw = _alpha_words(sl)

    # 0. Preserve counterfactuals & atomic indicative conditionals, object-bound conjunctive conditionals,
    #    defeasible universals (`unless` / `except when`), quantifier-negations, restrictive `only`, and temporal subordination!
    if sl.startswith("if ") and "," in sl and (
        ("had" in sw and "would" in sw)
        or (not sl.startswith(("if a ", "if an ", "if any ")) and len(s.split(",", 1)[0].split()) <= 4)
        or (
            " and " in sl.split(",", 1)[0]
            and any(sl.split(",", 1)[1].rstrip(".!; ").endswith(" " + pr) for pr in ("it", "him", "her", "them"))
        )
        or (
            sl.startswith(("if a ", "if an ", "if any "))
            and sl.split(",", 1)[1].lstrip().startswith(("it ", "they "))
        )
    ):
        return [s]
    if sw and sw[0] in ("every", "all", "any") and ("unless" in sw or "except when " in sl or "except if " in sl):
        return [s]
    if sl.startswith(("not all ", "not every ", "only ")):
        return [s]
    if sl.startswith(("before ", "after ")) and ", " in s:
        return [s]

    # 0b. Leading multi-word concession / condition subordinators: "Even though A, B"
    for mw_sub in ("even though ", "even if ", "in spite of the fact that "):
        if sl.startswith(mw_sub) and ", " in s:
            ci = s.find(", ", len(mw_sub))
            if ci > len(mw_sub):
                out.extend(_expand_clauses(s[len(mw_sub) : ci]))
                out.extend(_expand_clauses(s[ci + 2 :]))
                return out

    # 1. Leading subordinate clause: "Although A, B" -> [A, B]
    if ", " in s:
        for sub_w in _SUBORDINATORS:
            pfx = sub_w + " "
            if sl.startswith(pfx):
                ci = s.find(", ", len(pfx))
                if ci > len(pfx):
                    out.extend(_expand_clauses(s[len(pfx) : ci]))
                    out.extend(_expand_clauses(s[ci + 2 :]))
                    return out

    # 2. Embedded non-restrictive relative clause: "Subj, who/which <rel_vp>, <main_vp>" (zero-regex)
    c1_rel = s.find(",")
    if c1_rel > 0:
        after_c1 = s[c1_rel + 1 :].lstrip()
        after_c1_l = after_c1.lower()
        for rkw in ("who ", "which "):
            if after_c1_l.startswith(rkw):
                c2_rel = after_c1.find(",", len(rkw))
                if c2_rel > len(rkw):
                    subj = s[:c1_rel].strip()
                    rel_vp = after_c1[len(rkw) : c2_rel].strip()
                    main_vp = after_c1[c2_rel + 1 :].strip()
                    if subj and rel_vp and main_vp:
                        out.extend(_expand_clauses(f"{subj} {rel_vp}"))
                        out.extend(_expand_clauses(f"{subj} {main_vp}"))
                        return out

    # 3. Trailing relative clause: "<clause>, which/who/that <vp>" (zero-regex)
    c_last = s.find(",")
    if c_last > 0:
        rem_t = s[c_last + 1 :].lstrip()
        rem_tl = rem_t.lower()
        for rkw in ("which ", "who ", "that "):
            if rem_tl.startswith(rkw):
                vp_t = rem_t[len(rkw) :].strip()
                if vp_t:
                    out.extend(_expand_clauses(s[:c_last]))
                    out.extend(_expand_clauses("it " + vp_t))
                    return out

    # 3b. Phase O3: Inline concessive/causal subordinate separators ("although", "whereas", "while")
    s_low_sub = s.lower()
    for sub_in in (", although ", ", even though ", ", whereas "):
        si_sub = s_low_sub.find(sub_in)
        if si_sub > 0:
            left_s = s[:si_sub].strip()
            right_s = s[si_sub + len(sub_in) :].strip()
            if left_s and right_s:
                out.extend(_expand_clauses(left_s))
                out.extend(_expand_clauses(right_s))
                return out

    # 4. Inline "because" / "however" / "but" split (zero-regex!)
    w_raw = s.split()
    split_idxs = [
        wi for wi in range(1, len(w_raw) - 1)
        if w_raw[wi].lower().rstrip(",") in ("because", "however", "but")
    ]
    if split_idxs:
        prev_i = 0
        for si in split_idxs:
            seg = " ".join(w_raw[prev_i:si]).rstrip(",")
            if seg:
                out.extend(_expand_clauses(seg))
            prev_i = si + 1
        tail_seg = " ".join(w_raw[prev_i:])
        if tail_seg:
            out.extend(_expand_clauses(tail_seg))
        return out

    # 5. Sentence-level `, and ` / ` and ` split (preserving "A and B" when subject/object unless RHS starts with verb or full clause)
    and_idx = next((wi for wi in range(1, len(w_raw) - 1) if w_raw[wi].lower() == "and"), -1)
    if and_idx > 0:
        lhs = " ".join(w_raw[:and_idx]).rstrip(",").strip()
        rhs = " ".join(w_raw[and_idx + 1 :]).strip()
        if lhs and rhs:
            rhs_toks = rhs.split()
            lhs_toks = lhs.split()
            # Does LHS already look like a full clause (at least 3 words)?
            if len(lhs_toks) >= 3 and len(rhs_toks) >= 2:
                first_r = rhs_toks[0].lower()
                rhs_starts_verb = (
                    first_r in _MODALS
                    or first_r in ("is", "are", "was", "were", "has", "have", "had", "does", "did", "not", "never", "still", "also")
                    or first_r in _IRREGULAR_VERBS
                    or first_r.endswith(("s", "ed"))
                )
                rhs_has_own_verb = any(
                    t.lower() in _IRREGULAR_VERBS or t.lower() in _MODALS or t.lower().endswith(("s", "ed"))
                    for t in rhs_toks[1:]
                )
                if rhs_starts_verb:
                    _MATRIX_VERBS = {
                        "is", "are", "was", "were", "am", "be", "has", "have", "had",
                        "can", "may", "must", "could", "should", "will", "would",
                        "does", "do", "did",
                    }
                    _sv_i = next(
                        (
                            vi for vi in range(1, len(lhs_toks))
                            if lhs_toks[vi].lower() in _MATRIX_VERBS
                            or lhs_toks[vi].lower() in _IRREGULAR_VERBS
                            or (lhs_toks[vi].isalpha() and lhs_toks[vi].lower().endswith(("s", "ed")) and len(lhs_toks[vi]) >= 4)
                        ),
                        -1,
                    )
                    _lhs_subj = " ".join(lhs_toks[:_sv_i]).strip() if _sv_i >= 1 else ""
                    if _lhs_subj and _lhs_subj.lower() not in ("it", "they", "he", "she", "there"):
                        out.append(lhs)
                        out.append(f"{_lhs_subj} {rhs}")
                        return out
                    out.append(lhs)
                    out.append("it " + rhs)
                    return out
                if len(rhs_toks) >= 3 and rhs_has_own_verb:
                    out.append(lhs)
                    out.append(rhs)
                    return out

    out.append(s)
    return out


def _assert_with_aliases(memory: Any, s: str, p: str, o: str, stack: _DRSEntityStack) -> None:
    if not s or not p or not o:
        return
    memory.assert_fact(s, p, o)
    # Record stripped-title form and short aliases as equivalence links via `alias_of`
    for alias, canon in list(stack.aliases.items()):
        if canon == s:
            memory.assert_fact(alias, p, o)
        if canon == o:
            memory.assert_fact(s, p, alias)


_LITOTES_MAP: Tuple[Tuple[str, str], ...] = (
    (" is not impossible", " is possible"),
    (" is not illegal", " is legal"),
    (" is not invalid", " is valid"),
    (" is not inactive", " is active"),
    (" is not incomplete", " is complete"),
    (" is not unavailable", " is available"),
    (" is not unknown", " is known"),
    (" is not false", " is true"),
    (" is not true", " is false"),
    (" are not impossible", " are possible"),
    (" are not invalid", " are valid"),
    (" are not inactive", " are active"),
    (" are not unavailable", " are available"),
    (" never fails to ", " always "),
    (" does not lack ", " has "),
    (" do not lack ", " have "),
    (" did not lack ", " had "),
)


def _normalize_double_negation(clause: str) -> str:
    """Zero-regex classical litotes / double-negation simplification."""
    low = clause.lower()
    for pat, repl in _LITOTES_MAP:
        idx = low.find(pat)
        if idx >= 0:
            clause = clause[:idx] + repl + clause[idx + len(pat) :]
            low = clause.lower()
    return clause


def _ingest_single_clause(clause: str, memory: Any, stack: _DRSEntityStack, ccg: Any) -> Dict[str, Any]:
    s = _normalize_double_negation(clause.strip().rstrip(".,;:?!"))
    if not s:
        return {"status": "empty"}
    # Strip leading temporal adverbial anchor ("On Monday, ...", "Yesterday ...", "In 2026 ...")
    _sl_ta = s.lower()
    _unrestricted_person_subj = False
    if _sl_ta.startswith("nobody "):
        s = "No person " + s[7:]
        _sl_ta = s.lower()
    elif _sl_ta.startswith("nothing "):
        _rest_no = s[8:].strip()
        if " without " in _rest_no.lower():
            _wi_n = _rest_no.lower().find(" without ")
            _rest_no = _rest_no[:_wi_n] + " with " + _rest_no[_wi_n + 9 :]
            s = "Every thing " + _rest_no
        else:
            s = "No thing " + _rest_no
        # Convert leading participial phrase ("using X", "containing X", "running X") -> "that <3sg> X"
        _sp_part = s.split()
        if len(_sp_part) >= 4 and _sp_part[1].lower() == "thing" and _sp_part[2].lower().endswith("ing") and _sp_part[2].isalpha():
            _ing_w = _sp_part[2].lower()
            _part_map = {"using": "uses", "having": "has", "running": "runs", "containing": "contains", "making": "makes", "taking": "takes", "storing": "stores", "caching": "caches"}
            _v3 = _part_map.get(_ing_w)
            if _v3 is None:
                _stem = _ing_w[:-3]
                if len(_stem) >= 2 and _stem[-1] == _stem[-2]:
                    _stem = _stem[:-1]
                _v3 = (_stem + "es") if _stem.endswith(("s", "x", "z", "ch", "sh")) else (_stem + "s")
            s = f"{_sp_part[0]} {_sp_part[1]} that {_v3} " + " ".join(_sp_part[3:])
        _sl_ta = s.lower()
    elif _sl_ta.startswith(("anyone ", "everyone ", "whoever ")):
        _sp_w = s.split(None, 1)
        if len(_sp_w) == 2:
            s = "Every person " + _sp_w[1]
            _sl_ta = s.lower()
            _unrestricted_person_subj = True
    for _tpfx in (
        "on monday ", "on tuesday ", "on wednesday ", "on thursday ", "on friday ", "on saturday ", "on sunday ",
        "on monday, ", "on tuesday, ", "on wednesday, ", "on thursday, ", "on friday, ", "on saturday, ", "on sunday, ",
        "yesterday, ", "yesterday ", "today, ", "today ", "currently, ", "currently ", "later, ", "later ",
        "suppose that ", "suppose, ", "suppose ", "assume that ", "assume, ", "assume ", "given that ",
    ):
        if _sl_ta.startswith(_tpfx):
            s = s[len(_tpfx) :].strip()
            break

    # Handle leading pronoun / "the former" / "the latter" (zero-regex)
    sl_0 = s.lower()
    for ord_pfx in ("the former ", "the latter ", "former ", "latter "):
        if sl_0.startswith(ord_pfx):
            ref = stack.resolve_ref(ord_pfx.strip())
            s = f"{ref} {s[len(ord_pfx):].strip()}"
            break
    else:
        _lead_p = s.split(None, 1)
        if len(_lead_p) == 2 and _lead_p[0].lower() in ("he", "she", "it", "they"):
            ref = stack.resolve_ref(_lead_p[0])
            if ref != _lead_p[0].lower():
                s = f"{ref} {_lead_p[1]}"
        # Phase AG1: Correlative negative conjunction: "Neither <A> nor <B> <VP>"
        elif sl_0.startswith("neither ") and " nor " in sl_0:
            _ni = sl_0.find(" nor ")
            _subj_a = s[8:_ni].strip().rstrip(",")
            _after_nor = s[_ni + 5 :].strip()
            _an_toks = _after_nor.split()
            _AUX_NEG = frozenset({"is", "are", "was", "were", "can", "may", "must", "has", "have", "will", "would", "could", "should", "did", "does", "do"})
            _split_k = -1
            for _ki in range(1, len(_an_toks)):
                _wl = _an_toks[_ki].lower()
                if _wl in _AUX_NEG or _wl.endswith(("s", "ed")) and _ki >= 1 and _an_toks[_ki][0].islower():
                    _split_k = _ki
                    break
            if _subj_a and _split_k >= 1:
                _subj_b = " ".join(_an_toks[:_split_k]).strip()
                _vp_rem = " ".join(_an_toks[_split_k:]).strip()
                _vhead, *_vtail = _vp_rem.split(None, 1)
                _vhl = _vhead.lower()
                _vrest = _vtail[0] if _vtail else ""
                if _vhl in _AUX_NEG:
                    _neg_vp_c = f"{_vhead} not {_vrest}".strip()
                else:
                    _vlem = lemmatize_verb(_vhl)
                    _neg_vp_c = f"does not {_vlem} {_vrest}".strip()
                stack.register(_subj_a, is_subject=True)
                stack.register(_subj_b, is_subject=True)
                _ingest_single_clause(f"{_subj_a} {_neg_vp_c}", memory, stack, ccg)
                return _ingest_single_clause(f"{_subj_b} {_neg_vp_c}", memory, stack, ccg)
        # Phase O3: Cross-sentence distributive coreference: "Both <VP>" / "Neither <VP>"
        elif len(_lead_p) == 2 and _lead_p[0].lower() in ("both", "neither") and len(stack.pair_recent) == 2:
            _a_ref, _b_ref = stack.pair_recent
            _vp_dist = _lead_p[1].strip()
            if _lead_p[0].lower() == "both":
                _vp_parts = _vp_dist.split(None, 1)
                _PLUR_TO_SG = {"are": "is", "were": "was", "have": "has", "do": "does"}
                if len(_vp_parts) == 2 and _vp_parts[0].isalpha():
                    _vw = _vp_parts[0].lower()
                    if _vw in _PLUR_TO_SG:
                        _vp_sg = f"{_PLUR_TO_SG[_vw]} {_vp_parts[1]}"
                    elif _vw in _MODALS or _vw.endswith(("s", "ed")):
                        _vp_sg = _vp_dist
                    else:
                        _vp_sg = f"{_vw}s {_vp_parts[1]}"
                else:
                    _vp_sg = _vp_dist
                _ingest_single_clause(f"{_a_ref} {_vp_sg}", memory, stack, ccg)
                return _ingest_single_clause(f"{_b_ref} {_vp_sg}", memory, stack, ccg)
            _vl_d = _vp_dist.lower()
            if any(_vl_d.startswith(ax) for ax in ("is ", "are ", "was ", "were ", "can ", "may ", "must ", "has ", "have ")):
                _hd, _tl = _vp_dist.split(None, 1)
                _neg_vp = f"{_hd} not {_tl}"
            else:
                _neg_vp = f"does not {_vp_dist}"
            _ingest_single_clause(f"{_a_ref} {_neg_vp}", memory, stack, ccg)
            return _ingest_single_clause(f"{_b_ref} {_neg_vp}", memory, stack, ccg)

    # A0. Counterfactual conditional (zero-regex): "If <P> had [not] <VP>, <Q> would [not] have <WP>"
    _sl_cf = s.lower()
    if _sl_cf.startswith("if ") and "," in s and " would " in _sl_cf:
        _ci_cf = s.find(",")
        _ant_cf = s[3:_ci_cf].strip()
        _con_cf = s[_ci_cf + 1 :].strip()
        _ant_l, _con_l = _ant_cf.lower(), _con_cf.lower()
        _hi_cf = _ant_l.find(" had ")
        _wi_cf = _con_l.find(" would ")
        if _hi_cf > 0 and _wi_cf > 0:
            _p_subj_s = _ant_cf[:_hi_cf].strip()
            _p_rest = _ant_cf[_hi_cf + 5 :].strip()
            p_neg = _p_rest.lower().startswith("not ")
            if p_neg:
                _p_rest = _p_rest[4:].strip()
            _q_subj_s = _con_cf[:_wi_cf].strip()
            _q_rest = _con_cf[_wi_cf + 7 :].strip()
            q_neg = _q_rest.lower().startswith("not ")
            if q_neg:
                _q_rest = _q_rest[4:].strip()
            if _q_rest.lower().startswith("have ") and _p_rest and len(_q_rest) > 5:
                _q_wp = _q_rest[5:].strip()
                p_subj = stack.register(_p_subj_s, is_subject=True)
                p_toks = _p_rest.split()
                if len(p_toks) >= 2 and p_toks[0].lower() == "been":
                    p_verb = "is:" + norm_np(" ".join(p_toks[1:]))
                else:
                    p_verb = _canonical_pred("_".join(lemmatize_verb(w) if i == 0 else w.lower() for i, w in enumerate(p_toks)))
                q_subj = norm_np(_q_subj_s)
                q_verb_raw = _q_wp.split()[0].lower()
                q_stem = lemmatize_verb(q_verb_raw)
                if not hasattr(memory, "_cf_rules"):
                    memory._cf_rules = []
                memory._cf_rules.append({
                    "p_subj": p_subj, "p_neg": p_neg, "p_verb": p_verb,
                    "q_subj": q_subj, "q_neg": q_neg, "q_stem": q_stem,
                })
                return {"status": "cf_rule", "p": (p_subj, p_neg, p_verb), "q": (q_subj, q_neg, q_stem)}
    if _sl_cf.startswith("if ") and "," in s and " would " not in _sl_cf:
        _ci_conj = s.find(",")
        _ant_cj = s[3:_ci_conj].strip()
        _con_cj = s[_ci_conj + 1 :].strip().rstrip(".,;")
        _con_cj_toks = _con_cj.split()
        if (
            " and " in _ant_cj.lower()
            and len(_con_cj_toks) >= 3
            and _con_cj_toks[-1].lower() in ("it", "him", "her", "them")
        ):
            _ant_cjl = _ant_cj.lower()
            for _csep in (" is ", " are ", " has ", " have "):
                _csi = _ant_cjl.find(_csep)
                if _csi > 0:
                    _cpred = "is" if _csep in (" is ", " are ") else "has"
                    _rhs_cj = _ant_cj[_csi + len(_csep) :].strip()
                    _parts_cj = [norm_np(p.strip()) for p in _rhs_cj.split(" and ") if p.strip()]
                    if len(_parts_cj) >= 2:
                        _obj_conds = [(_cpred, pt) for pt in _parts_cj]
                        _s_cj = stack.register(" ".join(_con_cj_toks[:-2]), is_subject=True)
                        _v_cj = _canonical_pred(lemmatize_verb(_con_cj_toks[-2]))
                        if not hasattr(memory, "_obj_conj_rules"):
                            memory._obj_conj_rules = []
                        memory._obj_conj_rules.append({"conds": _obj_conds, "subj": _s_cj, "pred": _v_cj})
                        return {"status": "obj_conj_rule", "conds": _obj_conds, "subj": _s_cj, "pred": _v_cj}
        if _sl_cf.startswith(("if a ", "if an ", "if any ")) and _con_cj.lower().startswith(("it ", "they ")):
            _ant_cjl = _ant_cj.lower()
            for _csep in (" is ", " are "):
                _csi = _ant_cjl.find(_csep)
                if _csi > 0 and " and " not in _ant_cjl:
                    _ant_prop = norm_np(_ant_cj[_csi + len(_csep) :].strip())
                    _con_rest = _con_cj.split(None, 1)[1].strip() if " " in _con_cj else ""
                    _ctoks = _con_rest.split()
                    if _ant_prop and _ctoks and _ctoks[0].isalpha():
                        _vp_u = _canonical_pred(lemmatize_verb(_ctoks[0]))
                        _obj_u = norm_np(" ".join(_ctoks[1:])) if len(_ctoks) > 1 else "_intrans"
                        memory.assert_fact(_ant_prop, f"forall_implies:{_vp_u}", _obj_u)
                        return {"status": "rule_asserted", "ant": _ant_prop, "pred": _vp_u, "obj": _obj_u}

    if _sl_cf.startswith("if ") and "," in s and " would " not in _sl_cf and not _sl_cf.startswith(("if a ", "if an ", "if any ")):
        _ci_cf = s.find(",")
        _ant_cf = s[3:_ci_cf].strip()
        _con_cf = s[_ci_cf + 1 :].strip()
        def _split_simple_clause(cl_s: str) -> Optional[Tuple[str, bool, str]]:
            if cl_s.lower().startswith("then "):
                cl_s = cl_s[5:].strip()
            toks_s = [w.strip(".,;:") for w in cl_s.split() if w.strip(".,;:")]
            if len(toks_s) < 2:
                return None
            neg_f = False
            for ai in range(1, len(toks_s) - 1):
                if toks_s[ai].lower() in ("does", "do", "did") and toks_s[ai + 1].lower() == "not" and ai + 2 < len(toks_s):
                    neg_f = True
                    return (" ".join(toks_s[:ai]), neg_f, " ".join(toks_s[ai + 2 :]))
                if toks_s[ai].lower() in ("is", "are", "was", "were") and toks_s[ai + 1].lower() == "not" and ai + 2 < len(toks_s):
                    neg_f = True
                    return (" ".join(toks_s[:ai]), neg_f, " ".join(toks_s[ai + 2 :]))
            return (" ".join(toks_s[:-1]), False, toks_s[-1])
        _p_sp = _split_simple_clause(_ant_cf)
        _q_sp = _split_simple_clause(_con_cf)
        if _p_sp and _q_sp:
            p_subj = stack.register(_p_sp[0], is_subject=True)
            p_verb = _canonical_pred("_".join(lemmatize_verb(w) if i == 0 else w.lower() for i, w in enumerate(_p_sp[2].split())))
            q_subj = norm_np(_q_sp[0])
            q_stem = lemmatize_verb(_q_sp[2].split()[0].lower())
            if not hasattr(memory, "_cf_rules"):
                memory._cf_rules = []
            memory._cf_rules.append({
                "p_subj": p_subj, "p_neg": _p_sp[1], "p_verb": p_verb,
                "q_subj": q_subj, "q_neg": _q_sp[1], "q_stem": q_stem,
            })
            return {"status": "cf_rule", "p": (p_subj, _p_sp[1], p_verb), "q": (q_subj, _q_sp[1], q_stem)}

    # A0b. Zero-regex defeasible universal rule with FULL or ELLIPTICAL `unless` / `except when`:
    #      - Full:       "Every <C> [modal] <V> <O>[,] unless (they|he|she|it|the <C>) [not] <EV> <EO>"
    #      - Elliptical: "Every <C> [modal] <V> <O>[,] unless [not] <adj/past-participle>"
    #        e.g. "Every analyst can read reports unless suspended." -> unless (is, suspended)
    _sl_low = s.lower()
    _exc_sep_used: Optional[str] = None
    _exc_idx = -1
    for _sep_exc in (", unless ", " unless ", ", except when ", " except when ", ", except if ", " except if "):
        _pos = _sl_low.find(_sep_exc)
        if _pos > 0:
            _exc_sep_used = _sep_exc
            _exc_idx = _pos
            break
    if _exc_sep_used is not None and _sl_low.startswith(("every ", "all ", "any ")):
        _lhs = s[:_exc_idx].strip().rstrip(",")
        _rhs = s[_exc_idx + len(_exc_sep_used) :].strip().rstrip(".,;")
        _lhs_toks = _lhs.split()
        # Strip leading quantifier
        _body_toks = _lhs_toks[1:]
        _v_idx = -1
        _v_is_modal = False
        _cop_set = {"is", "are", "was", "were", "has", "have"}
        _mod_set = {"can", "must", "may", "should", "will", "could"}
        for _ti in range(1, len(_body_toks)):
            _tw = _body_toks[_ti].lower()
            if _tw in _mod_set and _ti + 1 < len(_body_toks) and _body_toks[_ti + 1].isalpha():
                _v_idx = _ti
                _v_is_modal = True
                break
            if _tw in _cop_set:
                _v_idx = _ti
                break
        if _v_idx < 0 and len(_body_toks) >= 3:
            # First lexical verb after subject noun phrase (token 1)
            for _ti in range(1, len(_body_toks) - 1):
                _tw = _body_toks[_ti].lower()
                if _tw.isalpha() and len(_tw) >= 3 and _tw not in ("of", "in", "on", "the", "a", "an", "and", "or", "with"):
                    _v_idx = _ti
                    break
        if _v_idx >= 1 and _rhs:
            cls_c = lemmatize_noun(norm_np(" ".join(_body_toks[:_v_idx])))
            if _v_is_modal:
                mod_w = _body_toks[_v_idx].lower()
                lex_w = _body_toks[_v_idx + 1].lower()
                pred = f"{mod_w}_{lemmatize_verb(lex_w)}"
                obj_o = norm_np(" ".join(_body_toks[_v_idx + 2 :]))
            else:
                pred = _canonical_pred(lemmatize_verb(_body_toks[_v_idx].lower()))
                obj_o = norm_np(" ".join(_body_toks[_v_idx + 1 :]))
            _rtoks = _rhs.split()
            # Optional explicit anaphoric subject: they/he/she/it/one/the <noun>
            if _rtoks and _rtoks[0].lower() in ("they", "he", "she", "it", "one"):
                _rtoks = _rtoks[1:]
            elif len(_rtoks) >= 3 and _rtoks[0].lower() == "the" and _rtoks[1].isalpha():
                _rtoks = _rtoks[2:]
            e_neg = False
            if _rtoks and _rtoks[0].lower() == "not":
                e_neg = True
                _rtoks = _rtoks[1:]
            elif len(_rtoks) >= 2 and _rtoks[0].lower() in ("is", "are", "was", "were", "does", "do", "has", "have") and _rtoks[1].lower() == "not":
                e_neg = True
                _rtoks = [_rtoks[0]] + _rtoks[2:]
            elif _rtoks and _rtoks[0].lower() in ("isn't", "aren't", "doesn't", "don't", "cannot", "can't"):
                e_neg = True
                _rtoks = _rtoks[1:]
            e_pred = ""
            e_obj = ""
            if len(_rtoks) == 1:
                # Elliptical participle/adjective: "unless suspended" / "unless exempt" / "unless revoked"
                e_pred = "is"
                e_obj = norm_np(_rtoks[0])
            elif len(_rtoks) >= 2 and _rtoks[0].lower() in _cop_set:
                e_pred = _canonical_pred(lemmatize_verb(_rtoks[0].lower()))
                e_obj = norm_np(" ".join(_rtoks[1:]))
            elif len(_rtoks) >= 2 and _rtoks[0].lower() in ("currently", "already", "officially", "explicitly", "temporarily"):
                e_pred = "is"
                e_obj = norm_np(" ".join(_rtoks[1:]))
            elif len(_rtoks) >= 2:
                e_pred = _canonical_pred(lemmatize_verb(_rtoks[0].lower()))
                e_obj = norm_np(" ".join(_rtoks[1:]))
            if cls_c and pred and obj_o and e_pred and e_obj:
                if not hasattr(memory, "_defeasible_rules"):
                    memory._defeasible_rules = []
                memory._defeasible_rules.append({
                    "cls": cls_c, "pred": pred, "obj": obj_o,
                    "e_neg": e_neg, "e_pred": e_pred, "e_obj": e_obj,
                })
                return {"status": "defeasible_rule", "cls": cls_c, "pred": pred, "obj": obj_o, "unless": (e_pred, e_obj)}

    # A0b2. Temporal subordination (zero-regex: `Before/After A, B` or `A before/after B`) with passive support
    def _parse_passive_clause(txt: str) -> Optional[Tuple[str, bool, str, Optional[str]]]:
        tl_p = txt.lower()
        for aux_p in (" had been ", " has been ", " have been ", " will be ", " was ", " were ", " is ", " are "):
            ai_p = tl_p.find(aux_p)
            if ai_p > 0:
                lhs_p = txt[:ai_p].strip()
                rhs_p = txt[ai_p + len(aux_p) :].strip()
                neg_p = rhs_p.lower().startswith("not ")
                if neg_p:
                    rhs_p = rhs_p[4:].strip()
                r_toks = rhs_p.split()
                if not r_toks or not r_toks[0].isalpha():
                    continue
                if len(r_toks) == 1:
                    return (lhs_p, neg_p, r_toks[0], None)
                if len(r_toks) >= 3 and r_toks[1].lower() == "by":
                    ag_raw = " ".join(r_toks[2:]).strip()
                    ag_low = f" {ag_raw.lower()} "
                    cut_pos = len(ag_raw)
                    for sub_conj in (" after ", " before ", " when ", " while ", " because ", " since ", " until ", " unless ", " although ", " though "):
                        idx_c = ag_low.find(sub_conj)
                        if idx_c > 0 and idx_c - 1 < cut_pos:
                            cut_pos = idx_c - 1
                    ag_clean = ag_raw[:cut_pos].strip(" ,.;:")
                    return (lhs_p, neg_p, r_toks[0], ag_clean or ag_raw)
        return None

    def _event_sig(cl_txt: str, st_local: _DRSEntityStack) -> Optional[Tuple[str, str]]:
        ct = cl_txt.strip().rstrip(".,;")
        pp = _parse_passive_clause(ct)
        if pp is not None:
            pat_s, neg_f, v_raw, ag_s = pp
            pat_id = st_local.register(pat_s, is_subject=False, is_patient=True)
            v_lem = _canonical_pred(lemmatize_verb(v_raw))
            if ag_s:
                ag_id = st_local.register(ag_s, is_subject=True)
                _assert_with_aliases(memory, ag_id, f"not:{v_lem}" if neg_f else v_lem, pat_id, st_local)
            else:
                _assert_with_aliases(memory, pat_id, f"not:passive:{v_lem}" if neg_f else f"passive:{v_lem}", "true", st_local)
            return (f"{v_lem}:{pat_id}", f"{'not:' if neg_f else ''}{v_lem}:{pat_id}")
        ev_r = _ingest_single_clause(ct, memory, st_local, ccg)
        fm = ev_r.get("form") if isinstance(ev_r, dict) else None
        if isinstance(fm, tuple) and len(fm) == 3 and isinstance(fm[0], str):
            if fm[2] in ("event", "_intrans"):
                return (f"{fm[0]}:{fm[1]}", f"{fm[0]}:{fm[1]}")
            return (f"{fm[0]}:{fm[2]}", f"{fm[0]}:{fm[1]}:{fm[2]}")
        # General intransitive active event fallback: "<Subj_NP> <V_past/pres>" (e.g. "the drone rebooted")
        ct_toks = [w.strip(",;:?!") for w in ct.strip().split() if w.strip(",;:?!")]
        if len(ct_toks) >= 2 and ct_toks[-1].isalpha():
            v_last = ct_toks[-1].lower()
            if v_last not in ("true", "false", "not", "by", "in", "on", "at", "to", "for", "with"):
                subj_ev = st_local.register(" ".join(ct_toks[:-1]), is_subject=True)
                v_lem = _canonical_pred(lemmatize_verb(v_last))
                _assert_with_aliases(memory, subj_ev, v_lem, "_intrans", st_local)
                return (f"{v_lem}:{subj_ev}", f"{v_lem}:{subj_ev}")
        return None

    _sl_t0 = s.lower()
    for _tw in ("before", "after"):
        if _sl_t0.startswith(_tw + " ") and ", " in s:
            _ci_t = s.find(", ", len(_tw) + 1)
            if _ci_t > len(_tw) + 1:
                c1, c2 = s[len(_tw) + 1 : _ci_t].strip(), s[_ci_t + 2 :].strip()
                if c1 and c2:
                    e1 = _event_sig(c1, stack)
                    e2 = _event_sig(c2, stack)
                    if e1 and e2:
                        earlier, later = (e2[0], e1[0]) if _tw == "before" else (e1[0], e2[0])
                        memory.assert_fact(earlier, "temp_before", later)
                    return {"status": "temporal_subord", "rel": _tw, "c1": c1, "c2": c2}

    if not _sl_t0.startswith(("if ", "every ", "all ", "only ", "not ")):
        for _tw in ("before", "after"):
            _ti_in = _sl_t0.find(f" {_tw} ")
            if _ti_in > 0:
                c1, c2 = s[:_ti_in].strip(), s[_ti_in + len(_tw) + 2 :].strip()
                if c1 and c2 and any(w in c2.lower().split() for w in ("was", "were", "is", "are", "had", "has", "did")):
                    e1 = _event_sig(c1, stack)
                    e2 = _event_sig(c2, stack)
                    if e1 and e2:
                        earlier, later = (e1[0], e2[0]) if _tw == "before" else (e2[0], e1[0])
                        memory.assert_fact(earlier, "temp_before", later)
                    return {"status": "temporal_inline", "rel": _tw, "c1": c1, "c2": c2}

    # A0b3. Quantifier negation (zero-regex): "Not all/every <C> [can/may/must] <V> [<O>]"
    if _sl_t0.startswith(("not all ", "not every ")):
        _na_rest = s.split(None, 2)[2].strip() if len(s.split(None, 2)) == 3 else ""
        _na_toks = _na_rest.split()
        _na_mi = next((i for i in range(1, len(_na_toks) - 1) if _na_toks[i].lower() in _MODALS), -1)
        if _na_mi >= 1 and _na_toks[_na_mi + 1].isalpha():
            cls_c = lemmatize_noun(norm_np(" ".join(_na_toks[:_na_mi])))
            mod_w = _na_toks[_na_mi].lower()
            v_lem = lemmatize_verb(_na_toks[_na_mi + 1])
            obj_o = norm_np(" ".join(_na_toks[_na_mi + 2 :])) if len(_na_toks) > _na_mi + 2 else "_intrans"
        elif len(_na_toks) >= 2 and _na_toks[1].isalpha():
            cls_c = lemmatize_noun(norm_np(_na_toks[0]))
            mod_w = ""
            v_lem = lemmatize_verb(_na_toks[1])
            obj_o = norm_np(" ".join(_na_toks[2:])) if len(_na_toks) > 2 else "_intrans"
        else:
            cls_c = mod_w = v_lem = obj_o = ""
        if cls_c and v_lem:
            pred = f"{mod_w}_{v_lem}" if (mod_w and v_lem != "be") else ("is" if v_lem == "be" else _canonical_pred(v_lem))
            if not hasattr(memory, "_not_forall"):
                memory._not_forall = []
            memory._not_forall.append({"cls": cls_c, "pred": pred, "obj": obj_o})
            memory.assert_fact(f"not_forall:{cls_c}", pred, obj_o)
            return {"status": "not_forall", "cls": cls_c, "pred": pred, "obj": obj_o}

    # A0b4. Restrictive universal `only` (zero-regex): "Only <C> [who/that <CV> <CO>] <modal> <V> [<O>]"
    if _sl_t0.startswith("only "):
        _on_toks = s[5:].strip().split()
        _on_mi = next((i for i in range(1, len(_on_toks) - 1) if _on_toks[i].lower() in _MODALS), -1)
        if _on_mi >= 1 and _on_toks[_on_mi + 1].isalpha():
            _pre_on = _on_toks[:_on_mi]
            _rel_i = next((i for i in range(1, len(_pre_on) - 1) if _pre_on[i].lower() in ("who", "that", "with", "having")), -1)
            cond_pred: Optional[str] = None
            cond_obj: Optional[str] = None
            if _rel_i >= 1:
                cls_c = lemmatize_noun(norm_np(" ".join(_pre_on[:_rel_i])))
                if _pre_on[_rel_i].lower() in ("with", "having"):
                    cond_pred = "has"
                    cond_obj = norm_np(" ".join(_pre_on[_rel_i + 1 :]))
                else:
                    _ct = _pre_on[_rel_i + 1 :]
                    if _ct and _ct[0].lower() in ("have", "has", "had") and len(_ct) >= 3:
                        _ct = _ct[1:]
                    if len(_ct) >= 2 and _ct[0].isalpha():
                        cond_pred = _canonical_pred(lemmatize_verb(_ct[0]))
                        cond_obj = norm_np(" ".join(_ct[1:]))
            else:
                cls_c = lemmatize_noun(norm_np(" ".join(_pre_on)))
            mod_w = _on_toks[_on_mi].lower()
            v_lem = lemmatize_verb(_on_toks[_on_mi + 1])
            pred = f"{mod_w}_{v_lem}" if v_lem != "be" else "is"
            obj_o = norm_np(" ".join(_on_toks[_on_mi + 2 :])) if len(_on_toks) > _on_mi + 2 else "_intrans"
            if not hasattr(memory, "_only_rules"):
                memory._only_rules = []
            memory._only_rules.append({
                "cls": cls_c, "cond_pred": cond_pred, "cond_obj": cond_obj,
                "pred": pred, "obj": obj_o,
            })
            return {"status": "only_rule", "cls": cls_c, "cond": (cond_pred, cond_obj), "pred": pred, "obj": obj_o}

    # A0b5. Disjunctive clause: "Either <P> or <Q>" -> disjunctive syllogism support
    if _sl_t0.startswith("either ") and " or " in _sl_t0:
        _or_pos = _sl_t0.find(" or ")
        _p_txt = s[7:_or_pos].strip()
        _q_txt = s[_or_pos + 4 :].strip()
        if _p_txt and _q_txt:
            if not hasattr(memory, "_disj_rules"):
                memory._disj_rules = []
            _disj_m1 = memory.__class__()
            _disj_m2 = memory.__class__()
            _ingest_single_clause(_p_txt, _disj_m1, _DRSEntityStack(), ccg)
            _ingest_single_clause(_q_txt, _disj_m2, _DRSEntityStack(), ccg)
            _f1 = [f for f in _disj_m1.facts if not f[1].startswith("forall_")]
            _f2 = [f for f in _disj_m2.facts if not f[1].startswith("forall_")]
            if _f1 and _f2:
                memory._disj_rules.append((_f1[0], _f2[0]))
                return {"status": "disj_rule", "left": _f1[0], "right": _f2[0]}

    # Record raw clause tokens for counterfactual consequent observation checks (modus tollens)
    if not hasattr(memory, "_raw_clauses"):
        memory._raw_clauses = []
    memory._raw_clauses.append(s)

    s_first_w = s.split(None, 1)[0].lower() if s.split() else ""
    _q_quant = ("every", "all", "any", "no", "nobody")

    # A0c. "X is/was [a/an] <C> who/that <EV> <EO>" (zero-regex inline restrictive relative clause)
    if s_first_w not in _q_quant:
        for _cop_sep in (" is ", " was "):
            _ci_w = _sl_t0.find(_cop_sep)
            if _ci_w > 0:
                _rhs_w = s[_ci_w + len(_cop_sep) :].strip()
                _rhs_wl = _rhs_w.lower()
                for _rk in (" who ", " that "):
                    _rki = _rhs_wl.find(_rk)
                    if _rki > 0:
                        _cls_raw = _rhs_w[:_rki].strip()
                        for _art in ("an ", "a "):
                            if _cls_raw.lower().startswith(_art):
                                _cls_raw = _cls_raw[len(_art) :].strip()
                                break
                        _rtail = _rhs_w[_rki + len(_rk) :].strip().split(None, 1)
                        if _cls_raw and len(_rtail) == 2 and _rtail[0].isalpha():
                            sx = stack.register(s[:_ci_w].strip(), is_subject=True)
                            _cls_clean = _cls_raw
                            for _loc_sep in (" in ", " at ", " from "):
                                _li_c = _cls_clean.lower().find(_loc_sep)
                                if _li_c > 0:
                                    _loc_id = norm_np(_cls_clean[_li_c + len(_loc_sep) :])
                                    _cls_clean = _cls_clean[:_li_c].strip()
                                    if _loc_id:
                                        _assert_with_aliases(memory, sx, _loc_sep.strip(), _loc_id, stack)
                                    break
                            cx = lemmatize_noun(norm_np(_cls_clean))
                            _rt_low = _rhs_w[_rki + len(_rk) :].strip().lower()
                            _rel_neg = False
                            _rv_raw = _rtail[0]
                            _ro_raw = _rtail[1]
                            for _neg_rel in ("does not ", "do not ", "did not ", "doesn't ", "don't ", "didn't "):
                                if _rt_low.startswith(_neg_rel):
                                    _rem_neg = _rhs_w[_rki + len(_rk) :].strip()[len(_neg_rel) :].strip().split(None, 1)
                                    if len(_rem_neg) == 2 and _rem_neg[0].isalpha():
                                        _rel_neg = True
                                        _rv_raw, _ro_raw = _rem_neg[0], _rem_neg[1]
                                    break
                            if not _rel_neg and _rtail[0].lower() in ("is", "are", "was", "were") and _rtail[1].lower().startswith("not "):
                                _rem_cop = _rtail[1][4:].strip()
                                _rel_neg = True
                                _rv_raw = "is"
                                _ro_raw = _rem_cop
                            rv = _canonical_pred(lemmatize_verb(_rv_raw))
                            # Strip trailing temporal PP ("in Tokyo", "on Monday") if object is an intransitive PP? Keep full predicate/obj pair
                            ro = norm_np(_ro_raw)
                            _assert_with_aliases(memory, sx, "is", cx, stack)
                            if _rel_neg:
                                memory.assert_fact(sx, f"not:{rv}", ro)
                                for _prep_k in (" in ", " at ", " on "):
                                    _pi_r = _ro_raw.lower().find(_prep_k)
                                    if _pi_r > 0:
                                        _rv_p = _canonical_pred(f"{rv}_{norm_np(_ro_raw[:_pi_r])}_{_prep_k.strip()}")
                                        _ro_p = norm_np(_ro_raw[_pi_r + len(_prep_k) :])
                                        memory.assert_fact(sx, f"not:{_rv_p}", _ro_p)
                                        break
                            else:
                                _assert_with_aliases(memory, sx, rv, ro, stack)
                            return {"status": "asserted_rel", "subj": sx, "cls": cx, "rel": (rv, ro), "neg": _rel_neg}

    # A0c-subj. Embedded restrictive relative subject: "<Det> <Head> that/who/which <RV> <RO> <MainV>"
    #           e.g. "The service that owns billing restarted."
    if s_first_w not in _q_quant:
        _rs_toks = s.split()
        _rel_idx = next((i for i in range(1, min(5, len(_rs_toks) - 3)) if _rs_toks[i].lower() in ("that", "who", "which")), -1)
        if _rel_idx >= 1 and len(_rs_toks) - _rel_idx >= 4:
            _head_np = " ".join(_rs_toks[:_rel_idx]).strip()
            _head_cls = lemmatize_noun(norm_np(_head_np))
            _rel_v_raw = _rs_toks[_rel_idx + 1].lower()
            _main_v_raw = _rs_toks[-1].lower()
            _rel_obj_raw = " ".join(_rs_toks[_rel_idx + 2 : -1]).strip()
            if _head_cls and _rel_obj_raw and _rel_v_raw.isalpha() and _main_v_raw.isalpha():
                _rv_p = _canonical_pred(lemmatize_verb(_rel_v_raw))
                _ro_id = norm_np(_rel_obj_raw)
                _mv_p = _canonical_pred(lemmatize_verb(_main_v_raw))
                _ent_id = f"{_head_cls}_{_rv_p}_{_ro_id}"
                _assert_with_aliases(memory, _ent_id, "is", _head_cls, stack)
                _assert_with_aliases(memory, _ent_id, _rv_p, _ro_id, stack)
                _assert_with_aliases(memory, _ent_id, _mv_p, "event", stack)
                return {"status": "asserted_rel_subj", "subj": _ent_id, "cls": _head_cls, "rel": (_rv_p, _ro_id), "main": _mv_p}

    # A0d. "X met/hired/called/... Y [at/in/during <loc>]" -> preserve (X, Y) in pair_recent (zero-regex)
    _PAIR_VERBS = {"met", "hired", "called", "visited", "emailed", "assisted", "trained", "interviewed", "married", "mentored"}
    _ptoks = s.split()
    _pvi = next((i for i in range(1, min(3, len(_ptoks) - 1)) if _ptoks[i] in _PAIR_VERBS), -1)
    if _pvi >= 1 and all(w[0].isupper() for w in _ptoks[:_pvi]):
        _after_v = _ptoks[_pvi + 1 :]
        _pp_i = next((i for i, w in enumerate(_after_v) if w.lower() in ("at", "in", "on", "during", "near")), len(_after_v))
        _obj_w = _after_v[:_pp_i]
        if 1 <= len(_obj_w) <= 2 and all(w[0].isupper() for w in _obj_w):
            sx = stack.register(" ".join(_ptoks[:_pvi]), is_subject=True)
            oy = stack.register(" ".join(_obj_w), is_subject=False)
            vp = _canonical_pred(lemmatize_verb(_ptoks[_pvi]))
            _assert_with_aliases(memory, sx, vp, oy, stack)
            return {"status": "asserted_pair", "form": (vp, sx, oy)}

    # A0e. "X works/worked in <loc>" (distinct from lives_in, answerable by "Where does X work?")
    if s_first_w not in _q_quant:
        for w_sep in (" works in ", " worked in "):
            wi_sep = _sl_t0.find(w_sep)
            if wi_sep > 0:
                sx = stack.register(s[:wi_sep], is_subject=True)
                lx = norm_np(s[wi_sep + len(w_sep) :])
                _assert_with_aliases(memory, sx, "works_in", lx, stack)
                return {"status": "asserted_work", "form": ("works_in", sx, lx)}

    # A0f. Intransitive / phrasal verb event (zero-regex): "The backup generator kicked in [during the storm]"
    _PHR_PARTS = {"in", "out", "up", "down", "off", "on", "over", "away"}
    _PHR_TIME = {"during", "at", "in", "on", "after", "before", "yesterday", "today"}
    if s_first_w not in ("every", "all", "any", "no", "if", "although", "while", "because", "where", "who", "what", "which"):
        _ft = s.split()
        _cut_t = next((i for i in range(3, len(_ft)) if _ft[i].lower() in _PHR_TIME and _ft[i - 1].lower() in _PHR_PARTS), len(_ft))
        _core_f = _ft[:_cut_t]
        if len(_core_f) >= 3 and _core_f[-1].lower() in _PHR_PARTS and _core_f[-2].isalpha():
            _sub_f = _core_f[:-2]
            neg_p = False
            if len(_sub_f) >= 3 and _sub_f[-2].lower() == "did" and _sub_f[-1].lower() == "not":
                neg_p = True
                _sub_f = _sub_f[:-2]
            if _sub_f and _core_f[-2].lower() not in ("lives", "lived", "resides", "resided", "stays", "works", "worked", "is", "are", "was", "were", "can", "may", "must", "not", "never"):
                sx = stack.register(" ".join(_sub_f), is_subject=True)
                pv = f"{lemmatize_verb(_core_f[-2])}_{_core_f[-1].lower()}"
                _assert_with_aliases(memory, sx, f"not:{pv}" if neg_p else pv, "event", stack)
                return {"status": "asserted_event", "form": (pv, sx, not neg_p)}

    # A. Universal rules (zero-regex):
    #    "Every <cls> [whose <rel> <cv> [<co>] | with/having/who has <cond>] [in/on/of <grp>] [can/may/must] [not/never] <verb> <obj>"
    #    A0-whose: "Every <cls> whose <rel_noun> <cond_v> <conseq_v> <conseq_o>"
    if s_first_w in ("every", "all", "any") and " whose " in s.lower():
        _wt = s.split()[1:]
        _wi = next((i for i, w in enumerate(_wt) if w.lower() == "whose"), -1)
        if _wi >= 1 and _wi + 3 < len(_wt):
            _w_cls = lemmatize_noun(norm_np(" ".join(_wt[:_wi])))
            _rel_noun = norm_np(_wt[_wi + 1])
            _cond_v = _canonical_pred(lemmatize_verb(_wt[_wi + 2]))
            _rem_w = _wt[_wi + 3 :]
            _conseq_vi = next(
                (
                    k for k, w in enumerate(_rem_w)
                    if w.lower() in ("can", "may", "must", "is", "are", "was", "were", "has", "have")
                    or (w.isalpha() and len(w) >= 4 and (w.lower().endswith("s") or w.lower().endswith("ed")) and w[0].islower())
                ),
                0,
            )
            if _conseq_vi < len(_rem_w) - 1:
                _cond_obj = norm_np(" ".join(_rem_w[:_conseq_vi])) if _conseq_vi > 0 else "event"
                _cv_tok = _rem_w[_conseq_vi].lower()
                _conseq_rest = " ".join(_rem_w[_conseq_vi + 1 :]).strip()
                _conseq_neg = False
                if _cv_tok in _MODALS:
                    _cr_p = _conseq_rest.split(None, 1)
                    _conseq_pred = f"{_cv_tok}_{lemmatize_verb(_cr_p[0])}" if len(_cr_p) == 2 else _cv_tok
                    _conseq_obj = norm_np(_cr_p[1]) if len(_cr_p) == 2 else norm_np(_conseq_rest)
                elif _cv_tok in ("is", "are", "was", "were"):
                    if _conseq_rest.lower().startswith("not "):
                        _conseq_neg = True
                        _conseq_rest = _conseq_rest[4:].strip()
                    _conseq_pred = "is"
                    _conseq_obj = norm_np(_conseq_rest)
                else:
                    _conseq_pred = _canonical_pred(lemmatize_verb(_cv_tok))
                    _conseq_obj = norm_np(_conseq_rest)
                if _w_cls and _rel_noun and _cond_v and _conseq_pred and _conseq_obj:
                    if not hasattr(memory, "_whose_rules"):
                        memory._whose_rules = []
                    memory._whose_rules.append({
                        "cls": _w_cls,
                        "rel": _rel_noun,
                        "cond_pred": _cond_v,
                        "cond_obj": _cond_obj,
                        "pred": f"not:{_conseq_pred}" if _conseq_neg else _conseq_pred,
                        "obj": _conseq_obj,
                    })
                    return {
                        "status": "whose_rule",
                        "cls": _w_cls,
                        "rel": _rel_noun,
                        "cond": (_cond_v, _cond_obj),
                        "conseq": (_conseq_pred, _conseq_obj),
                    }

    _UNIV_AUX = {"can", "may", "must", "could", "should", "will", "is", "are", "was", "were", "has", "have", "owns", "holds"}
    _UNIV_SKIP = {"with", "without", "having", "in", "on", "of", "from", "for", "to", "at", "by", "who", "that", "which", "and", "or"}
    _univ_parsed: Optional[Tuple[str, str, str]] = None
    if s_first_w in ("every", "all", "any"):
        _ut = s.split()[1:]
        _who_rel_i = next((i for i, w in enumerate(_ut) if w.lower() in ("who", "that")), -1)
        _min_ui = (_who_rel_i + 3) if _who_rel_i >= 1 else 1
        if _who_rel_i >= 1 and _who_rel_i + 2 < len(_ut) and _ut[_who_rel_i + 1].lower() in ("does", "do", "did", "is", "are", "was", "were") and _ut[_who_rel_i + 2].lower() == "not":
            _min_ui = max(_min_ui, _who_rel_i + 5)
        for ui in range(_min_ui, len(_ut) - 1):
            ul = _ut[ui].lower()
            if ul in _UNIV_AUX:
                _univ_parsed = (" ".join(_ut[:ui]), ul, " ".join(_ut[ui + 1 :]))
                break
            if ul in ("does", "do") and ui + 2 < len(_ut) and _ut[ui + 1].lower() == "not":
                _univ_parsed = (" ".join(_ut[:ui]), f"{ul} not", " ".join(_ut[ui + 2 :]))
                break
        if _univ_parsed is None:
            _UNIV_PLURAL_VERBS = {
                "require", "need", "use", "contain", "support", "hold", "own", "carry",
                "emit", "cause", "produce", "allow", "enable", "include", "lack", "follow",
                "eat", "drink", "fly", "swim", "run", "live", "work", "know", "read",
                "write", "speak", "make", "take", "give", "keep", "send", "receive",
            }
            for ui in range(_min_ui, len(_ut) - 1):
                ul = _ut[ui].lower()
                if ul.isalpha() and ul not in _UNIV_SKIP and not _ut[ui][0].isupper() and (
                    (len(ul) >= 4 and (ul.endswith("s") or ul.endswith("ed")))
                    or (s_first_w == "all" and (ul in _UNIV_PLURAL_VERBS or (ui == 1 and len(_ut) >= 3)))
                ):
                    _univ_parsed = (" ".join(_ut[:ui]), ul, " ".join(_ut[ui + 1 :]))
                    break
    if _univ_parsed is not None:
        subj_np, verb_tok, rest = _univ_parsed[0].strip(), _univ_parsed[1].strip().lower(), _univ_parsed[2].strip()

        if s_first_w not in ("no", "nobody"):
            # Parse conjunctive qualifier: "<cls> with <prop>" / "<cls> in <grp>" / "<cls> who <v> <o>" (zero-regex)
            conds: List[str] = []
            snp_l = subj_np.lower()
            w_hit = next(((snp_l.find(sp), len(sp)) for sp in (" with ", " having ") if snp_l.find(sp) > 0), None)
            i_hit = next(((snp_l.find(sp), len(sp)) for sp in (" in ", " on ", " of ") if snp_l.find(sp) > 0), None)
            h_hit = next(((snp_l.find(sp), len(sp)) for sp in (" who ", " that ") if snp_l.find(sp) > 0), None)
            if h_hit:
                _hraw = subj_np[h_hit[0] + h_hit[1] :].strip()
                _hlow = _hraw.lower()
                _h_neg = False
                for _npfx in ("does not ", "do not ", "did not ", "doesn't ", "don't ", "didn't "):
                    if _hlow.startswith(_npfx):
                        _hraw = _hraw[len(_npfx) :].strip()
                        _h_neg = True
                        break
                if not _h_neg and _hlow.startswith(("is not ", "are not ", "was not ", "were not ")):
                    _hraw = _hraw.split(None, 2)[2].strip()
                    _h_neg = True
                    _hraw = f"is {_hraw}"
                htail = _hraw.split(None, 1)
                if len(htail) == 2 and htail[0].isalpha():
                    cls_id = lemmatize_noun(norm_np(subj_np[: h_hit[0]]))
                    wv = _canonical_pred(lemmatize_verb(htail[0]))
                    wo = norm_np(htail[1])
                    _rel_lit = f"not:{wv}={wo}" if _h_neg else f"{wv}={wo}"
                    if _unrestricted_person_subj and cls_id in ("person", "anyone", "everyone", "whoever", "one"):
                        conds = [_rel_lit]
                    else:
                        conds = [f"is={cls_id}", _rel_lit]
                else:
                    cls_id = lemmatize_noun(norm_np(subj_np))
                    conds = [f"is={cls_id}"]
            elif w_hit:
                cls_id = lemmatize_noun(norm_np(subj_np[: w_hit[0]]))
                prop_id = norm_np(subj_np[w_hit[0] + w_hit[1] :])
                conds = [f"is={cls_id}", f"has={prop_id}"]
            elif i_hit:
                cls_id = lemmatize_noun(norm_np(subj_np[: i_hit[0]]))
                grp_id = norm_np(subj_np[i_hit[0] + i_hit[1] :])
                conds = [f"member_of={grp_id}"]
                if cls_id not in ("member", "person", "one", "user", "anyone", "everyone"):
                    conds.insert(0, f"is={cls_id}")
            else:
                cls_id = lemmatize_noun(norm_np(subj_np))
                conds = [f"is={cls_id}"]

            # Handle modal + main verb ("can deploy services", "can not delete logs")
            negated = False
            pred = ""
            obj_id = ""
            if verb_tok in _MODALS:
                _rm = rest.strip()
                if _rm.lower().startswith("not "):
                    negated = True
                    _rm = _rm[4:].strip()
                elif _rm.lower().startswith("never "):
                    negated = True
                    _rm = _rm[6:].strip()
                _rmp = _rm.split(None, 1)
                if len(_rmp) == 2 and _rmp[0].isalpha():
                    mv_lemma = lemmatize_verb(_rmp[0])
                    pred = f"{verb_tok}_{mv_lemma}" if mv_lemma != "be" else "is"
                    obj_id = norm_np(_rmp[1])
            elif verb_tok in ("is", "are"):
                rl0 = rest.lower()
                if rl0.startswith("not "):
                    negated = True
                    rest = rest[4:].strip()
                elif rl0.startswith("never "):
                    negated = True
                    rest = rest[6:].strip()
                pred = "is"
                obj_id = lemmatize_noun(norm_np(rest))
            elif verb_tok in ("has", "have"):
                pred = "has"
                obj_id = norm_np(rest)
            elif verb_tok == "does not":
                negated = True
                rparts = rest.split(None, 1)
                if len(rparts) == 2 and rparts[0].isalpha():
                    pred = _canonical_pred(lemmatize_verb(rparts[0]))
                    obj_id = norm_np(rparts[1])
            else:
                rl0 = rest.lower()
                if rl0.startswith("not "):
                    negated = True
                    rest = rest[4:].strip()
                elif rl0.startswith("never "):
                    negated = True
                    rest = rest[6:].strip()
                pred = _canonical_pred(lemmatize_verb(verb_tok))
                _pp_rest = rest
                for _p_prep in ("to ", "with ", "for ", "from ", "at ", "on ", "in "):
                    if _pp_rest.lower().startswith(_p_prep) and len(_pp_rest) > len(_p_prep):
                        pred = f"{pred}_{_p_prep.strip()}"
                        _pp_rest = _pp_rest[len(_p_prep) :].strip()
                        break
                obj_id = norm_np(_pp_rest)

            if conds and pred and obj_id:
                if negated:
                    grp = conds[-1].split("=", 1)[1]
                    removed = memory.retract_for_group(grp, pred, obj_id)
                    memory.assert_fact(grp, f"forall_not:{pred}", obj_id)
                    return {"status": "retracted_for_group", "group": grp, "pred": pred, "obj": obj_id, "removed": removed}
                if len(conds) == 1 and conds[0].startswith(("is=", "member_of=")):
                    ant = conds[0].split("=", 1)[1]
                    memory.assert_fact(ant, f"forall_implies:{pred}", obj_id)
                else:
                    sig = "&".join(conds)
                    memory.assert_fact(sig, f"{_CONJ_RULE_PREFIX}{pred}", obj_id)
                return {"status": "rule_asserted", "conds": conds, "pred": pred, "obj": obj_id}

    # B. Universal negative ("No X in Y has Z" / "No X can V Y" / "Nobody in/on/of Y V Z" / "No one ...")
    if s_first_w in ("no", "nobody"):
        no_toks = s.split()
        if s_first_w == "nobody" or (len(no_toks) >= 2 and no_toks[0].lower() == "no" and no_toks[1].lower() == "one"):
            _nb_off = 1 if s_first_w == "nobody" else 2
            if _nb_off + 2 < len(no_toks) and no_toks[_nb_off].lower() in ("in", "on", "of", "at"):
                _vi_nb = next(
                    (i for i in range(_nb_off + 2, len(no_toks))
                     if no_toks[i].lower() in ("is", "are", "has", "have", "can", "may", "must")
                     or (no_toks[i].isalpha() and no_toks[i].lower().endswith("s") and len(no_toks[i]) >= 4)),
                    -1,
                )
                if _vi_nb > _nb_off + 1:
                    grp = norm_np(" ".join(no_toks[_nb_off + 1 : _vi_nb]))
                    vt = no_toks[_vi_nb].lower()
                    rest = " ".join(no_toks[_vi_nb + 1 :]).strip()
                    if vt in _MODALS and rest:
                        _mmp = rest.split(None, 1)
                        pred = f"{vt}_{lemmatize_verb(_mmp[0])}" if len(_mmp) == 2 and _mmp[0].isalpha() else vt
                        obj_id = norm_np(_mmp[1]) if len(_mmp) == 2 and _mmp[0].isalpha() else norm_np(rest)
                    else:
                        pred = _canonical_pred(lemmatize_verb(vt))
                        obj_id = norm_np(rest) if rest else "_intrans"
                    removed = memory.retract_for_group(grp, pred, obj_id)
                    memory.assert_fact(grp, f"forall_not:{pred}", obj_id)
                    return {"status": "retracted_for_group", "group": grp, "pred": pred, "obj": obj_id, "removed": removed}
        m_idx = next((mi for mi in range(2, len(no_toks) - 2) if no_toks[mi].lower() in _MODALS), -1)
        m_idx = next((mi for mi in range(2, len(no_toks) - 1) if no_toks[mi].lower() in _MODALS), -1)
        if m_idx >= 2 and no_toks[m_idx + 1].isalpha():
            cls_n = lemmatize_noun(norm_np(" ".join(no_toks[1:m_idx])))
            mod_n = no_toks[m_idx].lower()
            v_n = lemmatize_verb(no_toks[m_idx + 1])
            o_n = norm_np(" ".join(no_toks[m_idx + 2 :])) if m_idx + 2 < len(no_toks) else "_intrans"
            if cls_n and v_n and o_n and " in " not in " ".join(no_toks[1:m_idx]).lower():
                p_n = f"{mod_n}_{v_n}" if v_n != "be" else "is"
                memory.retract_for_group(cls_n, p_n, o_n)
                memory.assert_fact(cls_n, f"forall_not:{p_n}", o_n)
                return {"status": "retracted_for_group", "group": cls_n, "pred": p_n, "obj": o_n}
        # "No <X> in/on/of <grp> <v> <rest>" (zero-regex)
        _pi_no = next((i for i in range(2, len(no_toks) - 3) if no_toks[i].lower() in ("in", "on", "of")), -1)
        if _pi_no >= 2:
            _vi_no = next(
                (i for i in range(_pi_no + 2, len(no_toks) - 1)
                 if no_toks[i].lower() in ("is", "are", "has", "have", "can", "may", "must")
                 or (no_toks[i].isalpha() and no_toks[i].lower().endswith("s") and len(no_toks[i]) >= 4)),
                -1,
            )
            if _vi_no > _pi_no + 1:
                grp = norm_np(" ".join(no_toks[_pi_no + 1 : _vi_no]))
                vt = no_toks[_vi_no].lower()
                rest = " ".join(no_toks[_vi_no + 1 :]).strip()
                if vt in _MODALS:
                    _mmp = rest.split(None, 1)
                    pred = f"{vt}_{lemmatize_verb(_mmp[0])}" if len(_mmp) == 2 and _mmp[0].isalpha() else vt
                    obj_id = norm_np(_mmp[1]) if len(_mmp) == 2 and _mmp[0].isalpha() else norm_np(rest)
                else:
                    pred = _canonical_pred(lemmatize_verb(vt))
                    obj_id = norm_np(rest)
                removed = memory.retract_for_group(grp, pred, obj_id)
                cls_tok = lemmatize_noun(norm_np(" ".join(no_toks[1:_pi_no])))
                stale_rules = {
                    f for f in memory.facts
                    if (
                        f[1] == f"{_CONJ_RULE_PREFIX}{pred}"
                        and f[2] == obj_id
                        and (f"member_of={grp}" in f[0] or f"is={grp}" in f[0])
                        and (not cls_tok or f"is={cls_tok}" in f[0] or f"member_of={cls_tok}" in f[0])
                    )
                    or (f[0] == grp and f[1] == f"forall_implies:{pred}" and f[2] == obj_id)
                }
                memory.facts -= stale_rules
                memory.assert_fact(grp, f"forall_not:{pred}", obj_id)
                for m_s in memory.members_of(grp):
                    memory.assert_fact(m_s, f"not:{pred}", obj_id)
                    if hasattr(memory, "negated_facts"):
                        memory.negated_facts.add((m_s, pred, obj_id))
                return {"status": "retracted_for_group", "group": grp, "removed": removed}
        # "No <cls> <verb> <obj>" without modal or "in <grp>" (e.g. "No intern has production write access")
        _no_vi = next(
            (i for i in range(2, len(no_toks) - 1)
             if no_toks[i].lower() in ("is", "are", "was", "were", "has", "have", "had", "owns", "holds")
             or (no_toks[i].isalpha() and (no_toks[i].lower().endswith("s") or no_toks[i].lower().endswith("ed")) and len(no_toks[i]) >= 4)),
            -1,
        )
        if _no_vi >= 2:
            cls_n = lemmatize_noun(norm_np(" ".join(no_toks[1:_no_vi])))
            pred = _canonical_pred(lemmatize_verb(no_toks[_no_vi]))
            obj_n = norm_np(" ".join(no_toks[_no_vi + 1 :]))
            if cls_n and pred and obj_n:
                memory.retract_for_group(cls_n, pred, obj_n)
                memory.assert_fact(cls_n, f"forall_not:{pred}", obj_n)
                return {"status": "retracted_for_group", "group": cls_n, "pred": pred, "obj": obj_n}

    # B2. Generic indefinite taxonomic/universal clauses:
    #     "A robin is a songbird" / "A bird has feathers" (stative present generic noun phrases)
    if s_first_w in ("a", "an"):
        _ind_toks = s.split()
        _ind_vi = next(
            (i for i in range(2, len(_ind_toks) - 1) if _ind_toks[i].lower() in ("is", "are", "has", "have")),
            -1,
        )
        if _ind_vi >= 2:
            _cls_s = lemmatize_noun(norm_np(" ".join(_ind_toks[1:_ind_vi])))
            _vt_i = _ind_toks[_ind_vi].lower()
            _rest_i = " ".join(_ind_toks[_ind_vi + 1 :]).strip()
            if _cls_s and _rest_i:
                if _vt_i in ("is", "are"):
                    _cls_o = lemmatize_noun(norm_np(_rest_i))
                    if _cls_o:
                        _assert_with_aliases(memory, _cls_s, "is", _cls_o, stack)
                        memory.assert_fact(_cls_s, "forall_implies:is", _cls_o)
                        return {"status": "taxonomic_is", "sub": _cls_s, "sup": _cls_o}
                else:
                    _obj_h = norm_np(_rest_i)
                    if _obj_h:
                        _assert_with_aliases(memory, _cls_s, "has", _obj_h, stack)
                        memory.assert_fact(_cls_s, "forall_implies:has", _obj_h)
                        return {"status": "taxonomic_has", "cls": _cls_s, "obj": _obj_h}

    # C. Multi-word passive voice (zero-regex):
    #    "<NP_obj> (is|was|were|are|has been|have been|had been|will be) [not] <V_pp> by <NP_subj>"
    _pp_main = _parse_passive_clause(s)
    if _pp_main is not None and _pp_main[3]:
        raw_obj, _p_neg_m, raw_vpp, raw_subj = _pp_main
        # Split trailing subordinate temporal/causal clause from passive agent (`by the engineer after it crashed`)
        _sub_tail = ""
        _rsl = raw_subj.lower()
        _best_sub = -1
        for _sw in (" after ", " before ", " when ", " while ", " because ", " since ", " although ", " though "):
            _sp = _rsl.find(_sw)
            if _sp > 0 and (_best_sub == -1 or _sp < _best_sub):
                _best_sub = _sp
        if _best_sub > 0:
            _sub_tail = raw_subj[_best_sub + 1 :].strip()
            raw_subj = raw_subj[:_best_sub].strip().rstrip(",")
        _rs_toks = raw_subj.split()
        _DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        if len(_rs_toks) >= 2 and _rs_toks[-1].lower() in ("yesterday", "today"):
            _rs_toks = _rs_toks[:-1]
        elif len(_rs_toks) >= 3 and _rs_toks[-2].lower() in ("last", "this"):
            _rs_toks = _rs_toks[:-2]
        elif len(_rs_toks) >= 3 and _rs_toks[-2].lower() == "on" and _rs_toks[-1].lower() in _DAYS:
            _rs_toks = _rs_toks[:-2]
        elif len(_rs_toks) >= 3 and _rs_toks[-2].lower() == "in" and len(_rs_toks[-1]) == 4 and _rs_toks[-1].isdigit():
            _rs_toks = _rs_toks[:-2]
        raw_subj_clean = " ".join(_rs_toks).strip()
        obj_id = stack.register(raw_obj, is_subject=False)
        subj_id = stack.register(raw_subj_clean, is_subject=True)
        v_lemma = lemmatize_verb(raw_vpp)
        v_3sg = v_lemma + ("s" if not v_lemma.endswith("s") else "")
        if v_lemma not in ("be",):
            _assert_with_aliases(memory, subj_id, v_lemma, obj_id, stack)
            if v_3sg != v_lemma:
                _assert_with_aliases(memory, subj_id, v_3sg, obj_id, stack)
            if raw_vpp.lower().endswith(("ed", "en")):
                stem = raw_vpp.lower()[:-2]
                legacy = stem + ("s" if not stem.endswith("s") else "")
                if legacy not in (v_lemma, v_3sg):
                    _assert_with_aliases(memory, subj_id, legacy, obj_id, stack)
            return {"status": "asserted_passive", "form": (v_lemma, subj_id, obj_id)}

    # C2. Functional AGM temporal update (zero-regex): "X joined G [on D]" / "X moved/transferred [from A] to B"
    _sl_c2 = s.lower()
    _DAYS_C2 = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    if " joined " in _sl_c2:
        _ji = _sl_c2.find(" joined ")
        _j_subj = stack.register(s[:_ji].strip(), is_subject=True)
        _j_rhs = s[_ji + 8 :].strip()
        for _dw in _DAYS_C2:
            if _j_rhs.lower().endswith(f" on {_dw}"):
                _j_rhs = _j_rhs[: -len(f" on {_dw}")].strip()
                break
        _j_grp = stack.register(_j_rhs, is_subject=False)
        for _sf in [f for f in list(memory.facts) if f[1] in ("member_of", "on") and (f[0] == _j_subj or stack.aliases.get(f[0]) == _j_subj)]:
            memory.facts.discard(_sf)
        _assert_with_aliases(memory, _j_subj, "member_of", _j_grp, stack)
        _assert_with_aliases(memory, _j_subj, "on", _j_grp, stack)
        return {"status": "revised_membership", "form": ("member_of", _j_subj, _j_grp)}

    for _mv_w in (" moved ", " relocated ", " transferred ", " migrated "):
        _mvi = _sl_c2.find(_mv_w)
        if _mvi > 0:
            _mv_rhs = s[_mvi + len(_mv_w) :].strip()
            for _dw in _DAYS_C2:
                if _mv_rhs.lower().endswith(f" on {_dw}"):
                    _mv_rhs = _mv_rhs[: -len(f" on {_dw}")].strip()
                    break
            _mv_rl = _mv_rhs.lower()
            old_loc: Optional[str] = None
            new_loc_raw = ""
            if _mv_rl.startswith("from ") and " to " in _mv_rl:
                _ti_m = _mv_rl.find(" to ")
                old_loc = norm_np(_mv_rhs[5:_ti_m].strip())
                new_loc_raw = _mv_rhs[_ti_m + 4 :].strip()
            elif _mv_rl.startswith("to "):
                new_loc_raw = _mv_rhs[3:].strip()
            elif _mv_rl.startswith("from "):
                old_loc = norm_np(_mv_rhs[5:].strip())
            if new_loc_raw or old_loc:
                subj_id = stack.register(s[:_mvi].strip(), is_subject=True)
                stale = [f for f in list(memory.facts) if f[1] in ("lives_in", "member_of", "on") and (f[0] == subj_id or stack.aliases.get(f[0]) == subj_id)]
                for sf in stale:
                    memory.facts.discard(sf)
                if old_loc:
                    for _rp in ("lives_in", "member_of", "on"):
                        memory.retract_fact(subj_id, _rp, old_loc)
                        memory.assert_fact(subj_id, f"not:{_rp}", old_loc)
                if new_loc_raw:
                    new_loc = stack.register(new_loc_raw, is_subject=False)
                    _pred_mv = "member_of" if _mv_w.strip() == "transferred" and any(w in new_loc_raw.lower() for w in ("team", "group", "dept", "department", "squad")) else "lives_in"
                    _assert_with_aliases(memory, subj_id, _pred_mv, new_loc, stack)
                    if _pred_mv == "member_of":
                        _assert_with_aliases(memory, subj_id, "on", new_loc, stack)
                    return {"status": "revised_functional", "form": (_pred_mv, subj_id, new_loc)}
                return {"status": "retracted_membership", "form": ("not:member_of", subj_id, old_loc)}

    for _lv_w in (" lives in ", " lived in ", " resides in ", " resided in ", " stays in "):
        _lvi = _sl_c2.find(_lv_w)
        if _lvi > 0:
            subj_id = stack.register(s[:_lvi].strip(), is_subject=True)
            loc_id = stack.register(s[_lvi + len(_lv_w) :].strip(), is_subject=False)
            stale = [f for f in list(memory.facts) if f[1] == "lives_in" and (f[0] == subj_id or stack.aliases.get(f[0]) == subj_id)]
            for sf in stale:
                memory.facts.discard(sf)
            _assert_with_aliases(memory, subj_id, "lives_in", loc_id, stack)
            return {"status": "asserted", "form": ("lives_in", subj_id, loc_id)}

    # C3. Comparative partial-order facts (zero-regex): "X is <adj>er than Y" / "X is more/less <adj> than Y"
    _ANTONYMS = {
        "tall": "short", "short": "tall", "old": "young", "young": "old",
        "fast": "slow", "slow": "fast", "heavy": "light", "light": "heavy",
        "large": "small", "small": "large", "big": "small", "cheap": "expensive",
        "expensive": "cheap", "high": "low", "low": "high", "strong": "weak",
        "weak": "strong", "long": "short", "rich": "poor", "poor": "rich",
        "warm": "cold", "cold": "warm", "hot": "cold", "bright": "dark",
    }
    if " than " in _sl_c2:
        _thi = _sl_c2.find(" than ")
        _lhs_th = s[:_thi].strip()
        _rhs_th = s[_thi + 6 :].strip()
        _lhs_tl = _lhs_th.lower()
        for _cw in (" is ", " are ", " was ", " were "):
            _cwi = _lhs_tl.find(_cw)
            if _cwi > 0 and _rhs_th:
                _mid_t = _lhs_th[_cwi + len(_cw) :].strip().split()
                a_id = stack.register(_lhs_th[:_cwi].strip(), is_subject=True)
                b_id = stack.register(_rhs_th, is_subject=False)
                adj = ""
                if len(_mid_t) == 2 and _mid_t[0].lower() in ("more", "less") and _mid_t[1].isalpha():
                    adj = _mid_t[1].lower()
                    if _mid_t[0].lower() == "less":
                        a_id, b_id = b_id, a_id
                elif len(_mid_t) == 1 and _mid_t[0].isalpha() and len(_mid_t[0]) >= 5 and _mid_t[0].lower().endswith("er"):
                    raw_er = _mid_t[0].lower()
                    if raw_er.endswith("ier"):
                        adj = raw_er[:-3] + "y"
                    elif raw_er in ("bigger", "hotter", "fatter", "thinner"):
                        adj = raw_er[:-3]
                    elif raw_er in ("larger", "wider", "closer", "nicer", "safer", "later"):
                        adj = raw_er[:-1]
                    else:
                        adj = raw_er[:-2]
                if adj:
                    _assert_with_aliases(memory, a_id, f"cmp_gt:{adj}", b_id, stack)
                    if adj in _ANTONYMS:
                        _assert_with_aliases(memory, b_id, f"cmp_gt:{_ANTONYMS[adj]}", a_id, stack)
                    return {"status": "asserted_comparative", "form": (f"cmp_gt:{adj}", a_id, b_id)}

    # C4. Numeric scalar measurements (zero-regex): "Laptop costs $1200" / "Box weighs 15"
    _NUM_VERBS = {"cost", "costs", "weigh", "weighs", "measure", "measures", "score", "scores", "earn", "earns"}
    _ntoks = s.split()
    for _ni in range(1, len(_ntoks) - 1):
        if _ntoks[_ni].lower() in _NUM_VERBS:
            _nv_raw = _ntoks[_ni + 1].lstrip("$").rstrip(".,;:?!")
            _nv_chk = _nv_raw[1:] if _nv_raw.startswith("-") else _nv_raw
            if _nv_chk and _nv_chk.replace(".", "", 1).isdigit():
                ent_id = stack.register(" ".join(_ntoks[:_ni]), is_subject=True)
                attr = lemmatize_verb(_ntoks[_ni])
                _assert_with_aliases(memory, ent_id, f"num:{attr}", _nv_raw, stack)
                return {"status": "asserted_numeric", "form": (f"num:{attr}", ent_id, _nv_raw)}

    # C5. Resolve leading possessive ("Her/His/Its/Their <noun> ...") to last subject (zero-regex)
    if stack.last_subject:
        _pt_in = s.split()
        _pt_out: List[str] = []
        _pi_k = 0
        while _pi_k < len(_pt_in):
            if _pt_in[_pi_k].lower() in ("his", "her", "its", "their") and _pi_k + 1 < len(_pt_in):
                _nw = _pt_in[_pi_k + 1]
                _nb = _nw.rstrip(".,;:?!")
                _nt = _nw[len(_nb) :]
                if _nb and all(ch.isalnum() or ch == "_" for ch in _nb):
                    _pt_out.append(f"{stack.last_subject}_{_nb.lower()}{_nt}")
                    _pi_k += 2
                    continue
            _pt_out.append(_pt_in[_pi_k])
            _pi_k += 1
        s = " ".join(_pt_out)

    # D. Try short canonical CCG first for exact 3-token compatibility
    if len(s.split()) <= 4 and not any(w in s.lower().split() for w in ("every", "all", "can", "may", "must", "still", "never")):
        ev = ccg.execute_on_memory(s, memory)
        form = ev.get("form")
        if ev.get("status") == "asserted" and isinstance(form, tuple) and len(form) == 3:
            p_raw, sub_raw, obj_raw = str(form[0]), str(form[1]), str(form[2])
            s_id = stack.register(sub_raw, is_subject=True)
            o_id = stack.register(obj_raw, is_subject=False)
            p_lem = _canonical_pred(lemmatize_verb(p_raw))
            if p_lem != p_raw:
                _assert_with_aliases(memory, s_id, p_lem, o_id, stack)
            return ev

    # E. General multi-word modal / active clause (zero-regex)
    _etoks = s.split()
    _emi = next((i for i in range(1, len(_etoks) - 1) if _etoks[i].lower() in _MODALS), -1)
    if _emi >= 1:
        _sub_e = _etoks[:_emi]
        if len(_sub_e) >= 2 and _sub_e[-1].lower() in ("still", "also", "always"):
            _sub_e = _sub_e[:-1]
        _rest_e = _etoks[_emi + 1 :]
        neg = False
        if _rest_e and _rest_e[0].lower() in ("not", "never"):
            neg = True
            _rest_e = _rest_e[1:]
        if _sub_e and _rest_e and _rest_e[0].isalpha():
            subj_id = stack.register(" ".join(_sub_e), is_subject=True)
            modal = _etoks[_emi].lower()
            v_lem = lemmatize_verb(_rest_e[0])
            obj_id = stack.register(" ".join(_rest_e[1:]), is_subject=False) if len(_rest_e) > 1 else "_intrans"
            pred = f"{modal}_{v_lem}" if v_lem != "be" else "is"
            if neg:
                memory.retract_fact(subj_id, pred, obj_id)
                _assert_with_aliases(memory, subj_id, f"not:{pred}", obj_id, stack)
                return {"status": "retracted", "form": ("not", (pred, subj_id, obj_id))}
            _assert_with_aliases(memory, subj_id, pred, obj_id, stack)
            return {"status": "asserted", "form": (pred, subj_id, obj_id)}

    # F. General negated verb (zero-regex): "<Subj_NP> (does|do|did|has|have|had) (not|never) <verb> <obj>"
    for _fi in range(1, len(_etoks) - 3):
        if _etoks[_fi].lower() in ("does", "do", "did", "has", "have", "had") and _etoks[_fi + 1].lower() in ("not", "never") and _etoks[_fi + 2].isalpha():
            subj_id = stack.register(" ".join(_etoks[:_fi]), is_subject=True)
            v_lem = _canonical_pred(lemmatize_verb(_etoks[_fi + 2]))
            obj_id = stack.register(" ".join(_etoks[_fi + 3 :]), is_subject=False)
            memory.retract_fact(subj_id, v_lem, obj_id)
            _assert_with_aliases(memory, subj_id, f"not:{v_lem}", obj_id, stack)
            return {"status": "retracted", "form": ("not", (v_lem, subj_id, obj_id))}

    # G. General copula (zero-regex): "<Subj_NP> [still|also] (is|are|was|were) [not|never] <Obj_NP>"
    _g_ci = next((i for i in range(1, len(_etoks) - 1) if _etoks[i].lower() in ("is", "are", "was", "were")), -1)
    if _g_ci >= 1:
        _sub_g = _etoks[:_g_ci]
        if len(_sub_g) >= 2 and _sub_g[-1].lower() in ("still", "also"):
            _sub_g = _sub_g[:-1]
        _rhs_g = _etoks[_g_ci + 1 :]
        neg = False
        if _rhs_g and _rhs_g[0].lower() in ("not", "never"):
            neg = True
            _rhs_g = _rhs_g[1:]
        if _sub_g and _rhs_g:
            subj_id = stack.register(" ".join(_sub_g), is_subject=True)
            rhs = " ".join(_rhs_g).strip()
            rhs_l = rhs.lower()
            mem_rest: Optional[str] = None
            for mpfx in ("a member of ", "member of ", "member_of ", "part of ", "in ", "on "):
                if rhs_l.startswith(mpfx):
                    mem_rest = rhs[len(mpfx) :].strip()
                    break
            if mem_rest:
                grp_id = stack.register(mem_rest, is_subject=False)
                if neg:
                    memory.retract_fact(subj_id, "member_of", grp_id)
                else:
                    _assert_with_aliases(memory, subj_id, "member_of", grp_id, stack)
                return {"status": "asserted", "form": ("member_of", subj_id, grp_id)}
            obj_raw_id = norm_np(rhs)
            obj_id = lemmatize_noun(obj_raw_id) if "_" not in obj_raw_id else obj_raw_id
            stack.register(rhs, is_subject=False)
            if neg:
                memory.retract_fact(subj_id, "is", obj_id)
                _assert_with_aliases(memory, subj_id, "not:is", obj_id, stack)
                return {"status": "retracted", "form": ("not", ("is", subj_id, obj_id))}
            _assert_with_aliases(memory, subj_id, "is", obj_id, stack)
            if obj_raw_id != obj_id:
                _assert_with_aliases(memory, subj_id, "is", obj_raw_id, stack)
            return {"status": "asserted", "form": ("is", subj_id, obj_id)}

    # G9. Intransitive auxiliary negation: "<Subj> did/does/do not <verb>"
    _w_neg = s.split()
    if len(_w_neg) >= 4 and _w_neg[-2].lower() == "not" and _w_neg[-3].lower() in ("did", "does", "do") and _w_neg[-1].isalpha():
        _sn_id = stack.register(" ".join(_w_neg[:-3]), is_subject=True)
        _vn_id = _canonical_pred(lemmatize_verb(_w_neg[-1].lower()))
        _assert_with_aliases(memory, _sn_id, f"not:{_vn_id}", "event", stack)
        return {"status": "retracted_event", "form": (f"not:{_vn_id}", _sn_id, "event")}

    # H. General multi-word active transitive clause: locate main finite verb token (zero-regex)
    words = s.split()
    best_v_idx: Optional[int] = None
    for i in range(1, len(words) - 1):
        wl = "".join(c for c in words[i].lower() if "a" <= c <= "z")
        if not wl or wl in _DETERMINERS or wl in _TITLES or wl in _STOP_ADJ_SKIP:
            continue
        if wl in ("of", "in", "on", "to", "for", "with", "at", "by", "from", "as", "into", "between", "and", "or"):
            continue
        # Finite verb heuristic: known irregular, known CCG verb, ends with -s (not title/proper), or ends with -ed
        is_cap = words[i][0].isupper()
        if wl in _IRREGULAR_VERBS or wl in ccg.lexicon:
            best_v_idx = i
            break
        if not is_cap and (wl.endswith("ed") or (wl.endswith("s") and not wl.endswith(("ss", "us", "is")) and len(wl) >= 4)):
            best_v_idx = i
            break

    if best_v_idx is not None:
        subj_toks = list(words[:best_v_idx])
        while len(subj_toks) > 1 and subj_toks[-1].lower() in ("still", "also", "always", "never", "currently", "already", "recently"):
            subj_toks.pop()
        raw_subj = " ".join(subj_toks).strip()
        raw_verb = "".join(c for c in words[best_v_idx] if c.isalpha()).lower()
        obj_toks = list(words[best_v_idx + 1 :])
        if obj_toks and obj_toks[-1].lower() in ("yesterday", "today"):
            obj_toks.pop()
        elif len(obj_toks) >= 2 and obj_toks[-2].lower() == "last":
            obj_toks = obj_toks[:-2]
        elif len(obj_toks) >= 2 and obj_toks[-2].lower() == "on" and obj_toks[-1].lower().endswith("day"):
            obj_toks = obj_toks[:-2]
        elif len(obj_toks) >= 2 and obj_toks[-2].lower() == "in" and len(obj_toks[-1]) == 4 and obj_toks[-1].isdigit():
            obj_toks = obj_toks[:-2]
        raw_obj_clean = " ".join(obj_toks).strip()
        subj_id = stack.register(raw_subj, is_subject=True) or norm_np(raw_subj) or raw_subj.lower().replace(" ", "_")
        # Prepositional verb absorption ("depends on cache B" -> pred="depend_on", obj="cache_b")
        _ro_low = raw_obj_clean.lower()
        _v_prep = ""
        for _vp_pfx in ("on ", "to ", "with ", "from ", "into ", "upon ", "for "):
            if _ro_low.startswith(_vp_pfx) and len(raw_obj_clean) > len(_vp_pfx):
                _v_prep = _vp_pfx.strip()
                raw_obj_clean = raw_obj_clean[len(_vp_pfx) :].strip()
                break
        # Handle "X leads the Orion team" -> also register object entity for "the latter"
        obj_id = stack.register(raw_obj_clean, is_subject=False) or norm_np(raw_obj_clean) or raw_obj_clean.lower().replace(" ", "_")
        v_lem = lemmatize_verb(raw_verb)
        pred = _canonical_pred(v_lem)
        if _v_prep:
            _assert_with_aliases(memory, subj_id, f"{pred}_{_v_prep}", obj_id, stack)
        else:
            _assert_with_aliases(memory, subj_id, pred, obj_id, stack)
            if raw_verb != pred:
                _assert_with_aliases(memory, subj_id, raw_verb, obj_id, stack)
        # Possession synonym equivalence (holds/possesses/retains -> has)
        if not _v_prep and v_lem in _POSSESSION_VERBS and pred != "has":
            _assert_with_aliases(memory, subj_id, "has", obj_id, stack)
        # Agentive noun deduction ("Elena leads Orion" -> "Elena is leader"; skip phrasal particles like "step down")
        if not _v_prep and obj_id not in ("up", "down", "in", "out", "off", "away", "back", "over"):
            agent = verb_to_agent_noun(v_lem)
            if agent:
                _assert_with_aliases(memory, subj_id, "is", agent, stack)
        return {"status": "asserted", "form": (f"{pred}_{_v_prep}" if _v_prep else pred, subj_id, obj_id)}

    # H2. Simple finite intransitive clause: "<Subj> <verb_s/ed>" (e.g., "Disk C fails")
    if len(words) >= 2 and words[-1].isalpha():
        _iv_raw = words[-1].lower()
        if _iv_raw not in _DETERMINERS and _iv_raw not in _MODALS and (
            _iv_raw in _IRREGULAR_VERBS
            or _iv_raw in ccg.lexicon
            or _iv_raw.endswith("ed")
            or (_iv_raw.endswith("s") and not _iv_raw.endswith(("ss", "us", "is")) and len(_iv_raw) >= 4)
        ):
            _isub_raw = " ".join(words[:-1]).strip()
            if _isub_raw:
                _isub_id = stack.register(_isub_raw, is_subject=True) or norm_np(_isub_raw)
                _iv_pred = _canonical_pred(lemmatize_verb(_iv_raw))
                _assert_with_aliases(memory, _isub_id, _iv_pred, "event", stack)
                _assert_with_aliases(memory, _isub_id, _iv_pred, "_intrans", stack)
                return {"status": "asserted_event", "form": (_iv_pred, _isub_id, "event")}

    ccg_res = ccg.execute_on_memory(s, memory)
    if isinstance(ccg_res, dict) and ccg_res.get("status") not in (None, "no_op", "unparsed", "unsupported"):
        return ccg_res

    # I. General ticket-prefix / backtick / elliptical commit-VP normalization (zero-regex)
    s_norm = s.replace("`", "")
    # Strip trailing emoji shortcodes like ":smile_cat:"
    toks_n = [t for t in s_norm.split() if not (len(t) >= 3 and t.startswith(":") and t.endswith(":"))]
    # Strip leading "<Action> #<digits> (--|:)" ticket prefix
    if len(toks_n) >= 4 and toks_n[1].startswith("#") and toks_n[1][1:].isdigit() and toks_n[2] in ("--", "-", ":"):
        toks_n = toks_n[3:]
    elif len(toks_n) >= 3 and toks_n[0].startswith("#") and toks_n[0][1:].isdigit():
        toks_n = toks_n[2:] if toks_n[1] in ("--", "-", ":") else toks_n[1:]
    if len(toks_n) >= 2:
        w0 = "".join(c for c in toks_n[0].lower() if "a" <= c <= "z")
        v_idx_e: Optional[int] = None
        subj_e = "patch"
        if w0 in ("should", "would", "could", "must", "may", "can", "will") and len(toks_n) >= 3:
            v_idx_e = 1
        elif w0.endswith(("ed", "s")) and w0 not in ("this", "these", "those", "its", "his", "hers", "thus"):
            v_idx_e = 0
        else:
            for j in range(1, len(toks_n) - 1):
                wj = "".join(c for c in toks_n[j].lower() if "a" <= c <= "z")
                if wj in _IRREGULAR_VERBS or wj in ccg.lexicon or wj.endswith("ed") or (wj.endswith("s") and not wj.endswith(("ss", "us", "is")) and len(wj) >= 4):
                    v_idx_e = j
                    raw_s_e = " ".join(toks_n[:j]).strip()
                    subj_e = norm_np(raw_s_e) or raw_s_e.lower().replace(" ", "_") or "patch"
                    break
        if v_idx_e is not None and v_idx_e + 1 < len(toks_n):
            rv = "".join(c for c in toks_n[v_idx_e].lower() if "a" <= c <= "z")
            if rv:
                pred_e = _canonical_pred(lemmatize_verb(rv))
                obj_e = norm_np(" ".join(toks_n[v_idx_e + 1 :]))
                if pred_e and obj_e:
                    subj_id_e = (stack.register(subj_e, is_subject=True) or subj_e) if subj_e != "patch" else "patch"
                    _assert_with_aliases(memory, subj_id_e, pred_e, obj_e, stack)
                    return {"status": "asserted", "form": (pred_e, subj_id_e, obj_e)}
    return ccg_res


def deduce_fol_extended(memory: Any, max_rounds: int = 10) -> int:
    """Exact forward-chaining Horn/Datalog fixpoint deduction over `FirstOrderAGMMemory`.

    Supports:
      - Transitive `is` / `member_of` taxonomy inheritance
      - Single-antecedent universal rules (`forall_implies:<pred>`)
      - Multi-antecedent conjunctive Horn rules (`forall_conj:<pred>`)
      - Explicit negation blocking (`not:<pred>`)
    """
    added = 0
    for _ in range(max_rounds):
        new_facts: Set[Tuple[str, str, str]] = set()
        facts = list(memory.facts)
        fact_set = memory.facts

        # Index all entities by facts
        single_rules = [
            (ant, p.split(":", 1)[1], obj)
            for (ant, p, obj) in facts
            if p.startswith("forall_implies:")
        ]
        not_rules = [
            (ant, p.split(":", 1)[1], obj)
            for (ant, p, obj) in facts
            if p.startswith("forall_not:")
        ]
        conj_rules: List[Tuple[List[Tuple[str, str]], str, str]] = []
        for sig, p, obj in facts:
            if p.startswith(_CONJ_RULE_PREFIX):
                r_pred = p[len(_CONJ_RULE_PREFIX):]
                conds = []
                for part in sig.split("&"):
                    if "=" in part:
                        cp, co = part.split("=", 1)
                        conds.append((cp, co))
                if conds:
                    conj_rules.append((conds, r_pred, obj))

        # 1. Single-antecedent rules + transitive `is`
        all_entities: Set[str] = set()
        for subj, p, cls in facts:
            if p.startswith("not:") and not subj.startswith("not_forall:"):
                all_entities.add(subj)
                continue
            if p.startswith(("forall_", "not:")):
                continue
            all_entities.add(subj)
            if p in ("is", "member_of"):
                for _prep_sep in ("_on_the_", "_in_the_", "_of_the_", "_at_the_", "_on_", "_in_", "_of_", "_at_"):
                    if _prep_sep in cls:
                        _role_p, _grp_p = cls.split(_prep_sep, 1)
                        if _role_p and _grp_p:
                            if (subj, "is", _role_p) not in fact_set:
                                new_facts.add((subj, "is", _role_p))
                            if (subj, "member_of", _grp_p) not in fact_set:
                                new_facts.add((subj, "member_of", _grp_p))
                        break
            if p in ("is", "member_of"):
                for ant, r_pred, r_obj in not_rules:
                    if cls == ant:
                        nf = (subj, f"not:{r_pred}", r_obj)
                        if nf not in fact_set:
                            new_facts.add(nf)
                        if (subj, r_pred, r_obj) in memory.facts:
                            memory.facts.discard((subj, r_pred, r_obj))
                for ant, r_pred, r_obj in single_rules:
                    if cls == ant and (subj, f"not:{r_pred}", r_obj) not in fact_set:
                        cand = (subj, r_pred, r_obj)
                        if cand not in fact_set:
                            new_facts.add(cand)
                # Transitive is/is
                for s2, p2, o2 in facts:
                    if s2 == cls and p2 == "is" and o2 != subj:
                        cand = (subj, "is", o2)
                        if cand not in fact_set and (subj, "not:is", o2) not in fact_set:
                            new_facts.add(cand)

        # 1b. Contrapositive modus tollens for single-antecedent universal rules:
        #     `Every C V O` + `(x, not:V, O)` |- `(x, not:is, C)`
        for ant, r_pred, r_obj in single_rules:
            for ent in all_entities:
                if ent.startswith("not_forall:"):
                    continue
                if (ent, f"not:{r_pred}", r_obj) in fact_set:
                    nf_cls = (ent, "not:is", ant)
                    if nf_cls not in fact_set and (ent, "is", ant) not in fact_set:
                        new_facts.add(nf_cls)

        # 2. Conjunctive Horn rules (e.g. is(x, leader) & has(x, root_access) -> can_deploy(x, services))
        def _lit_holds(ent_x: str, cp_x: str, co_x: str) -> bool:
            if cp_x == "is" and co_x in ("thing", "entity") and not ent_x.startswith(("forall", "not_forall", "is=")):
                return True
            if (ent_x, cp_x, co_x) in fact_set:
                return True
            if cp_x == "is" and (ent_x, "member_of", co_x) in fact_set:
                return True
            if not cp_x.startswith("not:"):
                if any(fs == ent_x and fp == cp_x and (fo == co_x or fo.endswith("_" + co_x)) for fs, fp, fo in fact_set):
                    return True
            if cp_x.startswith("not:"):
                _base_p = cp_x[4:]
                if any(fs == ent_x and fp == cp_x and (fo == co_x or fo.endswith("_" + co_x)) for fs, fp, fo in fact_set):
                    return True
                for _prep_s in ("_in_", "_at_", "_on_"):
                    if _prep_s in _base_p:
                        _vp_s, _op_s = _base_p.split(_prep_s, 1)
                        _prep_k = _prep_s.strip("_")
                        if (ent_x, f"not:{_vp_s}", f"{_prep_k}_{co_x}") in fact_set:
                            return True
            return False

        def _neg_lit(cp_x: str) -> str:
            return cp_x[4:] if cp_x.startswith("not:") else f"not:{cp_x}"

        for conds, r_pred, r_obj in conj_rules:
            for ent in all_entities:
                if (ent, f"not:{r_pred}", r_obj) in fact_set:
                    continue
                if all(_lit_holds(ent, cp, co) for cp, co in conds):
                    cand = (ent, r_pred, r_obj)
                    if cand not in fact_set:
                        new_facts.add(cand)
            # 2b. Conjunctive Horn Modus Tollens: (C0 & C1 -> R) + ~R + C_other => ~C_k
            for ent in all_entities:
                if (ent, f"not:{r_pred}", r_obj) in fact_set:
                    sat = [_lit_holds(ent, cp, co) for cp, co in conds]
                    if sat.count(False) == 1:
                        miss_i = sat.index(False)
                        mp, mo = conds[miss_i]
                        neg_p = _neg_lit(mp)
                        neg_c = (ent, neg_p, mo)
                        if neg_c not in fact_set and (ent, mp, mo) not in fact_set:
                            new_facts.add(neg_c)
                            for _pk in ("_in_", "_at_", "_on_"):
                                _prep_mid = _pk.strip("_")
                                if mo.startswith(f"{_prep_mid}_") and not neg_p.startswith("not:"):
                                    new_facts.add((ent, f"{neg_p}{_pk}{mo[len(_prep_mid) + 1:]}", "true"))
                                elif mo.startswith(f"{_prep_mid}_") and neg_p.startswith("not:"):
                                    new_facts.add((ent, f"not:{neg_p[4:]}{_pk}{mo[len(_prep_mid) + 1:]}", "true"))
        for ocr in getattr(memory, "_obj_conj_rules", ()):
            for ent in all_entities:
                if ent.startswith("not_forall:"):
                    continue
                if all(
                    (ent, cp, co) in fact_set
                    or (cp == "is" and (ent, "member_of", co) in fact_set)
                    for cp, co in ocr["conds"]
                ):
                    cand = (ocr["subj"], ocr["pred"], ent)
                    if (ocr["subj"], f"not:{ocr['pred']}", ent) not in fact_set and cand not in fact_set:
                        new_facts.add(cand)

        # 3. Transitive closure on comparative partial orders (`cmp_gt:<adj>`)
        cmp_edges: Dict[str, List[Tuple[str, str]]] = {}
        for fs, fp, fo in facts:
            if fp.startswith("cmp_gt:"):
                cmp_edges.setdefault(fp, []).append((fs, fo))
        for fp, edges in cmp_edges.items():
            by_src: Dict[str, List[str]] = {}
            for u, v in edges:
                by_src.setdefault(u, []).append(v)
            for u, v in edges:
                for w in by_src.get(v, ()):
                    if u != w and (u, fp, w) not in fact_set:
                        new_facts.add((u, fp, w))

        # 3b. Transitive closure on temporal partial orders (`temp_before`)
        t_edges = [(fs, fo) for fs, fp, fo in facts if fp == "temp_before"]
        if t_edges:
            t_adj: Dict[str, List[str]] = {}
            for u, v in t_edges:
                t_adj.setdefault(u, []).append(v)
            for u, v in t_edges:
                for w in t_adj.get(v, ()):
                    if u != w and (u, "temp_before", w) not in fact_set:
                        new_facts.add((u, "temp_before", w))

        # 3c. Restrictive `only` rules: VP(x) -> C(x) & Cond(x); contrapositive ~Cond(x) -> ~VP(x)
        for orule in getattr(memory, "_only_rules", ()):
            for ent in list(all_entities):
                if ent.startswith("not_forall:"):
                    continue
                if (ent, orule["pred"], orule["obj"]) in fact_set:
                    if (ent, "is", orule["cls"]) not in fact_set:
                        new_facts.add((ent, "is", orule["cls"]))
                    if orule["cond_pred"] and orule["cond_obj"]:
                        cf_t = (ent, orule["cond_pred"], orule["cond_obj"])
                        if cf_t not in fact_set:
                            new_facts.add(cf_t)
                # Contrapositive: explicitly lacks condition => cannot VP
                cp_r, co_r = orule["cond_pred"], orule["cond_obj"]
                if cp_r and co_r and any(
                    fs == ent and fp == f"not:{cp_r}" and _match_obj(co_r, fo, {})
                    for fs, fp, fo in facts
                ):
                    nf = (ent, f"not:{orule['pred']}", orule["obj"])
                    if nf not in fact_set:
                        new_facts.add(nf)
                # Contrapositive on class: explicitly not:is(ent, C) => cannot VP
                if (ent, "not:is", orule["cls"]) in fact_set:
                    nf = (ent, f"not:{orule['pred']}", orule["obj"])
                    if nf not in fact_set:
                        new_facts.add(nf)

        # 3d. Disjunctive syllogism: (P | Q) & ~Q |- P, and (P | Q) & ~P |- Q
        #     Plus functional location exclusivity: (x, loc_pred, L1) & L1 != L2 |- not:loc_pred(x, L2)
        _NON_LOC_GROUPS = frozenset({
            "team", "group", "club", "org", "dept", "department", "committee",
            "class", "squad", "engineering", "sales", "marketing", "finance", "ops", "security",
        })
        def _is_functional_loc_clash(sx: str, px: str, ox: str) -> bool:
            if px in ("located_in", "lives_in", "works_in", "at"):
                return any(fs == sx and fp == px and fo != ox for fs, fp, fo in facts)
            if px == "member_of" and "_" not in ox and ox not in _NON_LOC_GROUPS:
                return any(
                    fs == sx and fp == "member_of" and fo != ox
                    and "_" not in fo and fo not in _NON_LOC_GROUPS
                    for fs, fp, fo in facts
                )
            return False
        for f_left, f_right in getattr(memory, "_disj_rules", ()):
            s1, p1, o1 = f_left
            s2, p2, o2 = f_right
            if (s1, f"not:{p1}", o1) in fact_set or _is_functional_loc_clash(s1, p1, o1) or any(
                fs == s1 and fp == f"not:{p1}" and _match_obj(o1, fo, {}) for fs, fp, fo in facts
            ):
                if f_right not in fact_set:
                    new_facts.add(f_right)
            if (s2, f"not:{p2}", o2) in fact_set or _is_functional_loc_clash(s2, p2, o2) or any(
                fs == s2 and fp == f"not:{p2}" and _match_obj(o2, fo, {}) for fs, fp, fo in facts
            ):
                if f_left not in fact_set:
                    new_facts.add(f_left)

        # 4. Defeasible universal rules (`Every C V O, unless E EO`)
        for dr in getattr(memory, "_defeasible_rules", ()):
            cls_c = dr["cls"]
            members = {
                fs for fs, fp, fo in facts
                if fp == "is" and (fo == cls_c or lemmatize_noun(fo) == cls_c)
            }
            for x in members:
                e_obj_lem = lemmatize_verb(dr["e_obj"])
                has_exc = any(
                    fs == x and (
                        (_match_pred(dr["e_pred"], fp) and _match_obj(dr["e_obj"], fo, {}))
                        or (dr["e_pred"] == "is" and fp == f"passive:{e_obj_lem}" and fo == "true")
                    )
                    for fs, fp, fo in facts
                )
                excepted = (not has_exc) if dr["e_neg"] else has_exc
                target = (x, f"not:{dr['pred']}" if excepted else dr["pred"], dr["obj"])
                if target not in fact_set:
                    new_facts.add(target)

        # 5. Counterfactual modus ponens & tollens:
        raw_clauses = getattr(memory, "_raw_clauses", ())
        for cf in getattr(memory, "_cf_rules", ()):
            q_stem = cf["q_stem"].lower()
            if len(q_stem) < 3:
                continue
            _stem_forms = {q_stem + sfx for sfx in ("", "s", "es", "ed", "d", "ing")}
            if q_stem[-1].isalpha():
                _stem_forms.add(q_stem + q_stem[-1] + "ed")
                _stem_forms.add(q_stem + q_stem[-1] + "ing")
            q_words = {w for w in cf["q_subj"].split("_") if len(w) >= 4}
            for rc in raw_clauses:
                rl = rc.lower()
                if rl.startswith("if "):
                    continue
                rc_toks = set(_alpha_words(rl))
                if not (rc_toks & _stem_forms):
                    continue
                domain_ok = (not q_words) or any(
                    any(qw[:5] == rt[:5] for rt in rc_toks if len(rt) >= 4)
                    for qw in q_words
                )
                if not domain_ok:
                    continue
                obs_neg = bool(_has_neg_tok(rl))
                # Modus tollens fires when observed polarity contradicts consequent polarity
                if obs_neg != cf["q_neg"]:
                    if cf["p_verb"].startswith("is:"):
                        _pv_obj = cf["p_verb"][3:]
                        tfact = (cf["p_subj"], "is" if cf["p_neg"] else "not:is", _pv_obj)
                    else:
                        inferred_pred = cf["p_verb"] if cf["p_neg"] else f"not:{cf['p_verb']}"
                        tfact = (cf["p_subj"], inferred_pred, "event")
                    if tfact not in fact_set:
                        new_facts.add(tfact)
            # Modus ponens: observed antecedent matches p_subj/p_verb/p_neg -> assert q_subj q_stem
            _pv_raw = cf["p_verb"][3:] if cf["p_verb"].startswith("is:") else cf["p_verb"]
            _p_match = (
                ((cf["p_subj"], "not:is" if cf["p_neg"] else "is", _pv_raw) in fact_set)
                or ((cf["p_subj"], f"not:{_pv_raw}" if cf["p_neg"] else _pv_raw, "event") in fact_set)
            )
            if _p_match:
                _qf = (cf["q_subj"], f"not:{q_stem}" if cf["q_neg"] else q_stem, "event")
                if _qf not in fact_set:
                    new_facts.add(_qf)

        # 6. Transitive dependency / causal / containment closure + possessive universal rules (`whose`)
        _TRANSITIVE_RELS = (
            "depend_on", "require", "part_of", "inside", "contain",
            "cause", "trigger", "imply", "enable", "block", "precede", "temp_before",
        )
        for tr_rel in _TRANSITIVE_RELS:
            edges = [(fs, fo) for fs, fp, fo in facts if fp == tr_rel and fo not in ("event", "_intrans")]
            if len(edges) >= 2:
                adj: Dict[str, List[str]] = {}
                for es, eo in edges:
                    adj.setdefault(es, []).append(eo)
                for es, eo in edges:
                    for e2 in adj.get(eo, ()):
                        if e2 != es and (es, tr_rel, e2) not in fact_set:
                            new_facts.add((es, tr_rel, e2))

        for wr in getattr(memory, "_whose_rules", ()):
            cls_w = wr["cls"]
            rel_w = wr["rel"]
            rel_stem = rel_w[:6] if len(rel_w) >= 6 else rel_w
            explicit_cls_members = {fs for fs, fp, fo in facts if fp == "is" and (fo == cls_w or lemmatize_noun(fo) == cls_w)}
            for fs, fp, fo in facts:
                if fp.startswith(("not:", "forall_")) or fo in ("event", "_intrans"):
                    continue
                if explicit_cls_members and fs not in explicit_cls_members:
                    continue
                if (fs, "not:is", cls_w) in fact_set:
                    continue
                rel_match = (
                    fp == rel_w
                    or fp.startswith(rel_stem)
                    or (rel_w in ("dependency", "prerequisite", "requirement") and fp in ("depend_on", "require", "need", "use"))
                    or (fp == "has" and (fo == rel_w or lemmatize_noun(fo) == rel_w))
                )
                if not rel_match:
                    continue
                # Check if related entity `fo` satisfies `cond_pred` / `cond_obj`
                cond_hit = any(
                    cs == fo and _match_pred(wr["cond_pred"], cp) and (
                        wr["cond_obj"] in ("event", "_intrans") or co == wr["cond_obj"] or co in ("event", "_intrans")
                    )
                    for cs, cp, co in facts
                )
                if cond_hit:
                    tf = (fs, wr["pred"], wr["obj"])
                    if tf not in fact_set:
                        new_facts.add(tf)

        if not new_facts:
            break
        memory.facts |= new_facts
        added += len(new_facts)
    return added


def ingest_paragraph_drs(text: str, memory: Any, ccg: Any) -> Dict[str, Any]:
    """Ingest multi-sentence English prose with DRS coreference, passive voice, subordination & Horn rules."""
    stack = _DRSEntityStack()
    raw_sents = _split_sentences_safe(text)
    clauses: List[str] = []
    for sent in raw_sents:
        if sent.strip().endswith("?"):
            continue
        clauses.extend(_expand_clauses(sent))
    events: List[Dict[str, Any]] = []
    for cl in clauses:
        cl_s = cl.strip()
        cl_low = cl_s.lower()
        is_ord_anaphor = cl_low.startswith(("the former ", "former ", "the latter ", "latter "))
        prev_pair = list(stack.pair_recent) if is_ord_anaphor else None

        # General English 3sg finite verb-phrase inflector for distributing plural subjects
        def _inflect_3sg_vp(vp_str: str) -> str:
            parts = vp_str.split(None, 1)
            if not parts:
                return vp_str
            hd, tail = parts[0], (parts[1] if len(parts) > 1 else "")
            hl = hd.lower()
            _irr_3sg = {"were": "was", "are": "is", "have": "has", "do": "does", "go": "goes"}
            if hl in _irr_3sg:
                nh = _irr_3sg[hl]
            elif (
                hl.isalpha()
                and len(hl) >= 2
                and hl not in _MODALS
                and hl not in ("was", "is", "has", "had", "did", "not", "never", "always", "also", "still")
                and hl not in _IRREGULAR_VERBS
                and not hl.endswith(("ed", "s", "ing"))
            ):
                if hl.endswith(("ch", "sh", "x", "z", "o")):
                    nh = hl + "es"
                elif hl.endswith("y") and len(hl) >= 3 and hl[-2] not in "aeiou":
                    nh = hl[:-1] + "ies"
                else:
                    nh = hl + "s"
            else:
                nh = hd
            return f"{nh} {tail}".strip()

        # Phase K3/M3: Plural pronoun distribution (`They <vp>` / `Both <vp>`) across last_plural entities
        toks_cl = cl_s.split()
        if (
            stack.last_plural
            and len(toks_cl) >= 2
            and toks_cl[0].lower() in ("they", "both")
        ):
            vp_rest = _inflect_3sg_vp(" ".join(toks_cl[1:]))
            for ent_id in list(stack.last_plural):
                sub_cl = f"{ent_id.replace('_', ' ')} {vp_rest}"
                if _try_ingest_ditransitive(sub_cl, memory, stack):
                    events.append({"clause": sub_cl, "kind": "ditransitive_plural"})
                else:
                    events.append(_ingest_single_clause(sub_cl, memory, stack, ccg))
            continue

        # Phase K3/M3: Coordinated proper-noun subjects (`Alice and Bob <vp>`) record `last_plural`
        if (
            len(toks_cl) >= 4
            and toks_cl[1].lower() == "and"
            and toks_cl[0][0].isupper()
            and toks_cl[2][0].isupper()
            and toks_cl[0].lower() not in ("every", "all", "no", "only", "if", "before", "after", "although", "while", "because")
        ):
            e1 = stack.register(toks_cl[0], is_subject=True)
            e2 = stack.register(toks_cl[2], is_subject=True)
            stack.last_plural = [e1, e2]
            vp_rest = _inflect_3sg_vp(" ".join(toks_cl[3:]))
            for raw_e in (toks_cl[0], toks_cl[2]):
                sub_cl = f"{raw_e} {vp_rest}"
                if _try_ingest_ditransitive(sub_cl, memory, stack):
                    events.append({"clause": sub_cl, "kind": "ditransitive_coord"})
                else:
                    events.append(_ingest_single_clause(sub_cl, memory, stack, ccg))
            stack.pair_recent = [e1, e2]
            continue

        # Phase K3: VerbNet/FrameNet ditransitive alternation (`A gave B X` <-> `A gave X to B`),
        # deferring state-transition updates (`moved/transferred/relocated/migrated from A to B`) to C2
        _is_c2_transfer = (
            " from " in cl_low
            and any(mv in cl_low for mv in (" moved ", " relocated ", " transferred ", " migrated "))
        )
        if not _is_c2_transfer and _try_ingest_ditransitive(cl_s, memory, stack):
            events.append({"clause": cl_s, "kind": "ditransitive"})
        else:
            events.append(_ingest_single_clause(cl_s, memory, stack, ccg))
        if prev_pair is not None:
            stack.pair_recent = prev_pair

    # Phase K3: Inverse GL-VerbNet frame closure (`precede(a,b) -> follow(b,a)`, `contain(a,b) -> inside(b,a)`, ...)
    inv_add = set()
    for s_f, p_f, o_f in list(memory.facts):
        pl = lemmatize_verb(p_f) if not p_f.startswith("not:") else ""
        inv_p = _VERBNET_INVERSE_FRAMES.get(pl)
        if inv_p and o_f and o_f not in ("_intrans", "event"):
            inv_add.add((o_f, inv_p, s_f))
    if inv_add:
        memory.facts |= inv_add

    derived = deduce_fol_extended(memory)
    # Persist aliases on memory object for query normalization
    if not hasattr(memory, "_drs_aliases"):
        memory._drs_aliases = {}
    memory._drs_aliases.update(stack.aliases)
    return {"sentences": len(clauses), "events": events, "derived_facts": derived}


def _match_entity(query_ent: str, fact_ent: str, aliases: Dict[str, str]) -> bool:
    if query_ent == fact_ent:
        return True
    q_can = aliases.get(query_ent, query_ent)
    f_can = aliases.get(fact_ent, fact_ent)
    if q_can == f_can:
        return True
    if lemmatize_noun(query_ent) == lemmatize_noun(fact_ent):
        return True
    # Sub-token match only for exact proper-noun surname/given name alias
    return False


def _match_obj(query_obj: str, fact_obj: str, aliases: Dict[str, str]) -> bool:
    if _match_entity(query_obj, fact_obj, aliases):
        return True
    q_toks = [lemmatize_noun(t) for t in query_obj.split("_") if t]
    f_toks = [lemmatize_noun(t) for t in fact_obj.split("_") if t]
    if q_toks == f_toks:
        return True
    # Allow singular/plural head match when query asks e.g. "database cluster" vs "primary database cluster"
    if q_toks and len(q_toks) <= len(f_toks) and f_toks[-len(q_toks):] == q_toks:
        return True
    return False


_USE_EQUIV_VERBS = frozenset({"use", "write", "employ", "utilize", "operate", "code", "program", "adopt", "run"})


def _match_pred(query_pred: str, fact_pred: str) -> bool:
    if query_pred == fact_pred:
        return True
    ql = _canonical_pred(lemmatize_verb(query_pred))
    fl = _canonical_pred(lemmatize_verb(fact_pred))
    if ql == fl:
        return True
    if ql == "has" and fl in _POSSESSION_VERBS:
        return True
    if ql == "use" and fl in _USE_EQUIV_VERBS:
        return True
    return False


def _split_what_of(q_txt: str) -> Optional[Tuple[str, str]]:
    """Zero-regex parser for `what/which is/was [the] <prop> of [the] <entity>`."""
    ql_o = q_txt.strip().lower()
    for pfx in ("what is ", "what was ", "which is ", "which was "):
        if ql_o.startswith(pfx):
            body = q_txt.strip()[len(pfx) :].strip()
            if body.lower().startswith("the "):
                body = body[4:].strip()
            oi = body.lower().find(" of ")
            if oi > 0:
                prop_s = body[:oi].strip()
                ent_s = body[oi + 4 :].strip()
                if ent_s.lower().startswith("the "):
                    ent_s = ent_s[4:].strip()
                if prop_s and ent_s:
                    return (prop_s, ent_s)
    return None


def _answer_world_kb_question(q_clean: str) -> Any:
    """Query the lossless structured scientific & world KB (`_zw_world_kb`)."""
    kb = get_default_world_kb()
    p_of = _split_what_of(q_clean)
    if p_of is not None:
        prop = norm_np(p_of[0])
        ent = norm_np(p_of[1])
        ans = kb.lookup(ent, prop)
        if ans is not None:
            return ans
        ans2 = kb.lookup(f"{prop}_of_{ent}", "value")
        if ans2 is not None:
            return ans2
    # "what is <entity>'s <property>"
    from canonical.runtime._zw_accel import lex_alnum_lower

    ql_w = q_clean.strip().lower()
    # "what/which is/was (the) X's Y"
    if "'s " in q_clean and ql_w.startswith(("what is ", "what was ", "which is ", "which was ")):
        rest_p = q_clean.split(None, 2)[2].strip()
        if rest_p.lower().startswith("the "):
            rest_p = rest_p[4:].strip()
        x_p, y_p = rest_p.split("'s ", 1)
        ans = kb.lookup(norm_np(x_p), norm_np(y_p))
        if ans is not None:
            return ans
    # "what element has atomic number N"
    for pfx in ("what element has atomic number ", "which element has atomic number "):
        if ql_w.startswith(pfx):
            num_s = ql_w[len(pfx) :].strip()
            if num_s.isdigit():
                hits = [h for h in kb.reverse_lookup("atomic_number", num_s) if len(h) > 2]
                if hits:
                    return hits[0]
    # "what is the value of <const>" / "what is <const>"
    if ql_w.startswith("what is "):
        body_v = q_clean[8:].strip()
        if body_v.lower().startswith("the "):
            body_v = body_v[4:].strip()
        ans = kb.lookup(norm_np(body_v), "value")
        if ans is not None:
            return ans
    # "is <entity> a <category>"
    if ql_w.startswith("is "):
        body_i = q_clean[3:].strip()
        if body_i.lower().startswith("the "):
            body_i = body_i[4:].strip()
        for sep in (" a ", " an "):
            si = body_i.lower().find(sep)
            if si > 0:
                ent = norm_np(body_i[:si])
                cat = norm_np(body_i[si + len(sep) :])
                cats = kb.triples.get((kb._norm(ent), "is"))
                if cats:
                    return kb._norm(cat) in [kb._norm(c) for c in cats]
    # "which/what <category> <verb> <description>" -> crisp WorldKB token-overlap lookup (fail closed!)
    if ql_w.startswith(("which ", "what ")):
        w_parts = q_clean.split(None, 2)
        if len(w_parts) == 3 and len(w_parts[1]) >= 3 and w_parts[1][0].isalpha():
            cat = lemmatize_noun(w_parts[1].lower())
            q_toks = {
                t for t in lex_alnum_lower(w_parts[2])
                if len(t) >= 3 and t not in ("the", "and", "for", "via", "most", "that", "with", "from", "into", "has", "does")
            }
            if q_toks:
                cat_cands: List[Tuple[int, str]] = []
                for (s, p), objs in kb.triples.items():
                    if p == "is" and any(lemmatize_noun(kb._norm(o)) == cat for o in objs):
                        bag = set(s.split("_"))
                        for (s2, p2), objs2 in kb.triples.items():
                            if s2 == s:
                                bag.update(p2.split("_"))
                                for o2 in objs2:
                                    bag.update(lex_alnum_lower(o2))
                        ov = len(q_toks & bag)
                        if ov >= 2:
                            cat_cands.append((ov, s))
                if cat_cands:
                    cat_cands.sort(reverse=True)
                    if len(cat_cands) == 1 or cat_cands[0][0] > cat_cands[1][0]:
                        return cat_cands[0][1]
    return None


def answer_question_drs(question: str, memory: Any, *, open_world: bool = False) -> Any:
    """Answer arbitrary-length polar, modal, Wh-, and world-fact questions.

    Uses 3-valued open-world Kleene semantics (`True` / `False` / `None = UNKNOWN`):
      - Returns `True` only when positively entailed.
      - Returns `False` when explicitly negated (`not:*`), contradicted by a defeasible
        `unless` rule, refuted by counterfactual modus tollens, OR (when `open_world=False`)
        both the queried subject AND object/predicate are grounded in the discourse facts
        (closed-domain discrimination over known entities/properties).
      - Returns `None` (`UNKNOWN`) instead of hallucinating `False` on unparsed/absent claims.
    """
    q = question.strip().rstrip("?!.,")
    ql = q.lower()
    aliases: Dict[str, str] = getattr(memory, "_drs_aliases", {})
    facts = [f for f in memory.facts if not f[1].startswith("forall_")]

    # 0. Temporal precedence polar questions (zero-regex): "Was/Were/Did A <v1> before/after B was <v2>?"
    _qt_parsed: Optional[Tuple[str, str, str]] = None
    for _qp in ("was ", "were ", "did "):
        if ql.startswith(_qp):
            _qb = ql[len(_qp) :].strip()
            for _tw_q in ("before", "after"):
                _ti_q = _qb.find(f" {_tw_q} ")
                if _ti_q > 0:
                    _qt_parsed = (_qb[:_ti_q].strip(), _tw_q, _qb[_ti_q + len(_tw_q) + 2 :].strip())
                    break
            break
    if _qt_parsed is not None and any(fp == "temp_before" for _, fp, _ in facts):
        _q_pro = {"it", "they", "them", "he", "she", "him", "her", "this", "that"}
        def _q_ev_key(seg: str, ref_pat: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
            st = seg.strip()
            _st_core = st.split(" by ", 1)[0].strip() if " by " in st else st
            for _axq in (" was ", " were ", " been "):
                _aiq = _st_core.find(_axq)
                if _aiq > 0:
                    raw_p = _st_core[:_aiq].strip()
                    vq = _st_core[_aiq + len(_axq) :].strip()
                    if vq.isalpha():
                        pn = ref_pat if (raw_p in _q_pro and ref_pat) else norm_np(raw_p)
                        return f"{_canonical_pred(lemmatize_verb(vq))}:{pn}", pn
            toks_c = _st_core.split()
            if len(toks_c) >= 2 and toks_c[-1].isalpha():
                if ql.startswith(("was ", "were ")):
                    raw_p = " ".join(toks_c[:-1]).strip()
                    pn = ref_pat if (raw_p in _q_pro and ref_pat) else norm_np(raw_p)
                    return f"{_canonical_pred(lemmatize_verb(toks_c[-1]))}:{pn}", pn
                raw_p_i = " ".join(toks_c[:-1]).strip()
                pn_i = ref_pat if (raw_p_i in _q_pro and ref_pat) else norm_np(raw_p_i)
                cand_i = f"{_canonical_pred(lemmatize_verb(toks_c[-1]))}:{pn_i}"
                if any(fs == cand_i or fo == cand_i for fs, fp, fo in facts if fp == "temp_before"):
                    return cand_i, pn_i
                toks_s = st.split()
                for vi in range(1, len(toks_s) - 1):
                    raw_o = " ".join(toks_s[vi + 1 :])
                    on = ref_pat if (raw_o in _q_pro and ref_pat) else norm_np(raw_o)
                    cand = f"{_canonical_pred(lemmatize_verb(toks_s[vi]))}:{on}"
                    if any(fs == cand or fo == cand for fs, fp, fo in facts if fp == "temp_before"):
                        return cand, on
            return None, ref_pat
        k1, p1 = _q_ev_key(_qt_parsed[0], None)
        k2, _ = _q_ev_key(_qt_parsed[2], p1)
        rel_q = _qt_parsed[1]
        if k1 and k2:
            want = (k1, k2) if rel_q == "before" else (k2, k1)
            opp = (k2, k1) if rel_q == "before" else (k1, k2)
            def _ev_eq(a: str, b: str) -> bool:
                if a == b:
                    return True
                av, ap = a.split(":", 1)
                bv, bp = b.split(":", 1)
                return _match_pred(av, bv) and _match_obj(ap, bp, aliases)
            if any(_ev_eq(want[0], fs) and _ev_eq(want[1], fo) for fs, fp, fo in facts if fp == "temp_before"):
                return True
            if any(_ev_eq(opp[0], fs) and _ev_eq(opp[1], fo) for fs, fp, fo in facts if fp == "temp_before"):
                return False

    # 1. Modal polar: "Can/May/Must <Subj_NP> <verb> [<Obj_NP>]?" (zero-regex)
    q_w0 = ql.split(None, 1)
    if len(q_w0) == 2 and q_w0[0] in ("can", "may", "must", "could", "should", "will") and len(q.split()) >= 3:
        modal = q_w0[0]
        words = q.split()[1:]
        grounded_domain = False
        splits: List[Tuple[str, str, str]] = [
            (norm_np(" ".join(words[:vi])), lemmatize_verb(words[vi]), norm_np(" ".join(words[vi + 1 :])))
            for vi in range(1, len(words) - 1)
        ]
        if len(words) >= 2:
            splits.append((norm_np(" ".join(words[:-1])), lemmatize_verb(words[-1]), "_intrans"))
        for sub_id, v_lem, obj_id in splits:
            target_p = f"{modal}_{v_lem}" if v_lem != "be" else "is"
            if any(
                _match_entity(sub_id, fs, aliases) and fp == f"not:{target_p}" and _match_obj(obj_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return False
            # Universal negative instantiation: (sub, is, C) ∧ (C, forall_not:P, O) ⇒ False
            sub_classes = {
                fo for fs, fp, fo in facts
                if fp == "is" and _match_entity(sub_id, fs, aliases)
            }
            if sub_classes and any(
                lemmatize_noun(fs) in {lemmatize_noun(sc) for sc in sub_classes}
                and fp == f"forall_not:{target_p}"
                and _match_obj(obj_id, fo, aliases)
                for fs, fp, fo in memory.facts
            ):
                return False
            if any(
                _match_entity(sub_id, fs, aliases) and fp == target_p and _match_obj(obj_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return True
            # If an existential quantifier negation (`Not all C can V O`) or restrictive `only` rule
            # covers this predicate, an un-witnessed member of C is strictly UNKNOWN (`None`)!
            if any(
                nf["pred"] == target_p and _match_obj(obj_id, nf["obj"], aliases)
                for nf in getattr(memory, "_not_forall", ())
            ):
                return None
            if any(
                orr["pred"] == target_p and _match_obj(obj_id, orr["obj"], aliases)
                for orr in getattr(memory, "_only_rules", ())
            ):
                return None
            if (
                any(_match_entity(sub_id, fs, aliases) for fs, _, _ in facts)
                and any(not fs.startswith("not_forall:") and fp == target_p and _match_obj(obj_id, fo, aliases) for fs, fp, fo in facts)
            ):
                grounded_domain = True
        return False if (not open_world and grounded_domain) else None

    # 2. Copular polar: "Is/Are/Was/Were <Subj_NP> [currently|still] [a/an] <Obj_NP>?" (zero-regex; defer comparatives `... than ...`)
    cop_rest = next((ql[len(p) :].strip() for p in ("is ", "are ", "was ", "were ") if ql.startswith(p)), None)
    if cop_rest and facts and " than " not in ql:
        rest_words = [w for w in cop_rest.split() if w not in ("currently", "still", "now")]
        # Try passive polar: "Was X migrated by Y?" (zero-regex)
        by_idx = cop_rest.find(" by ")
        m_pp_t: Optional[Tuple[str, str, str]] = None
        if by_idx > 0:
            left_pp = cop_rest[:by_idx].strip().split()
            right_pp = cop_rest[by_idx + 4 :].strip()
            if len(left_pp) >= 2 and right_pp:
                ptok = left_pp[-1]
                if ptok.isalpha() and (ptok.endswith(("ed", "en")) or ptok in ("led", "held", "built", "wrote", "written", "made")):
                    m_pp_t = (" ".join(left_pp[:-1]), ptok, right_pp)
        if m_pp_t:
            o_id = norm_np(m_pp_t[0])
            v_p = _canonical_pred(lemmatize_verb(m_pp_t[1]))
            s_id = norm_np(m_pp_t[2])
            if any(
                _match_entity(s_id, fs, aliases) and fp == f"not:{v_p}" and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return False
            if any(
                _match_entity(s_id, fs, aliases) and _match_pred(v_p, fp) and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return True
            if not open_world and any(_match_pred(v_p, fp) and _match_obj(o_id, fo, aliases) for _, fp, fo in facts):
                return False
            return None
        grounded_cop = False
        _spatial_preps = frozenset({"inside", "above", "below", "near", "under", "behind", "beside"})
        for split in range(1, len(rest_words)):
            if rest_words[split] in _spatial_preps and split + 1 < len(rest_words):
                s_sp = norm_np(" ".join(rest_words[:split]))
                p_sp = rest_words[split]
                o_sp = norm_np(" ".join(rest_words[split + 1 :]))
                if any(
                    _match_entity(s_sp, fs, aliases) and fp == f"not:{p_sp}" and _match_obj(o_sp, fo, aliases)
                    for fs, fp, fo in facts
                ):
                    return False
                if any(
                    _match_entity(s_sp, fs, aliases) and fp == p_sp and _match_obj(o_sp, fo, aliases)
                    for fs, fp, fo in facts
                ):
                    return True
            s_id = norm_np(" ".join(rest_words[:split]))
            _rhs_rw = rest_words[split:]
            o_id = norm_np(" ".join(_rhs_rw[1:] if (_rhs_rw[0] in ("in", "on") and len(_rhs_rw) >= 2) else _rhs_rw))
            if any(
                _match_entity(s_id, fs, aliases) and fp in ("not:is", "not:member_of", "not:on") and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return False
            if any(
                _match_entity(s_id, fs, aliases) and fp in ("is", "member_of", "on") and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return True
            if (
                any(_match_entity(s_id, fs, aliases) for fs, _, _ in facts)
                and any(fp in ("is", "member_of", "on") and _match_obj(o_id, fo, aliases) for _, fp, fo in facts)
            ):
                grounded_cop = True
        return False if (not open_world and grounded_cop) else None

    # 3. Auxiliary polar: "Does/Do/Did <Subj_NP> <verb> [<Obj_NP>|<particle>]?" (zero-regex)
    do_rest = next((ql[len(p) :].strip() for p in ("does ", "do ", "did ") if ql.startswith(p)), None)
    if do_rest:
        rest_words = do_rest.split()
        # 3-uni. Universal negated-intersection: "No C V O" + "Every <broad_agent> who V2 O2 V O" -> "Did any C V2 O2?" == False
        if rest_words and rest_words[0] == "any" and len(rest_words) >= 4:
            _broad_agents = frozenset({"person", "anyone", "individual", "member", "visitor", "user", "one", "nobody"})
            _u_cls = lemmatize_noun(rest_words[1])
            _u_v2 = _canonical_pred(lemmatize_verb(rest_words[2]))
            _u_o2 = norm_np(" ".join(rest_words[3:]))
            _all_raw_f = list(memory.facts)
            _forbid = {(fp[len("forall_not:"):], fo) for fs, fp, fo in _all_raw_f if fs == _u_cls and fp.startswith("forall_not:")}
            if _forbid:
                for fs, fp, fo in _all_raw_f:
                    if fs.startswith("is=") and "&" in fs and fp.startswith(("forall_implies:", "forall_conj:")):
                        _r_v1 = fp.split(":", 1)[1]
                        if (_r_v1, fo) in _forbid:
                            _parts_u = dict(p.split("=", 1) for p in fs.split("&") if "=" in p)
                            if _parts_u.get("is") in _broad_agents and _parts_u.get(_u_v2) == _u_o2:
                                return False
        # 3a. Phrasal/intransitive event check ("Did the backup generator kick in?" / "Did the cooling valve open?")
        if len(rest_words) >= 3 and rest_words[-1] in ("in", "out", "up", "down", "off", "on", "over", "away"):
            s_id = norm_np(" ".join(rest_words[:-2]))
            pv = f"{lemmatize_verb(rest_words[-2])}_{rest_words[-1]}"
            if any(_match_entity(s_id, fs, aliases) and fp == f"not:{pv}" for fs, fp, _ in facts):
                return False
            if any(_match_entity(s_id, fs, aliases) and fp == pv for fs, fp, _ in facts):
                return True
            return None
        if len(rest_words) >= 2:
            s_intr = norm_np(" ".join(rest_words[:-1]))
            v_intr = _canonical_pred(lemmatize_verb(rest_words[-1]))
            if any(_match_entity(s_intr, fs, aliases) and fp == f"not:{v_intr}" and fo == "event" for fs, fp, fo in facts):
                return False
            if any(_match_entity(s_intr, fs, aliases) and fp == v_intr and fo == "event" for fs, fp, fo in facts):
                return True
        grounded_do = False
        for vi in range(1, len(rest_words) - 1):
            s_id = norm_np(" ".join(rest_words[:vi]))
            v_p = _canonical_pred(lemmatize_verb(rest_words[vi]))
            o_id = norm_np(" ".join(rest_words[vi + 1 :]))
            if any(
                _match_entity(s_id, fs, aliases) and fp == f"not:{v_p}" and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in facts
            ):
                return False
            sub_grps = {
                fo for fs, fp, fo in facts
                if fp in ("is", "member_of", "lives_in", "works_in") and _match_entity(s_id, fs, aliases)
            }
            if any(
                any(_match_obj(sg, fs, aliases) for sg in sub_grps)
                and fp.startswith("forall_not:")
                and _match_pred(v_p, fp[len("forall_not:") :])
                and _match_obj(o_id, fo, aliases)
                for fs, fp, fo in memory.facts
            ):
                return False
            _prep_pairs = [(v_p, o_id)]
            if rest_words[vi + 1] in ("with", "to", "for", "from", "at", "on", "in") and vi + 2 < len(rest_words):
                _prep_pairs.append((f"{v_p}_{rest_words[vi + 1]}", norm_np(" ".join(rest_words[vi + 2 :]))))
            for _vp_cand, _o_cand in _prep_pairs:
                if any(
                    _match_entity(s_id, fs, aliases) and fp == f"not:{_vp_cand}" and _match_obj(_o_cand, fo, aliases)
                    for fs, fp, fo in facts
                ):
                    return False
                if any(
                    _match_entity(s_id, fs, aliases) and _match_pred(_vp_cand, fp) and _match_obj(_o_cand, fo, aliases)
                    for fs, fp, fo in facts
                ):
                    return True
                if (
                    any(_match_entity(s_id, fs, aliases) for fs, _, _ in facts)
                    and any(_match_pred(_vp_cand, fp) and _match_obj(_o_cand, fo, aliases) for _, fp, fo in facts)
                ):
                    grounded_do = True
        return False if (not open_world and grounded_do) else None

    # 4. Wh-property / world-KB question: "What is the <prop> of <entity>?"
    # 4a. "Where does/do/did <Subj> live/reside/stay/work?" (zero-regex)
    _qwt = ql.split()
    if len(_qwt) >= 4 and _qwt[0] == "where" and _qwt[1] in ("does", "do", "did") and _qwt[-1] in ("live", "reside", "stay", "work"):
        ent = norm_np(" ".join(_qwt[2:-1]))
        rel = "works_in" if _qwt[-1] == "work" else "lives_in"
        locs = sorted({fo for fs, fp, fo in facts if _match_entity(ent, fs, aliases) and fp == rel})
        if locs:
            return locs[0] if len(locs) == 1 else locs
        return None

    # 4b. Multi-hop chain (zero-regex): "What is the <prop> of the <kind> where <Subj> lives?"
    _p_of_q = _split_what_of(ql)
    if _p_of_q is not None:
        _prop_h, _ent_h = _p_of_q
        for _rel_h in (" in which ", " where ", " that "):
            _rhi = _ent_h.find(_rel_h)
            if _rhi > 0 and _ent_h[:_rhi].strip().isalpha():
                _sub_ht = _ent_h[_rhi + len(_rel_h) :].strip().split()
                if len(_sub_ht) >= 2 and _sub_ht[-1] in ("lives", "resides", "stays"):
                    prop = norm_np(_prop_h)
                    ent = norm_np(" ".join(_sub_ht[:-1]))
                    locs = [fo for fs, fp, fo in facts if _match_entity(ent, fs, aliases) and fp == "lives_in"]
                    kb = get_default_world_kb()
                    for loc in locs:
                        mem_h = [fo for fs, fp, fo in facts if _match_entity(loc, fs, aliases) and _match_pred(prop, fp)]
                        if mem_h:
                            return mem_h[0]
                        kb_h = kb.lookup(loc, prop)
                        if kb_h is not None:
                            return kb_h

    # 4c. Comparative polar (zero-regex): "Is A <adj>er than B?" / "Is A more/less <adj> than B?"
    if _qwt and _qwt[0] in ("is", "are", "was", "were") and " than " in ql:
        _qc_body = ql.split(None, 1)[1]
        _qthi = _qc_body.find(" than ")
        _qlhs_t = _qc_body[:_qthi].strip().split()
        _qrhs_s = _qc_body[_qthi + 6 :].strip()
        if len(_qlhs_t) >= 2 and _qrhs_s:
            a_id = b_id = adj = ""
            if len(_qlhs_t) >= 3 and _qlhs_t[-2] in ("more", "less") and _qlhs_t[-1].isalpha():
                a_id = norm_np(" ".join(_qlhs_t[:-2]))
                b_id = norm_np(_qrhs_s)
                adj = _qlhs_t[-1]
                if _qlhs_t[-2] == "less":
                    a_id, b_id = b_id, a_id
            elif _qlhs_t[-1].isalpha() and len(_qlhs_t[-1]) >= 5 and _qlhs_t[-1].endswith("er"):
                a_id = norm_np(" ".join(_qlhs_t[:-1]))
                b_id = norm_np(_qrhs_s)
                raw_er = _qlhs_t[-1]
                adj = (raw_er[:-3] + "y") if raw_er.endswith("ier") else (
                    raw_er[:-3] if raw_er in ("bigger", "hotter", "fatter", "thinner") else (
                        raw_er[:-1] if raw_er in ("larger", "wider", "closer", "nicer", "safer", "later") else raw_er[:-2]
                    )
                )
            if adj:
                return any(
                    _match_entity(a_id, fs, aliases) and fp == f"cmp_gt:{adj}" and _match_entity(b_id, fo, aliases)
                    for fs, fp, fo in facts
                )

    # 4d. Superlative / numeric extreme (zero-regex): "Who/Which is the <adj>est?"
    _SUP_NUM = {
        "cheaper": ("cost", "min"), "cheapest": ("cost", "min"),
        "expensive": ("cost", "max"), "costliest": ("cost", "max"),
        "heavier": ("weigh", "max"), "heaviest": ("weigh", "max"),
        "lighter": ("weigh", "min"), "lightest": ("weigh", "min"),
        "higher": ("score", "max"), "highest": ("score", "max"),
        "lower": ("score", "min"), "lowest": ("score", "min"),
    }
    _sup_mod = _sup_word = ""
    if len(_qwt) >= 3 and _qwt[0] in ("who", "which", "what"):
        _si_q = 2 if (_qwt[0] == "which" and _qwt[1] == "one") else 1
        if _si_q < len(_qwt) and _qwt[_si_q] in ("is", "are", "was"):
            _st_rem = _qwt[_si_q + 1 :]
            if _st_rem and _st_rem[0] == "the":
                _st_rem = _st_rem[1:]
            if len(_st_rem) == 2 and _st_rem[0] in ("most", "least", "more", "less") and _st_rem[1].isalpha():
                _sup_mod, _sup_word = _st_rem[0], _st_rem[1]
            elif len(_st_rem) == 1 and _st_rem[0].isalpha() and len(_st_rem[0]) >= 5 and _st_rem[0].endswith(("est", "er")):
                _sup_word = _st_rem[0]
    if _sup_word:
        word, mod = _sup_word.lower(), _sup_mod.lower()
        if word in _SUP_NUM:
            attr, mode = _SUP_NUM[word]
            if mod in ("least", "less"):
                mode = "min" if mode == "max" else "max"
            vals: Dict[str, float] = {}
            for fs, fp, fo in facts:
                if fp == f"num:{attr}":
                    try:
                        vals[aliases.get(fs, fs)] = float(fo)
                    except ValueError:
                        pass
            if vals:
                target_v = min(vals.values()) if mode == "min" else max(vals.values())
                return sorted(k for k, v in vals.items() if v == target_v)
        if word.endswith("iest"):
            adj = word[:-4] + "y"
        elif word.endswith("est"):
            adj = word[:-4] if word in ("biggest", "hottest", "fattest", "thinnest") else (
                word[:-2] if word in ("largest", "widest", "closest", "nicest", "safest") else word[:-3]
            )
        elif word.endswith("er"):
            adj = word[:-2]
        else:
            adj = word
        edges = [(aliases.get(fs, fs), aliases.get(fo, fo)) for fs, fp, fo in facts if fp == f"cmp_gt:{adj}"]
        if edges:
            nodes = {u for u, _ in edges} | {v for _, v in edges}
            dominated = {u for u, _ in edges} if mod in ("least", "less") else {v for _, v in edges}
            tops = sorted(nodes - dominated)
            if tops:
                return tops

    if _p_of_q is not None:
        prop = norm_np(_p_of_q[0])
        ent = norm_np(_p_of_q[1])
        mem_hits = sorted({
            fo for fs, fp, fo in facts
            if _match_entity(ent, fs, aliases) and _match_pred(prop, fp)
        })
        if mem_hits:
            return mem_hits[0] if len(mem_hits) == 1 else mem_hits
        kb_ans = _answer_world_kb_question(ql)
        if kb_ans is not None:
            return kb_ans

    # 5. Wh-subject / Wh-object questions: "Who/What [can] <verb> <Obj_NP>?" (zero-regex)
    wh_toks = ql.split()
    if len(wh_toks) >= 3 and wh_toks[0] in ("who", "what") and wh_toks[1] in ("is", "are", "was", "were"):
        rhs = " ".join(wh_toks[2:]).strip()
        target_id = norm_np(rhs)
        objs = sorted({
            fo for fs, fp, fo in facts
            if _match_entity(target_id, fs, aliases) and fp == "is"
        })
        if objs:
            return objs
        subjs = sorted({
            aliases.get(fs, fs) for fs, fp, fo in facts
            if fp == "is" and _match_obj(target_id, fo, aliases)
        })
        if subjs:
            return subjs
        kb_ans = _answer_world_kb_question(ql)
        if kb_ans is not None:
            return kb_ans
        return [] if facts else None

    if len(wh_toks) >= 4 and wh_toks[0] in ("who", "whom", "what") and wh_toks[1] in ("does", "do", "did"):
        _prep_tail = ""
        _v_tail = wh_toks[-1]
        _s_end = -1
        if len(wh_toks) >= 5 and wh_toks[-1] in ("to", "with", "for", "from", "at", "on", "in") and wh_toks[-2].isalpha():
            _prep_tail = wh_toks[-1]
            _v_tail = wh_toks[-2]
            _s_end = -2
        if _v_tail.isalpha():
            s_id = norm_np(" ".join(wh_toks[2:_s_end]))
            v_base = _canonical_pred(lemmatize_verb(_v_tail))
            v_p = f"{v_base}_{_prep_tail}" if _prep_tail else v_base
            res_do = sorted({
                fo for fs, fp, fo in facts
                if _match_entity(s_id, fs, aliases) and _match_pred(v_p, fp)
            })
            if not res_do and _prep_tail:
                res_do = sorted({
                    (fo[len(_prep_tail) + 1 :] if fo.startswith(f"{_prep_tail}_") else fo)
                    for fs, fp, fo in facts
                    if _match_entity(s_id, fs, aliases) and _match_pred(v_base, fp)
                })
            if res_do:
                return res_do[0] if (wh_toks[0] == "whom" and len(res_do) == 1) else res_do
            return [] if facts else None

    if len(wh_toks) >= 3 and wh_toks[0] == "which" and wh_toks[1].isalpha():
        cls_w = lemmatize_noun(norm_np(wh_toks[1]))
        vp_w = wh_toks[2:]
        if len(vp_w) == 1 and vp_w[0].isalpha():
            vp_pred = _canonical_pred(lemmatize_verb(vp_w[0]))
            w_hits = sorted({
                aliases.get(fs, fs) for fs, fp, fo in facts
                if _match_pred(vp_pred, fp) and any(
                    f2s == fs and f2p == "is" and _match_obj(cls_w, f2o, aliases)
                    for f2s, f2p, f2o in facts
                )
            })
            if w_hits:
                return w_hits
        elif len(vp_w) >= 2 and vp_w[0].isalpha():
            vp_pred = _canonical_pred(lemmatize_verb(vp_w[0]))
            vp_obj = norm_np(" ".join(vp_w[1:]))
            w_hits = sorted({
                aliases.get(fs, fs) for fs, fp, fo in facts
                if _match_pred(vp_pred, fp) and _match_obj(vp_obj, fo, aliases) and any(
                    f2s == fs and f2p == "is" and _match_obj(cls_w, f2o, aliases)
                    for f2s, f2p, f2o in facts
                )
            })
            if w_hits:
                return w_hits

    if len(wh_toks) >= 3 and wh_toks[0] in ("who", "what"):
        modal: Optional[str] = None
        if len(wh_toks) >= 4 and wh_toks[1] in ("can", "may", "must") and wh_toks[2].isalpha():
            modal = wh_toks[1]
            v_lem = lemmatize_verb(wh_toks[2])
            obj_id = norm_np(" ".join(wh_toks[3:]))
        elif wh_toks[1].isalpha():
            v_lem = lemmatize_verb(wh_toks[1])
            obj_id = norm_np(" ".join(wh_toks[2:]))
        else:
            v_lem = ""
            obj_id = ""
        if v_lem and obj_id and modal:
            tp = f"{modal}_{v_lem}"
            hits = sorted({
                aliases.get(fs, fs) for fs, fp, fo in facts
                if fp == tp and _match_obj(obj_id, fo, aliases)
            })
        elif v_lem and obj_id:
            tp = _canonical_pred(v_lem)
            # Filter out short aliases when canonical entity is present to keep results clean
            canon_hits = {
                aliases.get(fs, fs) for fs, fp, fo in facts
                if _match_pred(tp, fp) and _match_obj(obj_id, fo, aliases)
            }
            hits = sorted(canon_hits)
        else:
            hits = []
        if hits:
            return hits
        kb_ans = _answer_world_kb_question(ql)
        if kb_ans is not None:
            return kb_ans
        return [] if facts else None

    # 6. Direct World KB fallback when memory has no facts or question is factual
    return _answer_world_kb_question(ql)
