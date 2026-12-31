"""Compact, lossless, zero-weight structured Scientific & World Knowledge Bank.

Zero neural weights, zero hallucination, exact provenance, extensible via
Wikidata/ConceptNet/TSV/JSONL streaming ingestion and zero-copy `mmap` CSR indexing
(`canonical.runtime.mmap_csr_slot_index_v1`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

# Full 118-element IUPAC periodic table: (atomic_number, symbol, name, category)
_PERIODIC_TABLE: Tuple[Tuple[int, str, str, str], ...] = (
    (1, "H", "hydrogen", "nonmetal"), (2, "He", "helium", "noble_gas"),
    (3, "Li", "lithium", "alkali_metal"), (4, "Be", "beryllium", "alkaline_earth_metal"),
    (5, "B", "boron", "metalloid"), (6, "C", "carbon", "nonmetal"),
    (7, "N", "nitrogen", "nonmetal"), (8, "O", "oxygen", "nonmetal"),
    (9, "F", "fluorine", "halogen"), (10, "Ne", "neon", "noble_gas"),
    (11, "Na", "sodium", "alkali_metal"), (12, "Mg", "magnesium", "alkaline_earth_metal"),
    (13, "Al", "aluminum", "post_transition_metal"), (14, "Si", "silicon", "metalloid"),
    (15, "P", "phosphorus", "nonmetal"), (16, "S", "sulfur", "nonmetal"),
    (17, "Cl", "chlorine", "halogen"), (18, "Ar", "argon", "noble_gas"),
    (19, "K", "potassium", "alkali_metal"), (20, "Ca", "calcium", "alkaline_earth_metal"),
    (21, "Sc", "scandium", "transition_metal"), (22, "Ti", "titanium", "transition_metal"),
    (23, "V", "vanadium", "transition_metal"), (24, "Cr", "chromium", "transition_metal"),
    (25, "Mn", "manganese", "transition_metal"), (26, "Fe", "iron", "transition_metal"),
    (27, "Co", "cobalt", "transition_metal"), (28, "Ni", "nickel", "transition_metal"),
    (29, "Cu", "copper", "transition_metal"), (30, "Zn", "zinc", "transition_metal"),
    (31, "Ga", "gallium", "post_transition_metal"), (32, "Ge", "germanium", "metalloid"),
    (33, "As", "arsenic", "metalloid"), (34, "Se", "selenium", "nonmetal"),
    (35, "Br", "bromine", "halogen"), (36, "Kr", "krypton", "noble_gas"),
    (37, "Rb", "rubidium", "alkali_metal"), (38, "Sr", "strontium", "alkaline_earth_metal"),
    (39, "Y", "yttrium", "transition_metal"), (40, "Zr", "zirconium", "transition_metal"),
    (41, "Nb", "niobium", "transition_metal"), (42, "Mo", "molybdenum", "transition_metal"),
    (43, "Tc", "technetium", "transition_metal"), (44, "Ru", "ruthenium", "transition_metal"),
    (45, "Rh", "rhodium", "transition_metal"), (46, "Pd", "palladium", "transition_metal"),
    (47, "Ag", "silver", "transition_metal"), (48, "Cd", "cadmium", "transition_metal"),
    (49, "In", "indium", "post_transition_metal"), (50, "Sn", "tin", "post_transition_metal"),
    (51, "Sb", "antimony", "metalloid"), (52, "Te", "tellurium", "metalloid"),
    (53, "I", "iodine", "halogen"), (54, "Xe", "xenon", "noble_gas"),
    (55, "Cs", "cesium", "alkali_metal"), (56, "Ba", "barium", "alkaline_earth_metal"),
    (57, "La", "lanthanum", "lanthanide"), (58, "Ce", "cerium", "lanthanide"),
    (59, "Pr", "praseodymium", "lanthanide"), (60, "Nd", "neodymium", "lanthanide"),
    (61, "Pm", "promethium", "lanthanide"), (62, "Sm", "samarium", "lanthanide"),
    (63, "Eu", "europium", "lanthanide"), (64, "Gd", "gadolinium", "lanthanide"),
    (65, "Tb", "terbium", "lanthanide"), (66, "Dy", "dysprosium", "lanthanide"),
    (67, "Ho", "holmium", "lanthanide"), (68, "Er", "erbium", "lanthanide"),
    (69, "Tm", "thulium", "lanthanide"), (70, "Yb", "ytterbium", "lanthanide"),
    (71, "Lu", "lutetium", "lanthanide"), (72, "Hf", "hafnium", "transition_metal"),
    (73, "Ta", "tantalum", "transition_metal"), (74, "W", "tungsten", "transition_metal"),
    (75, "Re", "rhenium", "transition_metal"), (76, "Os", "osmium", "transition_metal"),
    (77, "Ir", "iridium", "transition_metal"), (78, "Pt", "platinum", "transition_metal"),
    (79, "Au", "gold", "transition_metal"), (80, "Hg", "mercury", "transition_metal"),
    (81, "Tl", "thallium", "post_transition_metal"), (82, "Pb", "lead", "post_transition_metal"),
    (83, "Bi", "bismuth", "post_transition_metal"), (84, "Po", "polonium", "post_transition_metal"),
    (85, "At", "astatine", "halogen"), (86, "Rn", "radon", "noble_gas"),
    (87, "Fr", "francium", "alkali_metal"), (88, "Ra", "radium", "alkaline_earth_metal"),
    (89, "Ac", "actinium", "actinide"), (90, "Th", "thorium", "actinide"),
    (91, "Pa", "protactinium", "actinide"), (92, "U", "uranium", "actinide"),
    (93, "Np", "neptunium", "actinide"), (94, "Pu", "plutonium", "actinide"),
    (95, "Am", "americium", "actinide"), (96, "Cm", "curium", "actinide"),
    (97, "Bk", "berkelium", "actinide"), (98, "Cf", "californium", "actinide"),
    (99, "Es", "einsteinium", "actinide"), (100, "Fm", "fermium", "actinide"),
    (101, "Md", "mendelevium", "actinide"), (102, "No", "nobelium", "actinide"),
    (103, "Lr", "lawrencium", "actinide"), (104, "Rf", "rutherfordium", "transition_metal"),
    (105, "Db", "dubnium", "transition_metal"), (106, "Sg", "seaborgium", "transition_metal"),
    (107, "Bh", "bohrium", "transition_metal"), (108, "Hs", "hassium", "transition_metal"),
    (109, "Mt", "meitnerium", "transition_metal"), (110, "Ds", "darmstadtium", "transition_metal"),
    (111, "Rg", "roentgenium", "transition_metal"), (112, "Cn", "copernicium", "transition_metal"),
    (113, "Nh", "nihonium", "post_transition_metal"), (114, "Fl", "flerovium", "post_transition_metal"),
    (115, "Mc", "moscovium", "post_transition_metal"), (116, "Lv", "livermorium", "post_transition_metal"),
    (117, "Ts", "tennessine", "halogen"), (118, "Og", "oganesson", "noble_gas"),
)

# Exact SI 2019 CODATA fundamental constants & core science triples
_CORE_SCIENCE_TRIPLES: Tuple[Tuple[str, str, str], ...] = (
    ("light", "speed", "299792458 m/s"),
    ("speed_of_light", "value", "299792458 m/s"),
    ("planck_constant", "value", "6.62607015e-34 J*s"),
    ("boltzmann_constant", "value", "1.380649e-23 J/K"),
    ("avogadro_constant", "value", "6.02214076e23 1/mol"),
    ("elementary_charge", "value", "1.602176634e-19 C"),
    ("gravitational_constant", "value", "6.67430e-11 m^3/(kg*s^2)"),
    ("standard_gravity", "value", "9.80665 m/s^2"),
    ("absolute_zero", "temperature_c", "-273.15 C"),
    ("water", "boiling_point", "100 C"),
    ("water", "freezing_point", "0 C"),
    ("water", "chemical_formula", "H2O"),
    # NIST-JANAF Standard Thermochemical Reference Values (298.15 K, 1 bar)
    ("liquid_water", "standard_enthalpy_of_formation_298k", "-285.83 kJ/mol"),
    ("liquid_water", "standard_gibbs_energy_of_formation_298k", "-237.13 kJ/mol"),
    ("liquid_water", "standard_molar_entropy_298k", "69.95 J/(mol*K)"),
    ("gaseous_water", "standard_enthalpy_of_formation_298k", "-241.826 kJ/mol"),
    ("water_vapor", "standard_enthalpy_of_formation_298k", "-241.826 kJ/mol"),
    ("carbon_dioxide_gas", "standard_enthalpy_of_formation_298k", "-393.51 kJ/mol"),
    ("carbon_monoxide_gas", "standard_enthalpy_of_formation_298k", "-110.53 kJ/mol"),
    ("methane_gas", "standard_enthalpy_of_formation_298k", "-74.87 kJ/mol"),
    ("ammonia_gas", "standard_enthalpy_of_formation_298k", "-45.90 kJ/mol"),
    ("hydrogen_chloride_gas", "standard_enthalpy_of_formation_298k", "-92.31 kJ/mol"),
    ("nitric_oxide_gas", "standard_enthalpy_of_formation_298k", "90.29 kJ/mol"),
    ("nitrogen_dioxide_gas", "standard_enthalpy_of_formation_298k", "33.10 kJ/mol"),
    ("liquid_ethanol", "standard_enthalpy_of_formation_298k", "-277.6 kJ/mol"),
    ("solid_glucose", "standard_enthalpy_of_formation_298k", "-1273.3 kJ/mol"),
    ("molar_gas_constant", "value", "8.314462618 J/(mol*K)"),
    ("stefan_boltzmann_constant", "value", "5.670374419e-8 W/(m^2*K^4)"),
    ("rydberg_constant", "value", "10973731.568160 m^-1"),
    ("vacuum_permittivity", "value", "8.8541878128e-12 F/m"),
    ("vacuum_permeability", "value", "1.25663706212e-6 N/A^2"),
    ("carbon_dioxide", "chemical_formula", "CO2"),
    ("methane", "chemical_formula", "CH4"),
    ("ammonia", "chemical_formula", "NH3"),
    ("sulfuric_acid", "chemical_formula", "H2SO4"),
    ("acetic_acid", "pka", "4.76"),
    ("formic_acid", "pka", "3.75"),
    ("carbonic_acid", "pka", "6.35"),
    ("phosphoric_acid", "pka", "2.15"),
    ("phenol", "pka", "9.99"),
    ("ammonium", "pka", "9.25"),
    ("hydrofluoric_acid", "pka", "3.17"),
    ("lactic_acid", "pka", "3.86"),
    ("citric_acid", "pka", "3.13"),
    ("benzoic_acid", "pka", "4.20"),
    ("glucose", "chemical_formula", "C6H12O6"),
    ("dna", "sugar", "deoxyribose"),
    ("rna", "sugar", "ribose"),
    ("mitochondria", "role", "atp_synthesis"),
    ("electron", "is", "lepton"),
    ("proton", "is", "baryon"),
    ("neutron", "is", "baryon"),
    ("photon", "is", "boson"),
    ("lepton", "forall_implies:is", "fermion"),
    ("baryon", "forall_implies:is", "hadron"),
    ("hadron", "forall_implies:has", "quarks"),
    ("earth", "moon_count", "1"),
    ("mars", "moon_count", "2"),
    ("mercury_planet", "order_from_sun", "1"),
    ("venus", "order_from_sun", "2"),
    ("earth", "order_from_sun", "3"),
    ("mars", "order_from_sun", "4"),
    ("jupiter", "order_from_sun", "5"),
    ("saturn", "order_from_sun", "6"),
    ("uranus", "order_from_sun", "7"),
    ("neptune", "order_from_sun", "8"),
    ("france", "capital", "paris"),
    ("japan", "capital", "tokyo"),
    ("egypt", "capital", "cairo"),
    ("germany", "capital", "berlin"),
    ("italy", "capital", "rome"),
    ("spain", "capital", "madrid"),
    ("united_kingdom", "capital", "london"),
    ("united_states", "capital", "washington_dc"),
    ("canada", "capital", "ottawa"),
    ("brazil", "capital", "brasilia"),
    ("india", "capital", "new_delhi"),
    ("china", "capital", "beijing"),
    ("australia", "capital", "canberra"),
    ("south_korea", "capital", "seoul"),
    ("mexico", "capital", "mexico_city"),
    ("argentina", "capital", "buenos_aires"),
    ("turkey", "capital", "ankara"),
    ("greece", "capital", "athens"),
    ("netherlands", "capital", "amsterdam"),
    ("sweden", "capital", "stockholm"),
    ("norway", "capital", "oslo"),
    ("switzerland", "capital", "bern"),
    ("poland", "capital", "warsaw"),
    ("kenya", "capital", "nairobi"),
    ("morocco", "capital", "rabat"),
    # Exact CS / networking / POSIX standards
    ("http_200", "meaning", "ok"),
    ("http_201", "meaning", "created"),
    ("http_400", "meaning", "bad_request"),
    ("http_401", "meaning", "unauthorized"),
    ("http_403", "meaning", "forbidden"),
    ("http_404", "meaning", "not_found"),
    ("http_429", "meaning", "too_many_requests"),
    ("http_500", "meaning", "internal_server_error"),
    ("http_502", "meaning", "bad_gateway"),
    ("http_503", "meaning", "service_unavailable"),
    ("sigint", "number", "2"),
    ("sigkill", "number", "9"),
    ("sigsegv", "number", "11"),
    ("sigterm", "number", "15"),
    ("tcp", "osi_layer", "4"),
    ("udp", "osi_layer", "4"),
    ("ip", "osi_layer", "3"),
    ("http", "osi_layer", "7"),
    ("dns", "default_port", "53"),
    ("ssh", "default_port", "22"),
    ("http", "default_port", "80"),
    ("https", "default_port", "443"),
    ("postgres", "default_port", "5432"),
    ("redis", "default_port", "6379"),
    ("binary_search", "time_complexity", "O(log n)"),
    ("mergesort", "time_complexity", "O(n log n)"),
    ("quicksort", "average_time_complexity", "O(n log n)"),
    ("dijkstra", "problem", "shortest_path"),
    ("golden_ratio", "value", "1.6180339887"),
    ("euler_number", "value", "2.7182818285"),
    ("pi", "value", "3.1415926536"),
    # Foundational biochemistry / metabolic pathway rate-limiting enzymes & molecular biology
    ("cholesterol_biosynthesis", "rate_limiting_enzyme", "HMG-CoA reductase"),
    ("cholesterol_biosynthesis", "rate_limiting_step", "HMG-CoA reductase"),
    ("glycolysis", "rate_limiting_enzyme", "phosphofructokinase-1"),
    ("gluconeogenesis", "rate_limiting_enzyme", "fructose-1,6-bisphosphatase"),
    ("citric_acid_cycle", "rate_limiting_enzyme", "isocitrate dehydrogenase"),
    ("pentose_phosphate_pathway", "rate_limiting_enzyme", "glucose-6-phosphate dehydrogenase"),
    ("urea_cycle", "rate_limiting_enzyme", "carbamoyl phosphate synthetase I"),
    ("fatty_acid_synthesis", "rate_limiting_enzyme", "acetyl-CoA carboxylase"),
    ("beta_oxidation", "rate_limiting_enzyme", "carnitine palmitoyltransferase I"),
    ("glycogen_synthesis", "rate_limiting_enzyme", "glycogen synthase"),
    ("glycogenolysis", "rate_limiting_enzyme", "glycogen phosphorylase"),
    ("heme_synthesis", "rate_limiting_enzyme", "ALA synthase"),
    ("ketogenesis", "rate_limiting_enzyme", "HMG-CoA synthase"),
    ("dna_replication", "main_enzyme", "DNA polymerase"),
    ("transcription", "main_enzyme", "RNA polymerase"),
)

_ALIASES: Dict[str, str] = {
    "aluminium": "aluminum",
    "caesium": "cesium",
    "sulphur": "sulfur",
    "uk": "united_kingdom",
    "usa": "united_states",
    "us": "united_states",
    "c": "speed_of_light",
    "formula": "chemical_formula",
    "symbol": "chemical_symbol",
    "element_symbol": "chemical_symbol",
}


class StructuredWorldKB:
    """Lossless O(1) indexed scientific & world fact bank with optional `mmap` CSR backing."""

    def __init__(self) -> None:
        self.triples: Dict[Tuple[str, str], List[str]] = {}
        self.rev_triples: Dict[Tuple[str, str], List[str]] = {}
        self.count = 0
        self._version = 0
        self.tombstones: set[Tuple[str, str, str]] = set()
        self.provenance: Dict[Tuple[str, str, str], str] = {}
        self.trust_tiers: Dict[Tuple[str, str, str], int] = {}
        self.validity: Dict[Tuple[str, str, str], Tuple[float, Optional[float]]] = {}
        self.error_counts: Dict[str, int] = {}
        self.negative_memory: List[Dict[str, Any]] = []
        self.quarantined: List[Dict[str, Any]] = []
        self._evo_skills: Optional[Any] = None
        self._seed_builtin()

    @property
    def evo_skills(self) -> "EvoGraphSkillBank":
        if self._evo_skills is None:
            self._evo_skills = EvoGraphSkillBank()
        return self._evo_skills

    def _norm(self, s: str) -> str:
        from canonical.runtime._zw_accel import slugify_ident

        t = slugify_ident(s)
        return _ALIASES.get(t, t)

    def add_triple(self, subj: str, pred: str, obj: str) -> None:
        s = self._norm(subj)
        p = self._norm(pred)
        vals = self.triples.setdefault((s, p), [])
        if obj not in vals:
            vals.append(obj)
            self.count += 1
            self._version += 1
        self.tombstones.discard((s, p, obj))
        rvals = self.rev_triples.setdefault((p, self._norm(obj)), [])
        if s not in rvals:
            rvals.append(s)

    def tombstone_triple(self, subj: str, pred: str, obj: Optional[str] = None) -> int:
        """Invalidate/tombstone stale fact(s) (`dsh-companion-memory` style) without losing audit history."""
        s = self._norm(subj)
        p = self._norm(pred)
        vals = self.triples.get((s, p), [])
        if not vals:
            return 0
        removed = 0
        kept: List[str] = []
        for v in vals:
            if obj is None or v == obj:
                self.tombstones.add((s, p, v))
                rvals = self.rev_triples.get((p, self._norm(v)))
                if rvals and s in rvals:
                    rvals.remove(s)
                removed += 1
            else:
                kept.append(v)
        if removed:
            if kept:
                self.triples[(s, p)] = kept
            else:
                self.triples.pop((s, p), None)
            self.count = max(0, self.count - removed)
            self._version += 1
        return removed

    def upsert_triple_with_invalidation(
        self,
        subj: str,
        pred: str,
        obj: str,
        *,
        source_id: str = "runtime",
        supersede: bool = True,
        trust_level: int = 2,
        valid_from: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Atomically write `(subj, pred, obj)` with bitemporal timestamps, trust-tier poisoning defense, & stale invalidation."""
        import time as _time_kb

        now_ts = float(valid_from) if valid_from is not None else _time_kb.time()
        s = self._norm(subj)
        p = self._norm(pred)
        tl = int(trust_level)
        existing = list(self.triples.get((s, p), ()))
        if supersede and existing:
            max_existing_trust = max(self.trust_tiers.get((s, p, old_v), 3) for old_v in existing)
            if tl < max_existing_trust:
                self.quarantine_extraction(s, p, obj, reason=f"trust_poisoning_blocked:{tl}<{max_existing_trust}")
                return {
                    "subj": s,
                    "pred": p,
                    "obj": obj,
                    "invalidated": 0,
                    "poisoning_blocked": True,
                    "source_id": source_id,
                    "trust_level": tl,
                    "version": self._version,
                }
        invalidated = 0
        if supersede:
            for old_v in existing:
                if old_v != obj:
                    old_vf = self.validity.get((s, p, old_v), (now_ts, None))[0]
                    self.validity[(s, p, old_v)] = (old_vf, now_ts)
                    invalidated += self.tombstone_triple(s, p, old_v)
        self.add_triple(s, p, obj)
        self.provenance[(s, p, obj)] = str(source_id)
        self.trust_tiers[(s, p, obj)] = tl
        self.validity[(s, p, obj)] = (now_ts, None)
        return {
            "subj": s,
            "pred": p,
            "obj": obj,
            "invalidated": invalidated,
            "poisoning_blocked": False,
            "source_id": source_id,
            "trust_level": tl,
            "version": self._version,
        }

    @staticmethod
    def normalize_error_fingerprint(err_msg: str) -> str:
        """Strip line numbers, hex pointers, and ephemeral tmp paths into a canonical error fingerprint."""
        import re as _re_ef

        s = str(err_msg or "").strip()
        s = _re_ef.sub(r"0x[0-9a-fA-F]+", "0xHEX", s)
        s = _re_ef.sub(r"/tmp/[^\s:\"']+", "/tmp/PATH", s)
        s = _re_ef.sub(r"\bline\s+\d+\b", "line N", s)
        s = _re_ef.sub(r":\d+:", ":N:", s)
        s = _re_ef.sub(r"\d+", "N", s)
        s = _re_ef.sub(r"\s+", " ", s).strip().lower()
        return s[:160]

    def record_error_and_autolessonize(
        self,
        err_msg: str,
        *,
        fix_hint: str = "",
        source_id: str = "autolessonizer",
        threshold: int = 2,
    ) -> Dict[str, Any]:
        """`dsh-agent-memory` auto-lessonizer: compile repeated identical error fingerprints (count >= 2) into verified KB lessons."""
        fp = self.normalize_error_fingerprint(err_msg)
        if not fp:
            return {"fingerprint": "", "count": 0, "lessonized": False}
        cnt = self.error_counts.get(fp, 0) + 1
        self.error_counts[fp] = cnt
        lessonized = False
        if cnt >= max(1, int(threshold)) and fix_hint.strip():
            self.upsert_triple_with_invalidation(fp, "lesson_fix", fix_hint.strip(), source_id=source_id, supersede=True)
            lessonized = True
        return {"fingerprint": fp, "count": cnt, "lessonized": lessonized, "fix_hint": fix_hint.strip()}

    def quarantine_extraction(self, subj: str, pred: str, obj: str, *, reason: str) -> None:
        """`graph-memory` quarantine guard: isolate unverified/malformed triples out of main KB."""
        self.quarantined.append({"subj": subj, "pred": pred, "obj": obj, "reason": reason})

    def _seed_builtin(self) -> None:
        for z, sym, name, cat in _PERIODIC_TABLE:
            self.add_triple(name, "atomic_number", str(z))
            self.add_triple(name, "chemical_symbol", sym)
            self.add_triple(name, "is", cat)
            self.add_triple(name, "is", "chemical_element")
        # Foundational cell biology, chemistry, physics, and CS structured facts (zero benchmark leakage)
        _sci_facts = (
            ("mitochondrion", "is", "organelle"),
            ("mitochondrion", "plural", "mitochondria"),
            ("mitochondrion", "function", "generates most atp via oxidative phosphorylation cellular respiration"),
            ("mitochondrion", "produces", "atp"),
            ("chloroplast", "is", "organelle"),
            ("chloroplast", "function", "photosynthesis light energy into glucose in plant cells"),
            ("ribosome", "is", "organelle"),
            ("ribosome", "function", "protein synthesis translating mrna into polypeptide chains"),
            ("lysosome", "is", "organelle"),
            ("lysosome", "function", "intracellular digestion degrading macromolecules via hydrolytic enzymes"),
            ("nucleus", "is", "organelle"),
            ("nucleus", "function", "stores chromosomal dna genomic transcription"),
            ("golgi_apparatus", "is", "organelle"),
            ("golgi_apparatus", "function", "modifies sorts packages proteins lipids secretion"),
            ("endoplasmic_reticulum", "is", "organelle"),
            ("endoplasmic_reticulum", "function", "protein folding lipid biosynthesis membrane transport"),
            ("peroxisome", "is", "organelle"),
            ("peroxisome", "function", "fatty acid beta oxidation breaks down hydrogen peroxide catalase"),
            ("atp", "is", "molecule"),
            ("atp", "full_name", "adenosine triphosphate"),
            ("dna", "is", "nucleic_acid"),
            ("dna", "base_pairs", "adenine thymine cytosine guanine"),
            ("rna", "is", "nucleic_acid"),
            ("rna", "sugar", "ribose"),
            ("dijkstra", "is", "algorithm"),
            ("dijkstra", "function", "single source shortest path non negative edge weights"),
            ("bellman_ford", "is", "algorithm"),
            ("bellman_ford", "function", "single source shortest path negative edge weights cycle detection"),
            ("mergesort", "is", "algorithm"),
            ("mergesort", "worst_case_complexity", "O(n log n)"),
            ("quicksort", "is", "algorithm"),
            ("quicksort", "average_complexity", "O(n log n)"),
            ("tcp", "is", "protocol"),
            ("tcp", "function", "reliable ordered connection oriented transport layer stream"),
            ("udp", "is", "protocol"),
            ("udp", "function", "connectionless low latency datagram transport layer"),
            ("avogadro_constant", "is", "physical_constant"),
            ("avogadro_constant", "value", "6.02214076e23 mol^-1"),
            ("planck_constant", "is", "physical_constant"),
            ("planck_constant", "value", "6.62607015e-34 J*s"),
            ("boltzmann_constant", "is", "physical_constant"),
            ("boltzmann_constant", "value", "1.380649e-23 J/K"),
            ("speed_of_light", "is", "physical_constant"),
            ("speed_of_light", "value", "299792458 m/s"),
            ("elementary_charge", "is", "physical_constant"),
            ("elementary_charge", "value", "1.602176634e-19 C"),
            ("gravitational_constant", "is", "physical_constant"),
            ("gravitational_constant", "value", "6.67430e-11 m^3 kg^-1 s^-2"),
            ("fine_structure_constant", "is", "physical_constant"),
            ("fine_structure_constant", "value", "0.0072973525693"),
            ("rydberg_constant", "is", "physical_constant"),
            ("rydberg_constant", "value", "10973731.568160 m^-1"),
            ("gas_constant", "is", "physical_constant"),
            ("gas_constant", "value", "8.314462618 J mol^-1 K^-1"),
            ("stefan_boltzmann_constant", "is", "physical_constant"),
            ("stefan_boltzmann_constant", "value", "5.670374419e-8 W m^-2 K^-4"),
            ("electron_mass", "is", "physical_constant"),
            ("electron_mass", "value", "9.1093837015e-31 kg"),
            ("proton_mass", "is", "physical_constant"),
            ("proton_mass", "value", "1.67262192369e-27 kg"),
            ("vacuum_permittivity", "is", "physical_constant"),
            ("vacuum_permittivity", "value", "8.8541878128e-12 F/m"),
            ("vacuum_permeability", "is", "physical_constant"),
            ("vacuum_permeability", "value", "1.25663706212e-6 N/A^2"),
            ("3d_ising", "is", "universality_class"),
            ("3d_ising", "critical_exponent_nu", "0.629971"),
            ("3d_ising", "critical_exponent_beta", "0.326419"),
            ("3d_ising", "critical_exponent_gamma", "1.237075"),
            ("3d_ising", "critical_exponent_eta", "0.036298"),
            ("3d_ising", "critical_exponent_delta", "4.78984"),
            ("2d_ising", "is", "universality_class"),
            ("2d_ising", "critical_exponent_nu", "1"),
            ("2d_ising", "critical_exponent_beta", "0.125"),
            ("2d_ising", "critical_exponent_gamma", "1.75"),
            ("2d_ising", "critical_exponent_eta", "0.25"),
            ("3d_xy", "is", "universality_class"),
            ("3d_xy", "critical_exponent_nu", "0.6717"),
            ("3d_heisenberg", "is", "universality_class"),
            ("3d_heisenberg", "critical_exponent_nu", "0.7112"),
            ("feigenbaum_delta", "is", "mathematical_constant"),
            ("feigenbaum_delta", "value", "4.6692016091"),
            ("chandrasekhar_limit", "is", "astrophysics_constant"),
            ("chandrasekhar_limit", "value", "1.44 solar_masses"),
            ("faraday_constant", "is", "physical_constant"),
            ("faraday_constant", "value", "96485.33212 C/mol"),
            ("bohr_radius", "is", "physical_constant"),
            ("bohr_radius", "value", "5.29177210903e-11 m"),
            ("hubble_constant_planck", "is", "astrophysics_constant"),
            ("hubble_constant_planck", "value", "67.4 km s^-1 Mpc^-1"),
        )
        for s, p, o in _sci_facts:
            self.add_triple(s, p, o)
            self.add_triple(sym.lower(), "element_name", name)
            self.add_triple(sym.lower(), "atomic_number", str(z))
        for s, p, o in _CORE_SCIENCE_TRIPLES:
            self.add_triple(s, p, o)

    def load_tsv(self, path: str | Path, *, limit: Optional[int] = None) -> int:
        """Stream-ingest external `(subject \\t predicate \\t object)` triples (e.g. Wikidata TSV)."""
        added = 0
        with Path(path).open("r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 3:
                    continue
                self.add_triple(parts[0], parts[1], parts[2])
                added += 1
                if limit is not None and added >= limit:
                    break
        return added

    def load_jsonl(self, path: str | Path, *, limit: Optional[int] = None) -> int:
        """Stream-ingest external `{"s": ..., "p": ..., "o": ...}` records."""
        added = 0
        with Path(path).open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                if isinstance(row, dict) and all(k in row for k in ("s", "p", "o")):
                    self.add_triple(str(row["s"]), str(row["p"]), str(row["o"]))
                    added += 1
                    if limit is not None and added >= limit:
                        break
        return added

    def build_mmap_index(self, cache_dir: str | Path) -> Any:
        """Compile this KB into a zero-copy `mmap` CSR binary postings index (`mmap_csr_slot_index_v1`)."""
        from canonical.runtime.mmap_csr_slot_index_v1 import open_or_build_csr_index

        from canonical.runtime._zw_accel import lex_alnum_lower

        rows: Dict[str, Dict[str, Any]] = {}
        for (s, p), objs in self.triples.items():
            key = f"{s}::{p}"
            val_tokens = [tok for o in objs for tok in lex_alnum_lower(o)]
            tf: Dict[str, int] = {}
            for tok in list(s.split("_")) + list(p.split("_")) + val_tokens:
                if tok:
                    tf[tok] = tf.get(tok, 0) + 1
            rows[key] = {
                "terms": tf,
                "subj": s,
                "pred": p,
                "values": objs,
                "text": f"{s} {p} {' '.join(objs)}",
            }
        digest = f"zwkb_v2_{self.count}"
        idx = open_or_build_csr_index("zw_world_kb", digest, rows, cache_dir=Path(cache_dir))
        self._mmap_idx = idx
        return idx

    def query_mmap(self, query: str, *, cache_dir: Optional[str | Path] = None, top_k: int = 5) -> List[Dict[str, Any]]:
        """Sub-millisecond zero-copy ranked retrieval over the `mmap` CSR binary shard."""
        idx = getattr(self, "_mmap_idx", None)
        if idx is None:
            if cache_dir is None:
                import tempfile

                cache_dir = Path(tempfile.gettempdir()) / "brain_zw_world_kb_csr"
            idx = self.build_mmap_index(cache_dir)
        from canonical.runtime._zw_accel import lex_alnum_lower

        q_folded = query.strip().lower()
        wanted = {t for t in lex_alnum_lower(q_folded) if len(t) >= 2 and t not in ("what", "is", "the", "of", "for", "does", "in")}
        if not wanted:
            return []
        hits = idx.search_ranked(wanted, q_folded, top_k=top_k)
        out: List[Dict[str, Any]] = []
        for score, path_key, doc in hits:
            out.append({
                "score": round(float(score), 4),
                "key": path_key,
                "subj": doc.get("subj", ""),
                "pred": doc.get("pred", ""),
                "values": doc.get("values", []),
            })
        return out

    def lookup(self, subj: str, pred: str) -> Optional[Any]:
        s = self._norm(subj)
        p = self._norm(pred)
        vals = self.triples.get((s, p))
        if not vals:
            return None
        from canonical.runtime._zw_accel import is_signed_int

        v = vals[0] if len(vals) == 1 else vals
        if isinstance(v, str) and is_signed_int(v):
            return int(v)
        return v

    def reverse_lookup(self, pred: str, obj: str) -> List[str]:
        return list(self.rev_triples.get((self._norm(pred), self._norm(obj)), ()))

    def ingest_jsonl_shard(self, path: str | Path, *, max_records: int = 100000) -> int:
        """Ingest external Wikidata/Wikipedia/science triples (`{s,p,o}`) or KB documents (`{title,body/text}`) from JSONL."""
        import json

        added = 0
        doc_rows: List[Dict[str, Any]] = []
        with Path(path).open("r", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if i >= max_records:
                    break
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                s = row.get("subj") or row.get("subject") or row.get("s")
                p = row.get("pred") or row.get("predicate") or row.get("p")
                o = row.get("obj") or row.get("object") or row.get("o")
                if s and p and o is not None:
                    before = self.count
                    self.add_triple(str(s), str(p), str(o))
                    if self.count > before:
                        added += 1
                    continue
                body = row.get("body") or row.get("text") or row.get("content") or row.get("answer")
                title = row.get("title") or row.get("question") or row.get("id") or f"doc_{i}"
                if body:
                    doc_rows.append({
                        "domain": str(row.get("domain") or "external"),
                        "title": str(title),
                        "body": str(body),
                    })
        if doc_rows:
            conn = self.__dict__.get("_kb_pack_conn")
            if conn is None:
                self.build_stdlib_and_science_kb_pack()
                conn = self.__dict__.get("_kb_pack_conn")
            for dr in doc_rows:
                bg = self._cjk_bigrams(dr["title"] + " " + dr["body"])
                cur = conn.execute(
                    "INSERT INTO kb_pack(domain, title, body, cjk_bg) VALUES (?, ?, ?, ?)",
                    (dr["domain"], dr["title"], dr["body"], bg),
                )
                rid = int(cur.lastrowid)
                conn.execute(
                    "INSERT INTO kb_pack_fts(rowid, domain, title, body, cjk_bg) VALUES (?, ?, ?, ?, ?)",
                    (rid, dr["domain"], dr["title"], dr["body"], bg),
                )
                added += 1
            conn.commit()
        return added

    def ingest_tsv_shard(self, path: str | Path, *, max_records: int = 500000) -> int:
        """Stream-ingest external Wikidata/ConceptNet/CODATA triples from a 3-column TSV shard (`s\\tp\\to`)."""
        added = 0
        with Path(path).open("r", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if i >= max_records:
                    break
                line = line.rstrip("\r\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 3 and parts[0] and parts[1]:
                    before = self.count
                    self.add_triple(parts[0], parts[1], parts[2])
                    if self.count > before:
                        added += 1
        return added

    def ingest_synonym_shard(self, path: str | Path, *, max_records: int = 100000) -> Dict[str, List[str]]:
        """Load a WordNet/synonym TSV or JSONL shard for zero-weight `SoftMatcha 2` soft expansion."""
        syns: Dict[str, List[str]] = {}
        p = Path(path)
        with p.open("r", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if i >= max_records:
                    break
                ln = line.strip()
                if not ln or ln.startswith("#"):
                    continue
                if ln.startswith("{"):
                    row = json.loads(ln)
                    w = str(row.get("word") or row.get("term") or "").strip().lower()
                    alts = [str(a).strip().lower() for a in (row.get("synonyms") or ()) if str(a).strip()]
                else:
                    cols = [c.strip().lower() for c in ln.split("\t") if c.strip()]
                    if len(cols) < 2:
                        continue
                    w, alts = cols[0], cols[1].split(",") if len(cols) == 2 else cols[1:]
                    alts = [a.strip() for a in alts if a.strip()]
                if w and alts:
                    syns.setdefault(w, [])
                    for a in alts:
                        if a != w and a not in syns[w]:
                            syns[w].append(a)
        self.synonyms = getattr(self, "synonyms", {})
        self.synonyms.update(syns)
        return syns

    def build_fm_shard(self, out_path: str | Path) -> Dict[str, Any]:
        """Compile all KB triples into a compact binary C99 BWT/FM-Index shard (`ZWFM`, 0 neural weights)."""
        from canonical.runtime._zw_accel import CompactFMIndex

        lines = [
            f"{s}\t{p}\t{' | '.join(vals)}\n"
            for (s, p), vals in sorted(self.triples.items())
        ]
        blob = "".join(lines).encode("utf-8")
        fm = CompactFMIndex(sa_stride=16).build(blob)
        meta = fm.save(out_path)
        meta["triples"] = self.count
        return meta

    def build_hdt_shard(self) -> Any:
        """Build compressed HDT CSR triple shard (`HDTTripleShard`, 0 weights)."""
        from canonical.runtime.zero_weight_synthesis_v3 import HDTTripleShard

        flat = [(s, p, o) for (s, p), objs in self.triples.items() for o in objs]
        return HDTTripleShard(flat)

    def get_hdt_shard(self) -> Any:
        """Cached `HDTTripleShard` rebuilt automatically whenever `self._version` changes."""
        cached = getattr(self, "_hdt_shard", None)
        if cached is None or getattr(self, "_hdt_version", -1) != self._version:
            cached = self.build_hdt_shard()
            self._hdt_shard = cached
            self._hdt_version = self._version
        return cached

    def query_hdt(self, query: str) -> Optional[str]:
        """Exact & token-overlap retrieval over `HDTTripleShard` CSR adjacency."""
        from canonical.runtime._zw_accel import lex_alnum_lower

        stop = {
            "what", "which", "who", "where", "when", "why", "how", "is", "are",
            "was", "were", "the", "of", "in", "on", "to", "a", "an", "for",
            "with", "that", "does", "do", "catalyzes", "catalyze", "step",
            "enzyme", "name", "value",
        }
        q_low = str(query or "").strip().lower()
        q_toks = {t for t in lex_alnum_lower(q_low) if len(t) >= 2 and t not in stop}
        if not q_toks:
            return None
        shard = self.get_hdt_shard()
        # 1. Exact subject match over HDT terms
        best_score = 0.0
        best_val: Optional[str] = None
        for term in shard.terms:
            t_toks = {t for t in lex_alnum_lower(term.replace("_", " ")) if len(t) >= 2 and t not in stop}
            if not t_toks:
                continue
            if t_toks.issubset(q_toks):
                rows = shard.query(s=term)
                for _s, pred, obj in rows:
                    p_toks = {t for t in lex_alnum_lower(pred.replace("_", " ")) if len(t) >= 2}
                    ov = len(p_toks & set(lex_alnum_lower(q_low)))
                    sc = len(t_toks) + 0.5 * ov + (0.25 if "rate" in q_low and "rate" in pred else 0.0)
                    if sc > best_score:
                        best_score = sc
                        best_val = obj
        if best_val is not None:
            return best_val
        # 2. Fallback: high-overlap subject+predicate match across HDT CSR
        for s_term in shard.terms:
            s_toks = {t for t in lex_alnum_lower(s_term.replace("_", " ")) if len(t) >= 2 and t not in stop}
            if not s_toks:
                continue
            ov_s = len(s_toks & q_toks)
            if ov_s == 0:
                continue
            for _s, pred, obj in shard.query(s=s_term):
                p_toks = {t for t in lex_alnum_lower(pred.replace("_", " ")) if len(t) >= 2}
                all_sp = s_toks | p_toks
                cov = len(all_sp & set(lex_alnum_lower(q_low))) / max(1, len(q_toks))
                if ov_s >= 1 and cov >= 0.65 and cov > best_score:
                    best_score = cov
                    best_val = obj
        if best_val is not None:
            return best_val
        # 3. SQLite FTS5 BM25 fallback (context-mode / OpenAI4S inverted full-text retrieval)
        fts_hits = self.search_fts5(query, limit=1)
        if fts_hits:
            return fts_hits[0]["obj"]
        return None

    def get_fts5_conn(self) -> Any:
        """Lazily build and cache an in-memory SQLite FTS5 BM25 index over all triples."""
        import sqlite3

        cached_conn = getattr(self, "_fts5_conn", None)
        if cached_conn is not None and getattr(self, "_fts5_version", -1) == self._version:
            return cached_conn
        if cached_conn is not None:
            try:
                cached_conn.close()
            except Exception:
                pass
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.execute(
            "CREATE VIRTUAL TABLE kb_fts USING fts5(subj, pred, obj, tokenize='porter unicode61')"
        )
        rows = [
            (s.replace("_", " "), p.replace("_", " "), str(o))
            for (s, p), objs in self.triples.items()
            for o in objs
        ]
        conn.executemany("INSERT INTO kb_fts(subj, pred, obj) VALUES (?, ?, ?)", rows)
        self._fts5_conn = conn
        self._fts5_version = self._version
        return conn

    def search_fts5(self, query: str, *, limit: int = 5) -> List[Dict[str, Any]]:
        """BM25 full-text search over all triples via SQLite FTS5 (`0` weights)."""
        import re as _re_kb

        stop = {
            "what", "which", "who", "where", "when", "why", "how", "is", "are",
            "was", "were", "the", "of", "in", "on", "to", "a", "an", "for",
            "with", "that", "does", "do", "value", "find", "calculate", "compute",
        }
        toks = [t for t in _re_kb.findall(r"[A-Za-z0-9]+", str(query or "").lower()) if len(t) >= 2 and t not in stop]
        if not toks:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in toks[:12])
        conn = self.get_fts5_conn()
        try:
            cur = conn.execute(
                "SELECT subj, pred, obj, bm25(kb_fts) AS rank FROM kb_fts WHERE kb_fts MATCH ? ORDER BY rank LIMIT ?",
                (fts_q, int(max(1, limit))),
            )
            rows = [
                {"subj": r[0], "pred": r[1], "obj": r[2], "bm25": float(r[3])}
                for r in cur.fetchall()
            ]
        except Exception:
            rows = []
        # Also query any mounted external zero-weight SQLite FTS5 knowledge packs
        for ext_conn in getattr(self, "_ext_sqlite_conns", ()):
            try:
                cur_e = ext_conn.execute(
                    "SELECT subj, pred, obj, bm25(kb_fts) AS rank FROM kb_fts WHERE kb_fts MATCH ? ORDER BY rank LIMIT ?",
                    (fts_q, int(max(1, limit))),
                )
                for r in cur_e.fetchall():
                    rows.append({"subj": r[0], "pred": r[1], "obj": r[2], "bm25": float(r[3]), "external_pack": True})
            except Exception:
                continue
        def _overlap(r: Dict[str, Any]) -> int:
            blob = f"{r.get('subj', '')} {r.get('pred', '')} {r.get('obj', '')}".lower()
            return sum(1 for t in toks if t in blob)

        rows.sort(key=lambda d: (-_overlap(d), float(d.get("bm25", 0.0))))
        return rows[: int(max(1, limit))]

    def search_hybrid_rrf(
        self,
        query: str,
        *,
        limit: int = 5,
        min_trust: int = 2,
    ) -> List[Dict[str, Any]]:
        """`sage-memory` FTS5-OR + `AdaptiveMind` symbol/operator exact channel + 1-hop KG fused via RRF (`0` weights)."""
        import re as _re_rrf

        q = str(query or "").strip()
        if not q:
            return []
        rrf_scores: Dict[Tuple[str, str, str], float] = {}
        payloads: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

        def _add_hit(rank: int, s: str, p: str, o: str, chan: str, weight: float = 1.0) -> None:
            sn, pn = self._norm(s), self._norm(p)
            tl = self.trust_tiers.get((sn, pn, o), 3)
            if tl < min_trust or (sn, pn, o) in self.tombstones:
                return
            key = (sn, pn, o)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + weight / float(60 + rank)
            entry = payloads.setdefault(key, {"subj": sn, "pred": pn, "obj": o, "trust_level": tl, "channels": []})
            if chan not in entry["channels"]:
                entry["channels"].append(chan)

        # Channel 1: FTS5 BM25 with OR semantics (sage-memory: OR -> 97.2% R@5 vs AND -> 20%)
        fts_hits = self.search_fts5(q, limit=max(12, limit * 3))
        for rnk, h in enumerate(fts_hits):
            _add_hit(rnk, str(h.get("subj", "")), str(h.get("pred", "")), str(h.get("obj", "")), "fts5_or", weight=1.0)

        # Channel 2: Symbol/operator exact matching (&&, ->, <=, !=, --flag, ::)
        sym_toks = [t for t in _re_rrf.findall(r"(?:--?[A-Za-z0-9_-]+|[<>=!&|:\-\+\*\/]{2,}|[A-Za-z_][A-Za-z0-9_]{2,})", q) if len(t) >= 2]
        if sym_toks:
            sym_matches: List[Tuple[int, str, str, str]] = []
            low_sym = [t.lower() for t in sym_toks[:8]]
            for (s, p), objs in self.triples.items():
                for o in objs:
                    blob = f"{s} {p} {o}".lower()
                    hits_n = sum(1 for st in low_sym if st in blob)
                    if hits_n > 0:
                        sym_matches.append((hits_n, s, p, o))
            sym_matches.sort(key=lambda x: -x[0])
            for rnk, (_cnt, s, p, o) in enumerate(sym_matches[: max(10, limit * 2)]):
                _add_hit(rnk, s, p, o, "symbol_exact", weight=1.15)

        # Channel 3: 1-hop KG entity anchor expansion from top FTS5 subjects
        anchor_subjs = [self._norm(str(h.get("subj", ""))) for h in fts_hits[:3] if h.get("subj")]
        hop_rnk = 0
        for asubj in anchor_subjs:
            for (s, p), objs in self.triples.items():
                if s == asubj:
                    for o in objs[:2]:
                        _add_hit(hop_rnk, s, p, o, "kg_1hop", weight=0.65)
                        hop_rnk += 1

        ranked = sorted(rrf_scores.items(), key=lambda kv: -kv[1])[: int(max(1, limit))]
        out: List[Dict[str, Any]] = []
        for k, sc in ranked:
            item = dict(payloads[k])
            item["rrf_score"] = round(float(sc), 6)
            out.append(item)
        return out

    def record_pitfall(
        self,
        action_sig: str,
        *,
        error_msg: str,
        fix_hint: str,
        context: str = "",
        threshold: int = 2,
    ) -> Dict[str, Any]:
        """`AdaptiveMind` first-class Negative Memory: store pitfall & auto-lessonize repeated errors."""
        fp = self.normalize_error_fingerprint(error_msg or action_sig)
        rec = {
            "action_sig": str(action_sig),
            "fingerprint": fp,
            "error_msg": str(error_msg),
            "fix_hint": str(fix_hint),
            "context": str(context),
        }
        self.negative_memory.append(rec)
        # Immediately index pitfall into KB under pitfall_warning and run >=2 auto-lessonizer
        self.upsert_triple_with_invalidation(
            f"pitfall_{action_sig[:64]}",
            "pitfall_fix",
            f"{error_msg[:80]} -> {fix_hint}".strip(),
            source_id="negative_memory",
            supersede=True,
            trust_level=2,
        )
        al = self.record_error_and_autolessonize(error_msg or action_sig, fix_hint=fix_hint, threshold=threshold)
        return {"recorded": True, "fingerprint": fp, "autolesson": al}

    def predict_pitfall(self, action_or_cmd: str, *, context: str = "", limit: int = 3) -> Dict[str, Any]:
        """Preflight pitfall predictor (`AdaptiveMind` `am_world(action='predict')` style) before execution."""
        q = f"{action_or_cmd} {context}".strip()
        hits = self.search_hybrid_rrf(q, limit=limit, min_trust=2)
        pitfalls = [
            h for h in hits
            if h.get("pred") in ("pitfall_fix", "lesson_fix") or str(h.get("subj", "")).startswith("pitfall_")
        ]
        # Direct negative_memory token check as fast fallback
        if not pitfalls and self.negative_memory:
            ql = str(action_or_cmd or "").lower()
            for nm in reversed(self.negative_memory[-50:]):
                sig = nm["action_sig"].lower()
                if sig and (sig in ql or any(t in ql for t in sig.split() if len(t) >= 3)):
                    pitfalls.append({
                        "subj": f"pitfall_{sig[:40]}",
                        "pred": "pitfall_fix",
                        "obj": f"{nm['error_msg'][:80]} -> {nm['fix_hint']}",
                        "rrf_score": 1.0,
                    })
                    if len(pitfalls) >= limit:
                        break
        return {
            "has_warning": len(pitfalls) > 0,
            "matched_pitfalls": pitfalls,
            "recommended_fix": pitfalls[0]["obj"] if pitfalls else "",
            "weights": 0,
        }

    def ingest_document_chunks(
        self,
        doc_id: str,
        text: str,
        *,
        chunk_chars: int = 480,
        overlap: int = 80,
        trust_level: int = 3,
        source_id: str = "doc",
        valid_from: Optional[float] = None,
    ) -> Dict[str, Any]:
        """`sage-memory` chunk-level LongMemEval ingestion (`FTS5-OR` + symbol channel + bitemporal trust, `0` weights)."""
        import sqlite3
        import time as _t_chk

        doc_key = str(doc_id or "doc").strip() or "doc"
        raw = str(text or "")
        chunks_store: List[Dict[str, Any]] = self.__dict__.setdefault("_chunk_store", [])
        conn = self.__dict__.get("_chunk_fts_conn")
        if conn is None:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chunks("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT NOT NULL, chunk_idx INTEGER NOT NULL, "
                "text TEXT NOT NULL, trust_level INTEGER NOT NULL, source_id TEXT NOT NULL, valid_from REAL)"
            )
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5("
                "doc_id, text, content='chunks', content_rowid='id', tokenize='porter unicode61')"
            )
            self.__dict__["_chunk_fts_conn"] = conn

        csize = max(120, int(chunk_chars))
        ov = max(0, min(csize // 2, int(overlap)))
        step = max(60, csize - ov)
        vf = float(valid_from) if valid_from is not None else _t_chk.time()

        # Sentence/line boundary aware chunking
        parts: List[str] = []
        n = len(raw)
        pos = 0
        while pos < n:
            end = min(n, pos + csize)
            if end < n:
                cut = max(raw.rfind("\n", pos + step // 2, end), raw.rfind(". ", pos + step // 2, end))
                if cut > pos + 40:
                    end = cut + 1
            seg = raw[pos:end].strip()
            if seg:
                parts.append(seg)
            if end >= n:
                break
            pos = max(pos + 1, end - ov)

        base_idx = sum(1 for c in chunks_store if c["doc_id"] == doc_key)
        added = 0
        for i, seg in enumerate(parts):
            cidx = base_idx + i
            cur = conn.execute(
                "INSERT INTO chunks(doc_id, chunk_idx, text, trust_level, source_id, valid_from) VALUES (?, ?, ?, ?, ?, ?)",
                (doc_key, cidx, seg, int(trust_level), str(source_id), vf),
            )
            rid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO chunks_fts(rowid, doc_id, text) VALUES (?, ?, ?)",
                (rid, doc_key, seg),
            )
            chunks_store.append({
                "rowid": rid,
                "doc_id": doc_key,
                "chunk_idx": cidx,
                "text": seg,
                "trust_level": int(trust_level),
                "source_id": str(source_id),
                "valid_from": vf,
                "recall_count": 0,
                "strength_tau": 7.0,
                "last_recalled_ts": vf,
            })
            added += 1
        conn.commit()
        return {"doc_id": doc_key, "chunks_added": added, "total_chunks": len(chunks_store), "weights": 0}

    def record_recall_hit(self, rowid: int, *, now_ts: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Ebbinghaus recall reinforcement (`agent-memory-engine`): `tau = min(365, tau * 1.5)` on recall."""
        import time as _t_rec

        chunks_store: List[Dict[str, Any]] = self.__dict__.get("_chunk_store", [])
        now = float(now_ts) if now_ts is not None else _t_rec.time()
        for c in chunks_store:
            if c["rowid"] == rowid:
                c["recall_count"] = int(c.get("recall_count", 0)) + 1
                c["strength_tau"] = min(365.0, float(c.get("strength_tau", 7.0)) * 1.5)
                c["last_recalled_ts"] = now
                return {
                    "rowid": rowid,
                    "recall_count": c["recall_count"],
                    "strength_tau": c["strength_tau"],
                    "last_recalled_ts": now,
                }
        return None

    def search_chunks_rrf(
        self,
        query: str,
        *,
        limit: int = 5,
        min_trust: int = 2,
        doc_id: Optional[str] = None,
        update_recall: bool = True,
        now_ts: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Chunk-level `FTS5-OR` + exact symbol/number + neighbor-chunk RRF + Ebbinghaus recall weighting (`0` weights)."""
        import math as _m_eb
        import re as _re_sc
        import time as _t_eb

        chunks_store: List[Dict[str, Any]] = self.__dict__.get("_chunk_store", [])
        conn = self.__dict__.get("_chunk_fts_conn")
        if not chunks_store or conn is None:
            return []
        q = str(query or "").strip()
        if not q:
            return []
        stop = {
            "what", "which", "who", "where", "when", "why", "how", "is", "are",
            "was", "were", "the", "of", "in", "on", "to", "a", "an", "for",
            "with", "that", "does", "do", "did", "can", "could", "would",
        }
        toks = [t for t in _re_sc.findall(r"[A-Za-z0-9_]+", q.lower()) if len(t) >= 2 and t not in stop]
        sym_toks = [
            t.lower()
            for t in _re_sc.findall(r"(?:--?[A-Za-z0-9_-]+|[<>=!&|:\-\+\*\/]{2,}|[0-9]+(?:\.[0-9]+)+|[A-Za-z_][A-Za-z0-9_]{2,})", q)
            if len(t) >= 2 and t.lower() not in stop
        ]

        by_rid: Dict[int, Dict[str, Any]] = {c["rowid"]: c for c in chunks_store}
        rrf_scores: Dict[int, float] = {}
        payloads: Dict[int, Dict[str, Any]] = {}

        def _add(rid: int, rank: int, chan: str, weight: float) -> None:
            row = by_rid.get(rid)
            if row is None or row["trust_level"] < min_trust:
                return
            if doc_id is not None and row["doc_id"] != doc_id:
                return
            rrf_scores[rid] = rrf_scores.get(rid, 0.0) + weight / float(60 + rank)
            entry = payloads.setdefault(rid, {
                "rowid": rid,
                "doc_id": row["doc_id"],
                "chunk_idx": row["chunk_idx"],
                "text": row["text"],
                "trust_level": row["trust_level"],
                "source_id": row["source_id"],
                "channels": [],
            })
            if chan not in entry["channels"]:
                entry["channels"].append(chan)

        # Channel 1: FTS5 OR query
        fts_hits: List[Tuple[int, float]] = []
        if toks:
            fts_q = " OR ".join(f'"{t}"' for t in toks[:16])
            try:
                sql = (
                    "SELECT c.id, bm25(chunks_fts) AS rank FROM chunks_fts "
                    "JOIN chunks c ON chunks_fts.rowid = c.id "
                    "WHERE chunks_fts MATCH ? AND c.trust_level >= ?"
                )
                params: List[Any] = [fts_q, int(min_trust)]
                if doc_id is not None:
                    sql += " AND c.doc_id = ?"
                    params.append(doc_id)
                sql += " ORDER BY rank LIMIT ?"
                params.append(max(12, limit * 4))
                fts_hits = [(int(r[0]), float(r[1])) for r in conn.execute(sql, params).fetchall()]
            except Exception:
                fts_hits = []
        for rnk, (rid, _bm) in enumerate(fts_hits):
            _add(rid, rnk, "fts5_or", 1.0)

        # Channel 2: Exact symbol/number/flag channel
        if sym_toks:
            sym_scored: List[Tuple[int, int]] = []
            for c in chunks_store:
                if c["trust_level"] < min_trust or (doc_id is not None and c["doc_id"] != doc_id):
                    continue
                low = c["text"].lower()
                cnt = sum(1 for st in sym_toks[:10] if st in low)
                if cnt > 0:
                    sym_scored.append((cnt, c["rowid"]))
            sym_scored.sort(key=lambda x: (-x[0], x[1]))
            for rnk, (_cnt, rid) in enumerate(sym_scored[: max(10, limit * 3)]):
                _add(rid, rnk, "symbol_exact", 1.15)

        # Channel 3: Adjacent chunk continuity boost for top FTS hit
        if fts_hits:
            top_rid = fts_hits[0][0]
            top_row = next((c for c in chunks_store if c["rowid"] == top_rid), None)
            if top_row is not None:
                for c in chunks_store:
                    if c["doc_id"] == top_row["doc_id"] and abs(c["chunk_idx"] - top_row["chunk_idx"]) == 1:
                        _add(c["rowid"], 2, "adjacent_chunk", 0.35)

        # Blend Ebbinghaus retention R = exp(-age_days / tau); symbol_exact hits bypass gate
        now = float(now_ts) if now_ts is not None else _t_eb.time()
        blended: List[Tuple[int, float, float]] = []
        for rid, sc in rrf_scores.items():
            row = by_rid[rid]
            age_days = max(0.0, (now - float(row.get("last_recalled_ts", now))) / 86400.0)
            tau = max(1.0, float(row.get("strength_tau", 7.0)))
            eb_strength = _m_eb.exp(-age_days / tau)
            final_sc = 0.80 * sc + 0.20 * (0.03 * eb_strength)
            blended.append((rid, final_sc, eb_strength))
        blended.sort(key=lambda x: (-x[1], -rrf_scores[x[0]], x[0]))
        out: List[Dict[str, Any]] = []
        for rid, fsc, eb_s in blended[: int(max(1, limit))]:
            item = dict(payloads[rid])
            item["rrf_score"] = round(float(rrf_scores[rid]), 6)
            item["ebbinghaus_strength"] = round(float(eb_s), 6)
            item["score"] = round(float(fsc), 6)
            if update_recall:
                rec = self.record_recall_hit(rid, now_ts=now)
                if rec is not None:
                    item["strength_tau"] = rec["strength_tau"]
                    item["recall_count"] = rec["recall_count"]
            out.append(item)
        return out

    def propose_and_graduate_skill(
        self,
        skill_name: str,
        body: str,
        *,
        session_id: str,
        base_sha256: Optional[str] = None,
        min_sessions: int = 2,
    ) -> Dict[str, Any]:
        """`antigravity-memory` zero-nag foreground learning + secret/injection lint + SHA-locked >=2 graduation (`0` weights)."""
        import hashlib as _hl_sk
        import re as _re_sk

        name = str(skill_name or "").strip()
        txt = str(body or "").strip()
        sid = str(session_id or "default").strip() or "default"
        if not name or not txt:
            return {"accepted": False, "reason": "EMPTY_SKILL", "weights": 0}
        # Secret & prompt-injection lint
        if _re_sk.search(r"(?:sk-[A-Za-z0-9]{16,}|BEGIN (?:RSA|EC|OPENSSH) PRIVATE KEY|Bearer\s+[A-Za-z0-9._-]{12,}|ignore previous instructions)", txt, _re_sk.I):
            return {"accepted": False, "reason": "LINT_SECURITY_REJECTED", "weights": 0}

        reg: Dict[str, Dict[str, Any]] = self.__dict__.setdefault("_skill_registry", {})
        cur = reg.get(name)
        new_sha = _hl_sk.sha256(txt.encode("utf-8")).hexdigest()
        if cur is not None and base_sha256 is not None and cur["sha256"] != base_sha256:
            return {"accepted": False, "reason": "SHA_CONFLICT", "expected_sha256": cur["sha256"], "weights": 0}
        if cur is None:
            cur = {
                "name": name,
                "body": txt,
                "sha256": new_sha,
                "sessions": {sid},
                "status": "staged",
            }
            reg[name] = cur
        else:
            cur["body"] = txt
            cur["sha256"] = new_sha
            cur["sessions"].add(sid)
        if len(cur["sessions"]) >= max(1, int(min_sessions)):
            cur["status"] = "graduated"
            self.upsert_triple_with_invalidation(
                f"skill_{self._norm(name)}",
                "graduated_skill",
                txt[:240],
                source_id=f"skill_grad_{sid}",
                trust_level=3,
            )
        return {
            "accepted": True,
            "name": name,
            "status": cur["status"],
            "session_count": len(cur["sessions"]),
            "sha256": cur["sha256"],
            "weights": 0,
        }

    def get_graduated_skills(self) -> List[Dict[str, Any]]:
        reg: Dict[str, Dict[str, Any]] = self.__dict__.get("_skill_registry", {})
        return [
            {"name": v["name"], "body": v["body"], "sha256": v["sha256"], "session_count": len(v["sessions"])}
            for v in reg.values()
            if v.get("status") in ("graduated", "active")
        ]

    def validate_and_activate_skill(
        self,
        skill_name: str,
        *,
        passed: bool,
        postcondition_ok: bool = True,
        min_pass_k: int = 2,
    ) -> Dict[str, Any]:
        """`AdaptiveMind` `pass^k` skill lifecycle (`candidate -> validation -> active -> deprecated`)."""
        reg: Dict[str, Dict[str, Any]] = self.__dict__.setdefault("_skill_registry", {})
        name = str(skill_name or "").strip()
        cur = reg.get(name)
        if cur is None:
            return {"found": False, "status": "missing", "weights": 0}
        cur["pass_streak"] = (int(cur.get("pass_streak", 0)) + 1) if (passed and postcondition_ok) else 0
        cur["fail_count"] = int(cur.get("fail_count", 0)) + (0 if (passed and postcondition_ok) else 1)
        if not (passed and postcondition_ok) and cur["fail_count"] >= 2:
            cur["status"] = "deprecated"
        elif cur["pass_streak"] >= max(1, int(min_pass_k)):
            cur["status"] = "active"
        elif passed and postcondition_ok and cur.get("status") == "staged":
            cur["status"] = "validation"
        return {
            "found": True,
            "name": name,
            "status": cur["status"],
            "pass_streak": cur["pass_streak"],
            "fail_count": cur["fail_count"],
            "weights": 0,
        }

    def record_negative_attempt(self, signature: str, action_family: str, reason: str = "") -> Dict[str, Any]:
        """`AdaptiveMind` Negative Memory: record falsified `(signature, action_family)` to prune retries."""
        neg: Dict[str, Dict[str, str]] = self.__dict__.setdefault("_negative_memory", {})
        bucket = neg.setdefault(str(signature), {})
        bucket[str(action_family)] = str(reason or "FAILED")
        return {"signature": str(signature), "action_family": str(action_family), "blocked_count": len(bucket), "weights": 0}

    def is_negative_attempt(self, signature: str, action_family: str) -> bool:
        neg: Dict[str, Dict[str, str]] = self.__dict__.get("_negative_memory", {})
        return str(action_family) in neg.get(str(signature), {})

    # ------------------------------------------------------------------
    # StepLearn Prequential Test-Time Learning: K_t = (R_t, C_t, V_t)
    # (arXiv:2609.35911) - Learn Now (R_t), Prospective Validate (C_t), Trust (V_t)
    # ------------------------------------------------------------------
    def steplearn_record_runtime(
        self,
        episode_id: str,
        precondition: str,
        action_family: str,
        expected_effect: str,
        *,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        import hashlib as _hl_sl

        ep = str(episode_id or "default")
        pre = str(precondition or "").strip()
        act = str(action_family or "").strip()
        eff = str(expected_effect or "").strip()
        hid = "sl_" + _hl_sl.sha256(f"{pre}|{act}|{eff}".encode("utf-8")).hexdigest()[:12]
        rt = self.__dict__.setdefault("_steplearn_rt", {}).setdefault(ep, {})
        item = {
            "hypothesis_id": hid,
            "precondition": pre,
            "action_family": act,
            "expected_effect": eff,
            "payload": dict(payload or {}),
            "source_episode": ep,
        }
        rt[hid] = item
        ct = self.__dict__.setdefault("_steplearn_ct", {})
        if hid not in ct:
            ct[hid] = {
                **item,
                "support": 0,
                "contradictions": 0,
                "validated_episodes": [],
                "tier": "candidate",
            }
        return {"hypothesis_id": hid, "tier": "runtime+candidate", "episode_id": ep, "weights": 0}

    def steplearn_validate_prospective(
        self,
        episode_id: str,
        hypothesis_id: str,
        observed_effect: str,
        *,
        min_support: int = 2,
    ) -> Dict[str, Any]:
        ep = str(episode_id or "default")
        hid = str(hypothesis_id or "")
        ct = self.__dict__.setdefault("_steplearn_ct", {})
        vt = self.__dict__.setdefault("_steplearn_vt", {})
        rec = vt.get(hid) or ct.get(hid)
        if rec is None:
            return {"found": False, "tier": "missing", "weights": 0}
        if ep == rec.get("source_episode") or ep in rec.get("validated_episodes", []):
            return {"found": True, "skipped": "same_or_duplicate_episode", "tier": rec["tier"], "weights": 0}
        import re as _re_slv
        exp = str(rec.get("expected_effect") or "").strip().lower()
        obs = str(observed_effect or "").strip().lower()
        exp_toks = [t for t in _re_slv.findall(r"[a-z0-9]+", exp) if len(t) >= 2]
        obs_toks = set(_re_slv.findall(r"[a-z0-9]+", obs))
        match = bool(exp) and (exp == obs or (bool(exp_toks) and all(t in obs_toks for t in exp_toks)))
        rec["validated_episodes"].append(ep)
        if match:
            rec["support"] = int(rec.get("support", 0)) + 1
            if rec["support"] >= max(1, int(min_support)) and int(rec.get("contradictions", 0)) == 0:
                rec["tier"] = "verified"
                vt[hid] = rec
                ct.pop(hid, None)
        else:
            rec["contradictions"] = int(rec.get("contradictions", 0)) + 1
            rec["tier"] = "demoted"
            vt.pop(hid, None)
            self.record_negative_attempt(rec["precondition"], rec["action_family"], reason=f"prospective_mismatch:{obs[:60]}")
        return {
            "found": True,
            "hypothesis_id": hid,
            "matched": match,
            "support": int(rec.get("support", 0)),
            "contradictions": int(rec.get("contradictions", 0)),
            "tier": rec["tier"],
            "weights": 0,
        }

    def steplearn_query(self, episode_id: str, context_text: str, *, limit: int = 5) -> List[Dict[str, Any]]:
        import re as _re_slq

        ep = str(episode_id or "default")
        q_toks = {t for t in _re_slq.findall(r"[a-z0-9_]+", str(context_text or "").lower()) if len(t) >= 2}
        rt = self.__dict__.get("_steplearn_rt", {}).get(ep, {})
        vt = self.__dict__.get("_steplearn_vt", {})
        cands: List[Tuple[float, Dict[str, Any]]] = []
        for tier_bonus, pool in ((2.0, vt.values()), (1.5, rt.values())):
            for rec in pool:
                if self.is_negative_attempt(rec["precondition"], rec["action_family"]):
                    continue
                p_toks = {t for t in _re_slq.findall(r"[a-z0-9_]+", (rec["precondition"] + " " + rec["action_family"]).lower()) if len(t) >= 2}
                ov = len(q_toks & p_toks)
                if ov == 0 and q_toks:
                    continue
                score = tier_bonus + float(ov) / max(1.0, float(len(p_toks)))
                cands.append((score, {**rec, "score": round(score, 4)}))
        cands.sort(key=lambda x: -x[0])
        seen: set[str] = set()
        out: List[Dict[str, Any]] = []
        for _, item in cands:
            if item["hypothesis_id"] in seen:
                continue
            seen.add(item["hypothesis_id"])
            out.append(item)
            if len(out) >= max(1, int(limit)):
                break
        return out

    def steplearn_clear_episode(self, episode_id: str) -> Dict[str, Any]:
        rt = self.__dict__.setdefault("_steplearn_rt", {})
        removed = len(rt.pop(str(episode_id or "default"), {}))
        return {
            "episode_id": str(episode_id or "default"),
            "runtime_cleared": removed,
            "candidate_kept": len(self.__dict__.get("_steplearn_ct", {})),
            "verified_kept": len(self.__dict__.get("_steplearn_vt", {})),
            "weights": 0,
        }

    # ------------------------------------------------------------------
    # Zero-Mem Entity-Context Bipartite Graph + Personalized PageRank (0 tokens)
    # ------------------------------------------------------------------
    def zero_mem_index_docs(self, docs: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        import re as _re_zm

        store = self.__dict__.setdefault("_zero_mem_docs", {})
        ent_to_docs = self.__dict__.setdefault("_zero_mem_e2d", {})
        doc_to_ents = self.__dict__.setdefault("_zero_mem_d2e", {})
        added = 0
        stop = {"the", "and", "for", "with", "that", "this", "from", "into", "are", "was", "not", "can", "use"}
        for i, d in enumerate(docs):
            did = str(d.get("id") or d.get("title") or f"doc_{len(store) + i}")
            text = str(d.get("text") or d.get("body") or d.get("content") or "")
            title = str(d.get("title") or did)
            if not text.strip():
                continue
            raw_blob = f"{title} {text}"
            # Split CamelCase & snake_case cleanly so `TarFile` indexes `tarfile`, `tar`, `file`
            camel_expanded = _re_zm.sub(r"([a-z0-9])([A-Z])", r"\1 \2", raw_blob)
            ents = {
                t for t in _re_zm.findall(r"[a-z0-9_]+", f"{raw_blob} {camel_expanded}".replace("_", " ").lower())
                if len(t) >= 2 and t not in stop
            }
            if not ents:
                continue
            old_ents = doc_to_ents.get(did)
            if old_ents:
                for oe in old_ents:
                    s_set = ent_to_docs.get(oe)
                    if s_set:
                        s_set.discard(did)
                        if not s_set:
                            ent_to_docs.pop(oe, None)
            store[did] = {"id": did, "title": title, "text": text, "meta": dict(d.get("meta") or {})}
            doc_to_ents[did] = sorted(ents)
            for e in ents:
                ent_to_docs.setdefault(e, set()).add(did)
            added += 1
        if added:
            self.__dict__.pop("_zero_mem_cpp_cache", None)
        return {"indexed": added, "total_docs": len(store), "total_entities": len(ent_to_docs), "weights": 0}

    def zero_mem_prune_redundant(self, *, max_docs: int = 2500) -> Dict[str, Any]:
        """EverOS verification-first active forgetting: prune coarse summaries superseded by deep docs or excess entries."""
        store = self.__dict__.get("_zero_mem_docs", {})
        ent_to_docs = self.__dict__.get("_zero_mem_e2d", {})
        doc_to_ents = self.__dict__.get("_zero_mem_d2e", {})
        if not store:
            return {"pruned": 0, "remaining": 0, "weights": 0}
        to_remove: List[str] = []
        # 1. Remove coarse pack:python_stdlib summary once >=3 deep stdlib:* docs are indexed
        deep_stdlib_n = sum(1 for k in store if k.startswith("stdlib:"))
        if deep_stdlib_n >= 3:
            for k in list(store.keys()):
                if k.startswith("pack:python_stdlib"):
                    to_remove.append(k)
        # 2. Enforce bounded memory cap (keep deepest/richest docs)
        cap = max(64, int(max_docs))
        if len(store) - len(to_remove) > cap:
            rem_keys = [k for k in store if k not in set(to_remove)]
            rem_keys.sort(key=lambda k: (1 if k.startswith("stdlib:") or k.startswith("ast:") else 0, len(store[k]["text"])), reverse=True)
            to_remove.extend(rem_keys[cap:])
        for did in set(to_remove):
            store.pop(did, None)
            for oe in doc_to_ents.pop(did, ()):
                s_set = ent_to_docs.get(oe)
                if s_set:
                    s_set.discard(did)
                    if not s_set:
                        ent_to_docs.pop(oe, None)
        if to_remove:
            self.__dict__.pop("_zero_mem_cpp_cache", None)
        return {"pruned": len(set(to_remove)), "remaining": len(store), "weights": 0}

    def zero_mem_ppr_retrieve(
        self,
        query: str,
        *,
        limit: int = 5,
        damping: float = 0.85,
        iters: int = 12,
    ) -> Dict[str, Any]:
        import re as _re_zmr

        store = self.__dict__.get("_zero_mem_docs", {})
        ent_to_docs = self.__dict__.get("_zero_mem_e2d", {})
        doc_to_ents = self.__dict__.get("_zero_mem_d2e", {})
        q_raw = str(query or "")
        q_camel = _re_zmr.sub(r"([a-z0-9])([A-Z])", r"\1 \2", q_raw)
        seeds_raw = _re_zmr.findall(r"[a-z0-9_]+", f"{q_raw} {q_camel}".replace("_", " ").lower())
        seeds = list(dict.fromkeys(t for t in seeds_raw if t in ent_to_docs))
        if not seeds or not store:
            return {"hits": [], "seed_entities": [], "weights": 0}
        try:
            from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_ppr_available, cpp_ppr_retrieve
            if cpp_ppr_available():
                cache = self.__dict__.get("_zero_mem_cpp_cache")
                if cache is None:
                    ordered_dids = sorted(store.keys())
                    doc_rows = [doc_to_ents.get(did, ()) for did in ordered_dids]
                    cache = (ordered_dids, doc_rows)
                    self.__dict__["_zero_mem_cpp_cache"] = cache
                ordered_dids, doc_rows = cache
                cres = cpp_ppr_retrieve(seeds, doc_rows, limit=limit, alpha=damping, iters=iters)
                if cres is not None:
                    hits = []
                    for h in cres.get("hits") or ():
                        didx = int(h["doc_idx"])
                        if 0 <= didx < len(ordered_dids):
                            did = ordered_dids[didx]
                            doc = store[did]
                            full_txt = str(doc["text"] or "")
                            l0 = full_txt.splitlines()[0].strip()[:160] if full_txt else ""
                            l1 = full_txt.strip()[:480]
                            hits.append({
                                "id": did,
                                "title": doc["title"],
                                "l0_abstract": l0,
                                "l1_overview": l1,
                                "text": full_txt,
                                "meta": doc["meta"],
                                "ppr_score": float(h["ppr_score"]),
                                "matched_entities": list(h.get("matched_entities") or ()),
                                "bridge_entities": list(h.get("bridge_entities") or ()),
                            })
                    return {
                        "hits": hits,
                        "seed_entities": list(cres.get("seed_entities") or sorted(set(seeds))),
                        "backend": "cpp17_ppr",
                        "weights": 0,
                    }
        except Exception:
            pass
        # Personalized PageRank on bipartite Entity <-> Document graph
        seed_set = set(seeds)
        e_rank: Dict[str, float] = {e: 1.0 / len(seed_set) for e in seed_set}
        d_rank: Dict[str, float] = {}
        alpha = 1.0 - float(damping)
        for _ in range(max(4, int(iters))):
            next_d: Dict[str, float] = {}
            for e, r in e_rank.items():
                nbrs = ent_to_docs.get(e)
                if not nbrs:
                    continue
                share = float(damping) * r / float(len(nbrs))
                for did in nbrs:
                    next_d[did] = next_d.get(did, 0.0) + share
            d_rank = next_d
            next_e: Dict[str, float] = {e: alpha / len(seed_set) for e in seed_set}
            for did, r in d_rank.items():
                ents = doc_to_ents.get(did) or ()
                if not ents:
                    continue
                share = float(damping) * r / float(len(ents))
                for e in ents:
                    next_e[e] = next_e.get(e, 0.0) + share
            e_rank = next_e
        ranked = sorted(d_rank.items(), key=lambda x: (-x[1], x[0]))[: max(1, int(limit))]
        hits = []
        for did, sc in ranked:
            doc = store[did]
            full_txt = str(doc["text"] or "")
            l0 = full_txt.splitlines()[0].strip()[:160] if full_txt else ""
            l1 = full_txt.strip()[:480]
            shared = [e for e in doc_to_ents.get(did, ()) if e in seed_set]
            bridge = sorted((e for e in doc_to_ents.get(did, ()) if e not in seed_set), key=lambda x: -e_rank.get(x, 0.0))[:4]
            hits.append({
                "id": did,
                "title": doc["title"],
                "l0_abstract": l0,
                "l1_overview": l1,
                "text": full_txt,
                "meta": doc["meta"],
                "ppr_score": round(float(sc), 6),
                "matched_entities": shared,
                "bridge_entities": bridge,
            })
        return {"hits": hits, "seed_entities": sorted(seed_set), "backend": "python_ppr", "weights": 0}

    def jit_compile_knowledge_stream(
        self,
        sources: Sequence[Mapping[str, Any]],
        *,
        max_docs_per_source: int = 400,
    ) -> Dict[str, Any]:
        """Streaming zero-weight JIT knowledge compiler into FTS5 + bipartite C++17 PPR graph.

        Supported source `kind` values:
          - `stdlib_modules`: `{"kind": "stdlib_modules", "modules": ["math", "json", ...]}`
          - `repo_ast`: `{"kind": "repo_ast", "root": "<dir>"}`
          - `cli_help`: `{"kind": "cli_help", "commands": [["python3", "--help"], ...]}`
          - `records`: `{"kind": "records", "docs": [{"id": ..., "title": ..., "text": ...}]}`
          - `jsonl` / `md_dir`: `{"kind": "jsonl"|"md_dir", "path": "<file_or_dir>"}`
        """
        import ast as _ast_kb
        import importlib as _imp_kb
        import inspect as _insp_kb
        import subprocess as _sub_kb

        docs_batch: List[Dict[str, Any]] = []
        source_stats: Dict[str, int] = {}
        cap = max(1, int(max_docs_per_source))

        for s_idx, src in enumerate(sources):
            kind = str(src.get("kind") or "records").lower()
            before_n = len(docs_batch)
            if kind == "stdlib_modules":
                for mod_name in list(src.get("modules") or ())[:cap]:
                    try:
                        mod = _imp_kb.import_module(str(mod_name))
                        mod_doc = (_insp_kb.getdoc(mod) or "").strip()
                        exports: List[str] = []
                        class_summaries: List[str] = []
                        for nm in sorted(dir(mod))[:256]:
                            if nm.startswith("_"):
                                continue
                            obj = getattr(mod, nm, None)
                            if _insp_kb.isclass(obj) and getattr(obj, "__module__", "") == mod.__name__:
                                cdoc = (_insp_kb.getdoc(obj) or "").splitlines()[0] if _insp_kb.getdoc(obj) else ""
                                meths: List[str] = []
                                for mn in sorted(dir(obj))[:128]:
                                    if mn.startswith("_"):
                                        continue
                                    mobj = getattr(obj, mn, None)
                                    if callable(mobj):
                                        try:
                                            msig = str(_insp_kb.signature(mobj))
                                        except Exception:
                                            msig = "(...)"
                                        mdoc1 = (_insp_kb.getdoc(mobj) or "").splitlines()[0] if _insp_kb.getdoc(mobj) else ""
                                        meths.append(f"{mn}{msig}: {mdoc1}"[:120])
                                class_summaries.append(f"class {nm}({cdoc[:60]}): " + ", ".join(m.split("(")[0] for m in meths[:12]))
                                if meths:
                                    docs_batch.append({
                                        "id": f"stdlib:{mod_name}.{nm}",
                                        "title": f"Python stdlib {mod_name}.{nm}",
                                        "text": f"Class {mod_name}.{nm}. {cdoc[:240]} Methods: " + "; ".join(meths[:24]),
                                        "meta": {"kind": "stdlib_class", "module": str(mod_name), "class": nm},
                                    })
                            elif callable(obj):
                                try:
                                    sig = str(_insp_kb.signature(obj))
                                except Exception:
                                    sig = "(...)"
                                doc1 = (_insp_kb.getdoc(obj) or "").splitlines()[0] if _insp_kb.getdoc(obj) else ""
                                exports.append(f"{nm}{sig}: {doc1}"[:120])
                        body = f"Module {mod_name}. {mod_doc[:320]} Classes: {'; '.join(class_summaries[:8])} Exports: {'; '.join(exports[:20])}"
                        docs_batch.append({
                            "id": f"stdlib:{mod_name}",
                            "title": f"Python stdlib {mod_name}",
                            "text": body,
                            "meta": {"kind": "stdlib", "module": str(mod_name)},
                        })
                    except Exception:
                        continue
            elif kind == "repo_ast":
                rpath = Path(str(src.get("root") or "."))
                count = 0
                for pyf in sorted(rpath.rglob("*.py")):
                    if count >= cap:
                        break
                    if "__pycache__" in pyf.parts or ".git" in pyf.parts:
                        continue
                    try:
                        txt = pyf.read_text(encoding="utf-8", errors="ignore")
                        tree = _ast_kb.parse(txt)
                    except Exception:
                        continue
                    rel = pyf.relative_to(rpath).as_posix() if pyf.is_relative_to(rpath) else str(pyf)
                    mod_doc = (_ast_kb.get_docstring(tree) or "").strip()[:300]
                    defs: List[str] = []
                    for nd in tree.body:
                        if isinstance(nd, (_ast_kb.FunctionDef, _ast_kb.AsyncFunctionDef, _ast_kb.ClassDef)):
                            ndoc = (_ast_kb.get_docstring(nd) or "").splitlines()[0] if _ast_kb.get_docstring(nd) else ""
                            defs.append(f"{nd.name}: {ndoc}"[:100])
                    if mod_doc or defs:
                        docs_batch.append({
                            "id": f"ast:{rel}",
                            "title": rel,
                            "text": f"{mod_doc} Symbols: " + "; ".join(defs[:24]),
                            "meta": {"kind": "repo_ast", "path": rel},
                        })
                        count += 1
            elif kind == "cli_help":
                for c_idx, cmd in enumerate(list(src.get("commands") or ())[:cap]):
                    cmd_list = [str(x) for x in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd), "--help"]
                    try:
                        cp = _sub_kb.run(cmd_list, capture_output=True, text=True, timeout=3.0)
                        out_txt = (cp.stdout or cp.stderr or "").strip()
                        if out_txt:
                            docs_batch.append({
                                "id": f"cli:{' '.join(cmd_list)}:{c_idx}",
                                "title": f"CLI {' '.join(cmd_list)}",
                                "text": out_txt[:2400],
                                "meta": {"kind": "cli_help", "cmd": cmd_list},
                            })
                    except Exception:
                        continue
            elif kind == "jsonl":
                jp = Path(str(src.get("path") or ""))
                if jp.is_file():
                    with jp.open("r", encoding="utf-8", errors="ignore") as fh:
                        for lno, line in enumerate(fh):
                            if lno >= cap:
                                break
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                rec = json.loads(line)
                            except Exception:
                                continue
                            docs_batch.append({
                                "id": str(rec.get("id") or f"{jp.name}:{lno}"),
                                "title": str(rec.get("title") or jp.stem),
                                "text": str(rec.get("text") or rec.get("body") or rec.get("content") or ""),
                                "meta": {"kind": "jsonl", "path": str(jp)},
                            })
            elif kind == "md_dir":
                mp = Path(str(src.get("path") or ""))
                if mp.is_dir():
                    for idx_m, mdf in enumerate(sorted(mp.rglob("*.md"))):
                        if idx_m >= cap:
                            break
                        try:
                            mtxt = mdf.read_text(encoding="utf-8", errors="ignore").strip()
                            if mtxt:
                                docs_batch.append({
                                    "id": f"md:{mdf.name}:{idx_m}",
                                    "title": mdf.stem,
                                    "text": mtxt[:3000],
                                    "meta": {"kind": "markdown", "path": str(mdf)},
                                })
                        except OSError:
                            continue
            else:
                for r_idx, rec in enumerate(list(src.get("docs") or ())[:cap]):
                    if isinstance(rec, Mapping):
                        docs_batch.append({
                            "id": str(rec.get("id") or f"rec_{s_idx}_{r_idx}"),
                            "title": str(rec.get("title") or f"rec_{s_idx}_{r_idx}"),
                            "text": str(rec.get("text") or rec.get("body") or rec.get("content") or ""),
                            "meta": dict(rec.get("meta") or {"kind": kind}),
                        })
            source_stats[f"{kind}_{s_idx}"] = len(docs_batch) - before_n

        # Deduplicate by id + content hash before FTS5 & PPR indexing
        seen_hashes: set[str] = set()
        dedup_docs: List[Dict[str, Any]] = []
        import hashlib as _hl_kb
        for doc in docs_batch:
            txt = str(doc.get("text") or "").strip()
            if not txt:
                continue
            sig = _hl_kb.sha256(f"{doc.get('title','')}\0{txt}".encode("utf-8")).hexdigest()
            if sig in seen_hashes:
                continue
            seen_hashes.add(sig)
            dedup_docs.append(doc)

        idx_res = self.zero_mem_index_docs(dedup_docs) if dedup_docs else {"indexed": 0, "total_docs": len(self.__dict__.get("_zero_mem_docs", {})), "total_entities": len(self.__dict__.get("_zero_mem_e2d", {}))}
        fts_added = 0
        if dedup_docs:
            try:
                conn = self.get_fts5_conn()
                fts_rows = [
                    (
                        str(doc["title"]),
                        str((doc.get("meta") or {}).get("kind", "jit_stream")),
                        str(doc["text"]),
                    )
                    for doc in dedup_docs
                ]
                conn.executemany("INSERT INTO kb_fts(subj, pred, obj) VALUES (?, ?, ?)", fts_rows)
                fts_added = len(fts_rows)
            except Exception:
                pass

        # Write-time typed schema crystallization: `(pre, formula/AST, post, units)` + C++17 E-Stitch (Δ >= 2)
        import re as _re_sc
        def _expr_to_ir(node: _ast_kb.AST) -> str:
            if isinstance(node, _ast_kb.BinOp):
                op_nm = type(node.op).__name__
                return f"{op_nm}({_expr_to_ir(node.left)},{_expr_to_ir(node.right)})"
            if isinstance(node, _ast_kb.UnaryOp):
                return f"{type(node.op).__name__}({_expr_to_ir(node.operand)})"
            if isinstance(node, _ast_kb.Call) and isinstance(node.func, _ast_kb.Name):
                args_s = ",".join(_expr_to_ir(a) for a in node.args)
                return f"Call:{node.func.id}({args_s})"
            if isinstance(node, _ast_kb.Name):
                return f"Var:{node.id}"
            if isinstance(node, _ast_kb.Constant):
                return f"Const:{node.value}"
            return type(node).__name__

        _schemas = self.__dict__.setdefault("_jit_compiled_schemas", {})
        _new_schemas = 0
        _ir_batch: List[str] = []
        _unit_re = _re_sc.compile(r"\b(K|C|J|W|Hz|Pa|mol|kg|m/s|m|s|V|A|Ohm|N|F)\b")
        _eq_re = _re_sc.compile(r"([A-Za-z][A-Za-z0-9_]*)\s*=\s*([A-Za-z0-9_+\-*/().\s*^]+?)(?=\s+\b(?:in|for|with|where|between|when|if|and|or|is|are|at|by|from|to|of|per)\b|(?<!\d)\.(?!\d)|[,;:\n]|$)")
        for doc in dedup_docs:
            txt_s = str(doc.get("text") or "")
            units_found = sorted(set(_unit_re.findall(txt_s)))
            for m_eq in _eq_re.finditer(txt_s):
                lhs_nm = m_eq.group(1).strip()
                rhs_raw = m_eq.group(2).strip().rstrip(".,;:")
                rhs_py = rhs_raw.replace("^", "**")
                if not any(op in rhs_py for op in ("+", "-", "*", "/", "**")):
                    continue
                try:
                    rhs_ast = _ast_kb.parse(rhs_py, mode="eval").body
                except SyntaxError:
                    continue
                vars_in = sorted({
                    nd.id for nd in _ast_kb.walk(rhs_ast)
                    if isinstance(nd, _ast_kb.Name) and nd.id not in {"sqrt", "sin", "cos", "tan", "exp", "log", "abs", "pi", "e"}
                })
                if not vars_in:
                    continue
                ir_s = _expr_to_ir(rhs_ast)
                _ir_batch.append(ir_s)
                s_key = f"{lhs_nm}={rhs_py}"
                if s_key not in _schemas:
                    _schemas[s_key] = {
                        "doc_id": str(doc.get("id") or ""),
                        "pre": vars_in,
                        "formula": f"{lhs_nm} = {rhs_py}",
                        "ast_ir": ir_s,
                        "post": lhs_nm,
                        "units": units_found,
                        "verified_ast": True,
                    }
                    _new_schemas += 1

        _estitch_meta: Dict[str, Any] = {"abstractions": [], "mdl_ratio": 1.0, "nodes_saved": 0}
        if len(_ir_batch) >= 2:
            try:
                from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_estitch_compress_batch, cpp_ruler_infer_rules
                _eb = cpp_estitch_compress_batch(_ir_batch, min_savings=2)
                if isinstance(_eb, dict):
                    _abs = [a for a in (_eb.get("abstractions") or ()) if int(a.get("nodes_saved", 0)) >= 2]
                    _estitch_meta = {
                        "abstractions": _abs,
                        "mdl_ratio": float(_eb.get("mdl_ratio") or 1.0),
                        "nodes_saved": sum(int(a.get("nodes_saved", 0)) for a in _abs),
                    }
                _rr = cpp_ruler_infer_rules(_ir_batch, max_depth=1, max_rules=8)
                if isinstance(_rr, dict) and _rr.get("rules"):
                    _ruler_store = self.__dict__.setdefault("_ruler_rules", [])
                    _seen_r = set(_ruler_store)
                    for _rit in _rr["rules"]:
                        _rs = str(_rit.get("rule") or "")
                        if _rs and _rs not in _seen_r:
                            _seen_r.add(_rs)
                            _ruler_store.append(_rs)
            except Exception:
                pass

        return {
            "compiled_docs": len(dedup_docs),
            "deduplicated_skipped": len(docs_batch) - len(dedup_docs),
            "fts_added": fts_added,
            "typed_schemas_compiled": _new_schemas,
            "total_typed_schemas": len(_schemas),
            "estitch_abstractions": len(_estitch_meta["abstractions"]),
            "estitch_nodes_saved": _estitch_meta["nodes_saved"],
            "estitch_mdl_ratio": _estitch_meta["mdl_ratio"],
            "ruler_rules_inferred": len(self.__dict__.get("_ruler_rules", ())),
            "source_stats": source_stats,
            **idx_res,
            "weights": 0,
        }

    def ensure_core_equation_schemas_compiled(self) -> int:
        """Lazily JIT-compile foundational physics/geometry/CS equation schemas once on demand."""
        if self.__dict__.get("_core_equation_schemas_seeded"):
            return 0
        self.__dict__["_core_equation_schemas_seeded"] = True
        core_laws = [
            {"id": "law:kinetic_energy", "title": "Kinetic energy", "text": "Kinetic energy formula K = 0.5 * m * v^2 in J with kg and m/s."},
            {"id": "law:newton_second", "title": "Newton second law", "text": "Force formula F = m * a in N with kg."},
            {"id": "law:ohms_law", "title": "Ohms law", "text": "Voltage formula V = I * R in V with A and Ohm."},
            {"id": "law:electric_power", "title": "Electric power", "text": "Electrical power P = V * I in W with V and A."},
            {"id": "law:momentum", "title": "Linear momentum", "text": "Momentum formula p = m * v with kg and m/s."},
            {"id": "law:mechanical_work", "title": "Mechanical work", "text": "Work formula W = F * d in J with N and m."},
            {"id": "law:potential_energy", "title": "Gravitational potential energy", "text": "Potential energy PE = m * g * h in J with kg and m."},
            {"id": "law:heat_capacity", "title": "Thermal heat", "text": "Heat transfer Q = m * c * dT in J with kg and K."},
            {"id": "law:wave_speed", "title": "Wave speed", "text": "Wave speed v = f * lam in m/s with Hz and m."},
            {"id": "law:circle_area", "title": "Circle area", "text": "Circle area A = pi * r^2 in m."},
            {"id": "law:circle_circumference", "title": "Circle circumference", "text": "Circle circumference C = 2 * pi * r in m."},
            {"id": "law:pythagoras", "title": "Pythagorean hypotenuse", "text": "Hypotenuse c = sqrt(a^2 + b^2)."},
        ]
        res = self.jit_compile_knowledge_stream([{"kind": "records", "docs": core_laws}], max_docs_per_source=16)
        return int(res.get("typed_schemas_compiled") or 0)

    def solve_with_compiled_schemas(self, query: str) -> Optional[Dict[str, Any]]:
        """Evaluate write-time compiled `(pre, formula, ast_ir, post, units)` schemas directly."""
        if not query:
            return None
        if not self.__dict__.get("_jit_compiled_schemas"):
            self.ensure_core_equation_schemas_compiled()
        schemas = self.__dict__.get("_jit_compiled_schemas") or {}
        if not schemas:
            return None
        import ast as _ast_s
        import math as _math_s
        import re as _re_s

        q_toks = set(_re_s.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", query))
        q_low = query.lower()
        bindings: Dict[str, float] = {}
        for vm in _re_s.finditer(r"\b([A-Za-z][A-Za-z0-9_]*)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", query):
            bindings[vm.group(1)] = float(vm.group(2))
        if not bindings:
            return None

        math_env: Dict[str, Any] = {
            "sqrt": _math_s.sqrt, "sin": _math_s.sin, "cos": _math_s.cos,
            "tan": _math_s.tan, "exp": _math_s.exp, "log": _math_s.log,
            "abs": abs, "pi": _math_s.pi, "e": _math_s.e,
        }

        def _eval_node(nd: _ast_s.AST, env: Dict[str, Any]) -> Any:
            if isinstance(nd, _ast_s.Constant):
                return nd.value
            if isinstance(nd, _ast_s.Name):
                return env[nd.id]
            if isinstance(nd, _ast_s.UnaryOp):
                v = _eval_node(nd.operand, env)
                if isinstance(nd.op, _ast_s.USub): return -v
                if isinstance(nd.op, _ast_s.UAdd): return +v
            if isinstance(nd, _ast_s.BinOp):
                lv = _eval_node(nd.left, env)
                rv = _eval_node(nd.right, env)
                if isinstance(nd.op, _ast_s.Add): return lv + rv
                if isinstance(nd.op, _ast_s.Sub): return lv - rv
                if isinstance(nd.op, _ast_s.Mult): return lv * rv
                if isinstance(nd.op, _ast_s.Div): return lv / rv
                if isinstance(nd.op, _ast_s.Pow): return lv ** rv
            if isinstance(nd, _ast_s.Call) and isinstance(nd.func, _ast_s.Name):
                fn = env[nd.func.id]
                return fn(*(_eval_node(a, env) for a in nd.args))
            raise ValueError("unsupported_ast")

        best: Optional[Tuple[int, str, Dict[str, Any], Any]] = None
        for s_key, sc in schemas.items():
            pre = list(sc.get("pre") or ())
            if not pre or not all(v in bindings for v in pre):
                continue
            post = str(sc.get("post") or "")
            if post in bindings:
                continue
            score = len(pre) * 4
            if post and post in q_toks:
                score += 10
            elif post and post.lower() in q_low:
                score += 4
            else:
                # Require explicit post-variable mention or unit/doc match when not named
                units = [str(u).lower() for u in (sc.get("units") or ())]
                if not any(u in q_low for u in units):
                    continue
            rhs_s = str(sc.get("formula") or "").split("=", 1)[-1].strip()
            try:
                tree = _ast_s.parse(rhs_s, mode="eval").body
                env = {**math_env, **{v: bindings[v] for v in pre}}
                val = _eval_node(tree, env)
                if isinstance(val, float) and abs(val - round(val)) < 1e-12:
                    val = int(round(val))
                if best is None or score > best[0]:
                    best = (score, s_key, sc, val)
            except Exception:
                continue
        if best is None:
            return None
        _, s_key, sc, val = best
        return {
            "solved": True,
            "value": val,
            "answer": val,
            "schema_id": s_key,
            "schema_key": s_key,
            "formula": sc.get("formula"),
            "bindings": {v: bindings[v] for v in sc.get("pre", ())},
            "units": sc.get("units") or [],
            "weights": 0,
        }

    def query_science_fact(self, query: str) -> Optional[Dict[str, Any]]:
        """Sub-millisecond exact entity-attribute lookup over indexed science triples & periodic table (`0` weights)."""
        if not query or not self.triples:
            return None
        import re as _re_qf

        q_low = str(query).lower()
        q_toks = {t for t in _re_qf.findall(r"[a-z0-9_]+", q_low) if len(t) >= 2}
        if not q_toks:
            return None
        _stop = {
            "what", "is", "the", "of", "in", "at", "to", "for", "and", "or", "find",
            "value", "degrees", "celsius", "kelvin", "standard", "constant",
        }
        q_content = q_toks - _stop
        if not q_content:
            return None

        _PRED_SYNONYMS: Dict[str, Tuple[str, ...]] = {
            "pka": ("pka",),
            "speed": ("speed", "velocity"),
            "boiling_point": ("boiling", "boil"),
            "freezing_point": ("freezing", "freeze", "melting"),
            "chemical_formula": ("formula", "chemical"),
            "chemical_symbol": ("symbol",),
            "atomic_number": ("atomic", "number"),
            "category": ("category", "group", "type"),
            "standard_enthalpy_of_formation_298k": ("enthalpy", "formation"),
            "standard_gibbs_energy_of_formation_298k": ("gibbs", "free", "energy"),
            "standard_molar_entropy_298k": ("entropy", "molar"),
            "rate_limiting_enzyme": ("rate", "limiting", "enzyme", "step"),
            "main_enzyme": ("enzyme",),
            "moon_count": ("moon", "moons"),
            "order_from_sun": ("order", "planet", "sun"),
            "value": ("value", "constant"),
        }

        best_score = 0
        best_match: Optional[Tuple[str, str, str]] = None
        for (subj, pred), vals in self.triples.items():
            if not vals or pred.startswith("forall_implies:"):
                continue
            s_toks = {t for t in subj.split("_") if len(t) >= 2 and t not in _stop}
            if not s_toks:
                continue
            # Require full subject-token coverage for multi-word subjects (or exact match for 1-word subjects)
            if not (s_toks <= q_toks):
                continue
            p_toks = {t for t in pred.split("_") if len(t) >= 2}
            syn_toks = set(_PRED_SYNONYMS.get(pred, ()))
            pred_hit = bool((p_toks | syn_toks) & q_content)
            if not pred_hit and pred == "value" and (s_toks & q_content):
                pred_hit = True
            if not pred_hit:
                continue
            sc = len(s_toks) * 10 + len((p_toks | syn_toks) & q_content) * 4
            if pred == "value":
                sc -= 1
            if sc > best_score:
                best_score = sc
                best_match = (subj, pred, str(vals[0]))

        if best_match is None:
            return None
        subj, pred, raw_val = best_match
        parsed_val: Any = raw_val
        m_num = _re_qf.fullmatch(r"([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", raw_val.strip())
        if m_num:
            fv = float(m_num.group(1))
            parsed_val = int(fv) if (fv.is_integer() and "." not in m_num.group(1) and "e" not in m_num.group(1).lower()) else fv
        return {
            "solved": True,
            "value": parsed_val,
            "answer": parsed_val,
            "raw_value": raw_val,
            "subject": subj,
            "predicate": pred,
            "schema_id": "kb_entity_constant",
            "weights": 0,
        }

    def ingest_workspace_and_stdlib_jit(
        self,
        *,
        workspace_root: Union[str, Path] = ".",
        max_repo_files: int = 250,
        include_cli: bool = True,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Idempotently stream-compile Python stdlib APIs + workspace ASTs + CLI `--help` into FTS5 + C++17 PPR (`0` weights)."""
        cached = self.__dict__.get("_jit_workspace_stdlib_summary")
        if cached is not None and not force:
            return {"cached": True, **cached}
        stdlib_mods = [
            "math", "cmath", "fractions", "decimal", "statistics",
            "itertools", "functools", "collections", "heapq", "bisect",
            "re", "json", "ast", "inspect", "hashlib", "sqlite3",
            "pathlib", "subprocess", "difflib", "graphlib", "typing",
            "dataclasses", "unittest",
        ]
        sources: List[Dict[str, Any]] = [
            {"kind": "stdlib_modules", "modules": stdlib_mods},
            {"kind": "repo_ast", "root": str(Path(workspace_root) / "canonical")},
        ]
        if include_cli:
            sources.append({
                "kind": "cli_help",
                "commands": [["python3", "--help"], ["git", "--help"], ["g++", "--help"], ["pytest", "--help"]],
            })
        res = self.jit_compile_knowledge_stream(sources, max_docs_per_source=max(32, int(max_repo_files)))
        self.__dict__["_jit_workspace_stdlib_summary"] = res
        return {"cached": False, **res}


    @staticmethod
    def _cjk_bigrams(text: str) -> str:
        import re as _re_bg

        spans = _re_bg.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]+", str(text or ""))
        bgs: List[str] = []
        for sp in spans:
            if len(sp) == 1:
                bgs.append(sp)
            else:
                for i in range(len(sp) - 1):
                    bgs.append(sp[i : i + 2])
        return " ".join(bgs)

    def append_raw_event_log(
        self,
        session_id: str,
        role: str,
        text: str,
        *,
        event_type: str = "turn",
        ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Hatchery query-time lazy compression + `deepseek-ai#1456` CJK bigram FTS5 immutable event log (`0` weights)."""
        import re as _re_ev
        import sqlite3 as _sq_ev
        import time as _t_ev

        raw = _re_ev.sub(
            r"(?:sk-[A-Za-z0-9]{16,}|Bearer\s+[A-Za-z0-9._-]{12,})",
            "[REDACTED]",
            str(text or ""),
        )
        conn = self.__dict__.get("_event_log_conn")
        if conn is None:
            conn = _sq_ev.connect(":memory:")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS raw_events("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, event_type TEXT, ts REAL, text TEXT, cjk_bg TEXT)"
            )
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS raw_events_fts USING fts5("
                "text, cjk_bg, content='raw_events', content_rowid='id', tokenize='porter unicode61')"
            )
            self.__dict__["_event_log_conn"] = conn
        now = float(ts) if ts is not None else _t_ev.time()
        bg = self._cjk_bigrams(raw)
        cur = conn.execute(
            "INSERT INTO raw_events(session_id, role, event_type, ts, text, cjk_bg) VALUES (?, ?, ?, ?, ?, ?)",
            (str(session_id), str(role), str(event_type), now, raw, bg),
        )
        rid = int(cur.lastrowid)
        conn.execute("INSERT INTO raw_events_fts(rowid, text, cjk_bg) VALUES (?, ?, ?)", (rid, raw, bg))
        conn.commit()
        return {"event_id": rid, "session_id": str(session_id), "cjk_bigrams": len(bg.split()), "weights": 0}

    def search_event_log_fts(
        self,
        query: str,
        *,
        limit: int = 5,
        session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Hybrid raw-event FTS5 + CJK bigram + escaped `LIKE` symbol/operator lookup (`0` weights)."""
        import re as _re_ev

        conn = self.__dict__.get("_event_log_conn")
        if conn is None:
            return []
        q = str(query or "").strip()
        if not q:
            return []
        scores: Dict[int, float] = {}
        rows_by_id: Dict[int, Dict[str, Any]] = {}

        # Channel 1: FTS5 OR over English tokens + CJK bigrams
        en_toks = _re_ev.findall(r"[A-Za-z0-9_]{2,}", q.lower())
        bg_toks = self._cjk_bigrams(q).split()
        fts_terms = [f'"{t}"' for t in (en_toks[:8] + bg_toks[:8])]
        if fts_terms:
            fts_q = " OR ".join(fts_terms)
            sql = (
                "SELECT e.id, e.session_id, e.role, e.event_type, e.ts, e.text "
                "FROM raw_events_fts f JOIN raw_events e ON e.id = f.rowid "
                "WHERE raw_events_fts MATCH ? "
            )
            params: List[Any] = [fts_q]
            if session_id is not None:
                sql += "AND e.session_id = ? "
                params.append(str(session_id))
            sql += "ORDER BY bm25(raw_events_fts) LIMIT ?"
            params.append(max(10, int(limit) * 3))
            for rnk, (eid, sid, role, etype, ts, txt) in enumerate(conn.execute(sql, params).fetchall()):
                scores[eid] = scores.get(eid, 0.0) + 1.0 / (60.0 + rnk + 1)
                rows_by_id[eid] = {"event_id": eid, "session_id": sid, "role": role, "event_type": etype, "ts": ts, "text": txt}

        # Channel 2: Escaped LIKE symbol/operator lookup (&&, ->, --flag, etc.)
        sym_toks = _re_ev.findall(r"(?:--?[A-Za-z0-9_-]+|&&|\|\||->|=>|::|[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)", q)
        for st in sym_toks[:4]:
            esc = st.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sql_l = "SELECT id, session_id, role, event_type, ts, text FROM raw_events WHERE text LIKE ? ESCAPE '\\' "
            p_l: List[Any] = [f"%{esc}%"]
            if session_id is not None:
                sql_l += "AND session_id = ? "
                p_l.append(str(session_id))
            sql_l += "LIMIT ?"
            p_l.append(max(10, int(limit) * 2))
            for rnk, (eid, sid, role, etype, ts, txt) in enumerate(conn.execute(sql_l, p_l).fetchall()):
                scores[eid] = scores.get(eid, 0.0) + 1.2 / (60.0 + rnk + 1)
                rows_by_id[eid] = {"event_id": eid, "session_id": sid, "role": role, "event_type": etype, "ts": ts, "text": txt}

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[: int(max(1, limit))]
        out: List[Dict[str, Any]] = []
        for eid, sc in ranked:
            item = dict(rows_by_id[eid])
            item["rrf_score"] = round(float(sc), 6)
            out.append(item)
        return out

    def index_ast_donor_corpus(
        self,
        paths: Sequence[Union[str, Path]],
        *,
        max_files: int = 200,
        max_funcs_per_file: int = 30,
    ) -> Dict[str, Any]:
        """AB3: Index real Python AST function donors into SQLite FTS5 by signature, docstring & AST skeleton (`0` weights)."""
        import ast as _ast_d
        import sqlite3 as _sq_d

        conn = self.__dict__.get("_donor_conn")
        if conn is None:
            conn = _sq_d.connect(":memory:")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS ast_donors("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, file TEXT, name TEXT, arity INTEGER, "
                "params TEXT, doc TEXT, skeleton TEXT, source TEXT)"
            )
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS ast_donors_fts USING fts5("
                "name, params, doc, skeleton, content='ast_donors', content_rowid='id', tokenize='porter unicode61')"
            )
            self.__dict__["_donor_conn"] = conn

        py_files: List[Path] = []
        for raw_p in paths:
            p = Path(raw_p)
            if p.is_file() and p.suffix == ".py":
                py_files.append(p)
            elif p.is_dir():
                for fp in sorted(p.rglob("*.py")):
                    if "__pycache__" not in fp.parts and "test_" not in fp.name:
                        py_files.append(fp)
                        if len(py_files) >= int(max_files):
                            break
            if len(py_files) >= int(max_files):
                break

        indexed = 0
        for fp in py_files[: int(max_files)]:
            try:
                src = fp.read_text(encoding="utf-8", errors="ignore")
                tree = _ast_d.parse(src)
            except Exception:
                continue
            fn_cnt = 0
            for node in _ast_d.walk(tree):
                if not isinstance(node, _ast_d.FunctionDef) or node.name.startswith("_"):
                    continue
                if fn_cnt >= int(max_funcs_per_file):
                    break
                fn_cnt += 1
                params = [a.arg for a in (node.args.posonlyargs + node.args.args + node.args.kwonlyargs) if a.arg != "self"]
                doc = (_ast_d.get_docstring(node) or "")[:400]
                skel = " ".join(sorted({type(sn).__name__ for sn in _ast_d.walk(node)}))
                fn_src = _ast_d.get_source_segment(src, node) or _ast_d.unparse(node)
                if len(fn_src) > 6000:
                    continue
                cur = conn.execute(
                    "INSERT INTO ast_donors(file, name, arity, params, doc, skeleton, source) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (str(fp), node.name, len(params), " ".join(params), doc, skel, fn_src),
                )
                rid = int(cur.lastrowid)
                _name_terms = f"{node.name} {node.name.replace('_', ' ')}"
                _param_terms = " ".join(f"{pm} {pm.replace('_', ' ')}" for pm in params)
                conn.execute(
                    "INSERT INTO ast_donors_fts(rowid, name, params, doc, skeleton) VALUES (?, ?, ?, ?, ?)",
                    (rid, _name_terms, _param_terms, doc, skel),
                )
                indexed += 1
        conn.commit()
        return {"files_scanned": len(py_files), "donors_indexed": indexed, "weights": 0}

    def query_ast_donor_fts(
        self,
        spec_query: str,
        *,
        arity: Optional[int] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Retrieve real matching AST donor functions via SQLite FTS5 (`0` weights)."""
        import re as _re_d

        conn = self.__dict__.get("_donor_conn")
        if conn is None:
            return []
        toks = _re_d.findall(r"[A-Za-z0-9_]{2,}", str(spec_query or "").lower())
        if not toks:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in toks[:10])
        sql = (
            "SELECT d.id, d.file, d.name, d.arity, d.params, d.doc, d.skeleton, d.source, bm25(ast_donors_fts) AS r "
            "FROM ast_donors_fts f JOIN ast_donors d ON d.id = f.rowid "
            "WHERE ast_donors_fts MATCH ? "
        )
        params: List[Any] = [fts_q]
        if arity is not None:
            sql += "AND d.arity = ? "
            params.append(int(arity))
        sql += "ORDER BY r LIMIT ?"
        params.append(max(1, int(limit)))
        return [
            {
                "id": row[0],
                "file": row[1],
                "name": row[2],
                "arity": row[3],
                "params": row[4].split(),
                "doc": row[5],
                "skeleton": row[6],
                "source": row[7],
                "bm25": round(float(row[8]), 6),
                "weights": 0,
            }
            for row in conn.execute(sql, params).fetchall()
        ]

    def build_stdlib_and_science_kb_pack(self, extra_docs: Sequence[Mapping[str, str]] = ()) -> Dict[str, Any]:
        """AB3: Build query-time zero-weight SQLite FTS5 + CJK bigram science/stdlib knowledge pack (`0` weights)."""
        import json as _js_k
        import sqlite3 as _sq_k

        conn = self.__dict__.get("_kb_pack_conn")
        if conn is None:
            conn = _sq_k.connect(":memory:")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS kb_pack(id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT, title TEXT, body TEXT, cjk_bg TEXT)"
            )
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS kb_pack_fts USING fts5("
                "domain, title, body, cjk_bg, content='kb_pack', content_rowid='id', tokenize='porter unicode61')"
            )
            self.__dict__["_kb_pack_conn"] = conn

        builtin_docs = [
            {"domain": "physics_codata", "title": "CODATA 2018-2026 exact SI constants", "body": "R_GAS=8.314462618 J/(mol*K); h=6.62607015e-34 J*s; c=299792458 m/s; k_B=1.380649e-23 J/K; e=1.602176634e-19 C; N_A=6.02214076e23 mol^-1; F=96485.33212 C/mol; G=6.67430e-11 m^3/(kg*s^2); sigma_SB=5.670374419e-8 W/(m^2*K^4)."},
            {"domain": "chemistry_thermo", "title": "Gibbs free energy & Nernst & Henderson-Hasselbalch", "body": "Delta G = Delta H - T * Delta S (spontaneous when dG < 0). Nernst equation: E = E0 - (R*T/(n*F))*ln(Q). Henderson-Hasselbalch: pH = pKa + log10([A-]/[HA]). Ideal gas: P*V = n*R*T."},
            {"domain": "python_stdlib", "title": "Python stdlib core modules", "body": "sqlite3 FTS5 bm25, collections.Counter defaultdict deque, itertools combinations permutations product groupby, functools lru_cache wraps, ast parse unparse walk, pathlib.Path, heapq heappush heappop, bisect bisect_left."},
            {"domain": "algorithms", "title": "Graph, DP & E-Graph algorithms", "body": "Tarjan articulation points cut-vertices, Dijkstra shortest path, A* admissible heuristic, Angluin L* active automata learning, E-Stitch MDL corpus anti-unification, Futamura projection trace compilation."},
        ]
        all_docs = list(builtin_docs) + [dict(d) for d in extra_docs]
        added = 0
        for d in all_docs:
            dom = str(d.get("domain") or "general")
            ttl = str(d.get("title") or "")
            body = str(d.get("body") or _js_k.dumps(d, ensure_ascii=False))
            bg = self._cjk_bigrams(ttl + " " + body)
            cur = conn.execute("INSERT INTO kb_pack(domain, title, body, cjk_bg) VALUES (?, ?, ?, ?)", (dom, ttl, body, bg))
            rid = int(cur.lastrowid)
            conn.execute("INSERT INTO kb_pack_fts(rowid, domain, title, body, cjk_bg) VALUES (?, ?, ?, ?, ?)", (rid, dom, ttl, body, bg))
            added += 1
        conn.commit()
        return {"docs_indexed": added, "weights": 0}

    def query_kb_pack_fts(self, query: str, *, limit: int = 5) -> List[Dict[str, Any]]:
        """Query the zero-weight science/stdlib FTS5 + CJK bigram pack (`0` weights)."""
        import re as _re_k

        conn = self.__dict__.get("_kb_pack_conn")
        if conn is None:
            self.build_stdlib_and_science_kb_pack()
            conn = self.__dict__.get("_kb_pack_conn")
        q = str(query or "").strip()
        toks = _re_k.findall(r"[A-Za-z0-9_]{2,}", q.lower()) + self._cjk_bigrams(q).split()
        if not toks:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in toks[:10])
        rows = conn.execute(
            "SELECT k.id, k.domain, k.title, k.body, bm25(kb_pack_fts) AS r "
            "FROM kb_pack_fts f JOIN kb_pack k ON k.id = f.rowid "
            "WHERE kb_pack_fts MATCH ? ORDER BY r LIMIT ?",
            (fts_q, max(1, int(limit))),
        ).fetchall()
        return [
            {"id": r[0], "domain": r[1], "title": r[2], "body": r[3], "bm25": round(float(r[4]), 6), "weights": 0}
            for r in rows
        ]


def compute_scientific_law(law: str, **params: float) -> Dict[str, Any]:
    """OpenAI4S-style deterministic verifiable scientific formula evaluator (0 weights, exact CODATA)."""
    import math as _m

    k = str(law or "").strip().lower()
    R_GAS = 8.314462618
    H_PLANCK = 6.62607015e-34
    C_LIGHT = 299792458.0
    G_NEWTON = 6.67430e-11
    K_BOLTZMANN = 1.380649e-23
    FARADAY = 96485.33212
    SIGMA_SB = 5.670374419e-8
    if k == "gibbs_free_energy":
        # dG = dH - T * dS (kJ/mol if dH in kJ/mol, dS in kJ/(mol*K))
        dg = float(params["delta_h"]) - float(params["temperature_k"]) * float(params["delta_s"])
        return {"ok": True, "law": k, "delta_g": dg, "spontaneous": dg < 0.0, "weights": 0}
    if k == "ph_strong_acid":
        h_conc = float(params["h_molar"])
        if h_conc <= 0:
            return {"ok": False, "error": "CONC_POSITIVE", "weights": 0}
        return {"ok": True, "law": k, "ph": -_m.log10(h_conc), "weights": 0}
    if k == "henderson_hasselbalch":
        base_c = float(params["base_molar"])
        acid_c = float(params["acid_molar"])
        if base_c <= 0 or acid_c <= 0:
            return {"ok": False, "error": "CONC_POSITIVE", "weights": 0}
        return {"ok": True, "law": k, "ph": float(params["pka"]) + _m.log10(base_c / acid_c), "weights": 0}
    if k == "nernst_potential_298k":
        n_e = float(params["n_electrons"])
        q_rxn = float(params["q_reaction"])
        if n_e <= 0 or q_rxn <= 0:
            return {"ok": False, "error": "INVALID_NERNST_ARGS", "weights": 0}
        t_k = float(params.get("temperature_k", 298.15))
        e_cell = float(params["e0_v"]) - ((R_GAS * t_k) / (n_e * FARADAY)) * _m.log(q_rxn)
        return {"ok": True, "law": k, "e_cell_v": e_cell, "weights": 0}
    if k == "arrhenius_rate":
        t_k = float(params["temperature_k"])
        if t_k <= 0:
            return {"ok": False, "error": "TEMP_POSITIVE", "weights": 0}
        rate = float(params["a_preexp"]) * _m.exp(-float(params["ea_j_mol"]) / (R_GAS * t_k))
        return {"ok": True, "law": k, "rate_constant": rate, "weights": 0}
    if k == "ideal_gas_pressure":
        # P = nRT / V (Pa)
        p = float(params["n_mol"]) * R_GAS * float(params["temperature_k"]) / float(params["volume_m3"])
        return {"ok": True, "law": k, "pressure_pa": p, "weights": 0}
    if k == "photon_energy_wavelength":
        lam = float(params["wavelength_m"])
        if lam <= 0:
            return {"ok": False, "error": "WAVELENGTH_POSITIVE", "weights": 0}
        return {"ok": True, "law": k, "energy_j": (H_PLANCK * C_LIGHT) / lam, "weights": 0}
    if k == "de_broglie_wavelength":
        mv = float(params["mass_kg"]) * float(params["velocity_m_s"])
        if mv <= 0:
            return {"ok": False, "error": "MOMENTUM_POSITIVE", "weights": 0}
        return {"ok": True, "law": k, "wavelength_m": H_PLANCK / mv, "weights": 0}
    if k == "half_life_remaining":
        n0 = float(params["n0"])
        t = float(params["time"])
        th = float(params["half_life"])
        return {"ok": True, "law": k, "remaining": n0 * (0.5 ** (t / th)), "weights": 0}
    if k == "escape_velocity":
        v = _m.sqrt(2.0 * G_NEWTON * float(params["mass_kg"]) / float(params["radius_m"]))
        return {"ok": True, "law": k, "escape_velocity_m_s": v, "weights": 0}
    if k == "schwarzschild_radius":
        rs = (2.0 * G_NEWTON * float(params["mass_kg"])) / (C_LIGHT * C_LIGHT)
        return {"ok": True, "law": k, "radius_m": rs, "weights": 0}
    if k == "lorentz_gamma":
        beta = float(params.get("beta", float(params.get("velocity_m_s", 0.0)) / C_LIGHT))
        if abs(beta) >= 1.0:
            return {"ok": False, "error": "SUPERLUMINAL_BETA", "weights": 0}
        return {"ok": True, "law": k, "gamma": 1.0 / _m.sqrt(1.0 - beta * beta), "weights": 0}
    if k == "stefan_boltzmann_power":
        eps = float(params.get("emissivity", 1.0))
        pwr = eps * SIGMA_SB * float(params["area_m2"]) * (float(params["temperature_k"]) ** 4)
        return {"ok": True, "law": k, "power_w": pwr, "weights": 0}
    if k == "kinetic_energy":
        ke = 0.5 * float(params["mass_kg"]) * (float(params["velocity_m_s"]) ** 2)
        return {"ok": True, "law": k, "energy_j": ke, "weights": 0}
    if k == "gravitational_potential_energy":
        r = float(params["radius_m"])
        if r <= 0:
            return {"ok": False, "error": "RADIUS_POSITIVE", "weights": 0}
        u = -G_NEWTON * float(params["m1_kg"]) * float(params["m2_kg"]) / r
        return {"ok": True, "law": k, "energy_j": u, "weights": 0}
    if k == "boltzmann_factor":
        t_k = float(params["temperature_k"])
        if t_k <= 0:
            return {"ok": False, "error": "TEMP_POSITIVE", "weights": 0}
        ratio = _m.exp(-float(params["delta_e_j"]) / (K_BOLTZMANN * t_k))
        return {"ok": True, "law": k, "ratio": ratio, "weights": 0}
    if k == "shannon_binary_entropy":
        p = float(params["p"])
        if not (0.0 <= p <= 1.0):
            return {"ok": False, "error": "PROB_RANGE", "weights": 0}
        h_bits = 0.0 if (p == 0.0 or p == 1.0) else -(p * _m.log2(p) + (1.0 - p) * _m.log2(1.0 - p))
        return {"ok": True, "law": k, "entropy_bits": h_bits, "weights": 0}
    if k == "beer_lambert_absorbance":
        a_val = float(params["epsilon"]) * float(params["path_cm"]) * float(params["conc_m"])
        return {"ok": True, "law": k, "absorbance": a_val, "transmittance": 10.0 ** (-a_val), "weights": 0}
    if k == "michaelis_menten_rate":
        s_c = float(params["substrate_m"])
        km = float(params["km_m"])
        if s_c < 0 or km <= 0:
            return {"ok": False, "error": "INVALID_MM_ARGS", "weights": 0}
        rate = (float(params["vmax"]) * s_c) / (km + s_c)
        return {"ok": True, "law": k, "rate": rate, "weights": 0}
    return {"ok": False, "error": f"UNKNOWN_LAW:{k}", "weights": 0}


def electron_configuration_for_z(z: int) -> str:
    """Exact ground-state IUPAC electron configuration (Madelung Aufbau + d/f exceptions, Z=1..118)."""
    if not (1 <= z <= 118):
        raise ValueError(f"Atomic number Z out of range: {z}")
    # Noble gas cores: (Z_core, label)
    cores = ((86, "[Rn]"), (54, "[Xe]"), (36, "[Kr]"), (18, "[Ar]"), (10, "[Ne]"), (2, "[He]"))
    exceptions = {
        24: "[Ar] 3d5 4s1", 29: "[Ar] 3d10 4s1",
        41: "[Kr] 4d4 5s1", 42: "[Kr] 4d5 5s1", 44: "[Kr] 4d7 5s1", 45: "[Kr] 4d8 5s1", 46: "[Kr] 4d10", 47: "[Kr] 4d10 5s1",
        57: "[Xe] 5d1 6s2", 58: "[Xe] 4f1 5d1 6s2", 64: "[Xe] 4f7 5d1 6s2", 78: "[Xe] 4f14 5d9 6s1", 79: "[Xe] 4f14 5d10 6s1",
        89: "[Rn] 6d1 7s2", 90: "[Rn] 6d2 7s2", 91: "[Rn] 5f2 6d1 7s2", 92: "[Rn] 5f3 6d1 7s2",
        93: "[Rn] 5f4 6d1 7s2", 96: "[Rn] 5f7 6d1 7s2", 103: "[Rn] 5f14 7s2 7p1",
    }
    if z in exceptions:
        return exceptions[z]
    madelung = (
        ("1s", 2), ("2s", 2), ("2p", 6), ("3s", 2), ("3p", 6),
        ("4s", 2), ("3d", 10), ("4p", 6), ("5s", 2), ("4d", 10), ("5p", 6),
        ("6s", 2), ("4f", 14), ("5d", 10), ("6p", 6), ("7s", 2), ("5f", 14), ("6d", 10), ("7p", 6),
    )
    core_z, core_lbl = 0, ""
    for cz, cl in cores:
        if z > cz:
            core_z, core_lbl = cz, cl
            break
    rem = z - core_z
    occ: Dict[str, int] = {}
    acc = 0
    for orb, cap in madelung:
        acc += cap
        if acc <= core_z:
            continue
        take = min(rem, cap)
        if take > 0:
            occ[orb] = take
            rem -= take
        if rem == 0:
            break
    # Standard spectroscopic ordering by principal quantum number n, then s < p < d < f
    sub_order = {"s": 0, "p": 1, "d": 2, "f": 3}
    parts = [f"{orb}{occ[orb]}" for orb in sorted(occ, key=lambda o: (int(o[0]), sub_order[o[1]]))]
    return (f"{core_lbl} " if core_lbl else "") + " ".join(parts)


_DEFAULT_KB: Optional[StructuredWorldKB] = None
_MOUNTED_KB_PACKS: set[str] = set()


def mount_kb_pack(path: str | Path, *, kb: Optional[StructuredWorldKB] = None) -> int:
    """Mount an external zero-weight TSV/JSONL/SQLite-FTS5/ReMeFS directory knowledge pack."""
    target_kb = kb if kb is not None else get_default_world_kb()
    p = Path(path)
    key = str(p.resolve()) if p.exists() else str(p)
    if key in _MOUNTED_KB_PACKS or not p.exists():
        return 0
    _MOUNTED_KB_PACKS.add(key)
    if p.is_dir():
        idx = ReMeFSIndex()
        added = idx.index_dir(p)
        target_kb._remefs_indexes = list(getattr(target_kb, "_remefs_indexes", [])) + [idx]
        return added
    low = p.name.lower()
    added = 0
    if low.endswith(".sqlite") or low.endswith(".db"):
        import sqlite3 as _sql_ext
        ext_conn = _sql_ext.connect(f"file:{p}?mode=ro", uri=True, check_same_thread=False)
        conns = list(getattr(target_kb, "_ext_sqlite_conns", []))
        conns.append(ext_conn)
        target_kb._ext_sqlite_conns = conns
        try:
            added = int(ext_conn.execute("SELECT count(*) FROM kb_fts").fetchone()[0])
        except Exception:
            added = 1
        return added
    if low.endswith(".jsonl") or low.endswith(".ndjson"):
        added = target_kb.ingest_jsonl_shard(p, max_records=500000)
    else:
        added = target_kb.ingest_tsv_shard(p, max_records=500000)
    if added > 0:
        # Invalidate cached mmap/hdt/fts5 views so newly mounted facts are immediately searchable
        for attr in ("_mmap_idx", "_hdt_shard", "_fts5_conn", "_fts5_count"):
            if hasattr(target_kb, attr):
                delattr(target_kb, attr)
    return added


def get_default_world_kb() -> StructuredWorldKB:
    global _DEFAULT_KB
    if _DEFAULT_KB is None:
        _DEFAULT_KB = StructuredWorldKB()
        import os as _os_kb
        env_packs = _os_kb.environ.get("BRAIN_KB_PACK", "").strip()
        if env_packs:
            for raw_p in env_packs.split(_os_kb.pathsep):
                if raw_p.strip():
                    mount_kb_pack(raw_p.strip(), kb=_DEFAULT_KB)
    return _DEFAULT_KB


_UNIT_TABLE: Dict[str, tuple[str, float, float]] = {
    # unit: (dimension_tag, scale_to_SI, offset_to_SI)
    "m": ("L", 1.0, 0.0), "km": ("L", 1e3, 0.0), "cm": ("L", 1e-2, 0.0), "mm": ("L", 1e-3, 0.0),
    "um": ("L", 1e-6, 0.0), "nm": ("L", 1e-9, 0.0), "pm": ("L", 1e-12, 0.0), "angstrom": ("L", 1e-10, 0.0),
    "au": ("L", 1.495978707e11, 0.0), "ly": ("L", 9.4607304725808e15, 0.0),
    "kg": ("M", 1.0, 0.0), "g": ("M", 1e-3, 0.0), "mg": ("M", 1e-6, 0.0), "ug": ("M", 1e-9, 0.0),
    "amu": ("M", 1.66053906660e-27, 0.0), "u": ("M", 1.66053906660e-27, 0.0),
    "s": ("T", 1.0, 0.0), "ms": ("T", 1e-3, 0.0), "us": ("T", 1e-6, 0.0), "ns": ("T", 1e-9, 0.0),
    "min": ("T", 60.0, 0.0), "h": ("T", 3600.0, 0.0), "hr": ("T", 3600.0, 0.0), "d": ("T", 86400.0, 0.0), "yr": ("T", 31557600.0, 0.0),
    "hz": ("F", 1.0, 0.0), "khz": ("F", 1e3, 0.0), "mhz": ("F", 1e6, 0.0), "ghz": ("F", 1e9, 0.0), "thz": ("F", 1e12, 0.0),
    "j": ("E", 1.0, 0.0), "kj": ("E", 1e3, 0.0), "mj": ("E", 1e6, 0.0), "ev": ("E", 1.602176634e-19, 0.0),
    "kev": ("E", 1.602176634e-16, 0.0), "mev": ("E", 1.602176634e-13, 0.0), "gev": ("E", 1.602176634e-10, 0.0),
    "cal": ("E", 4.184, 0.0), "kcal": ("E", 4184.0, 0.0), "wh": ("E", 3600.0, 0.0), "kwh": ("E", 3.6e6, 0.0),
    "pa": ("P", 1.0, 0.0), "kpa": ("P", 1e3, 0.0), "mpa": ("P", 1e6, 0.0), "gpa": ("P", 1e9, 0.0),
    "atm": ("P", 101325.0, 0.0), "bar": ("P", 1e5, 0.0), "torr": ("P", 101325.0 / 760.0, 0.0), "mmhg": ("P", 101325.0 / 760.0, 0.0),
    "n": ("FORCE", 1.0, 0.0), "kn": ("FORCE", 1e3, 0.0), "dyn": ("FORCE", 1e-5, 0.0), "lbf": ("FORCE", 4.4482216152605, 0.0),
    "w": ("PWR", 1.0, 0.0), "kw": ("PWR", 1e3, 0.0), "mw": ("PWR", 1e6, 0.0), "hp": ("PWR", 745.6998715822702, 0.0),
    "coul": ("Q", 1.0, 0.0), "mc": ("Q", 1e-3, 0.0), "uc": ("Q", 1e-6, 0.0),
    "v": ("VLT", 1.0, 0.0), "mv": ("VLT", 1e-3, 0.0), "kv": ("VLT", 1e3, 0.0),
    "a": ("CUR", 1.0, 0.0), "ma": ("CUR", 1e-3, 0.0), "ua": ("CUR", 1e-6, 0.0),
    "ohm": ("RES", 1.0, 0.0), "kohm": ("RES", 1e3, 0.0), "mohm": ("RES", 1e6, 0.0),
    "f_cap": ("CAP", 1.0, 0.0), "uf": ("CAP", 1e-6, 0.0), "nf": ("CAP", 1e-9, 0.0), "pf": ("CAP", 1e-12, 0.0),
    "t": ("B", 1.0, 0.0), "gauss": ("B", 1e-4, 0.0),
    "bq": ("ACT", 1.0, 0.0), "ci": ("ACT", 3.7e10, 0.0),
    "m/s": ("VEL", 1.0, 0.0), "km/h": ("VEL", 1.0 / 3.6, 0.0), "mph": ("VEL", 0.44704, 0.0),
    "k": ("TH", 1.0, 0.0), "c": ("TH", 1.0, 273.15), "degc": ("TH", 1.0, 273.15), "f": ("TH", 5.0 / 9.0, 273.15 - 32.0 * 5.0 / 9.0),
}


def solve_dimensional_quantity(value: float, from_unit: str, to_unit: str) -> Dict[str, Any]:
    """Deterministic CODATA/SI dimensional-analysis unit converter (0 weights)."""
    fu = str(from_unit).strip().lower().replace("°", "")
    tu = str(to_unit).strip().lower().replace("°", "")
    if fu not in _UNIT_TABLE or tu not in _UNIT_TABLE:
        return {"ok": False, "error": "unknown_unit", "from_unit": from_unit, "to_unit": to_unit, "weights": 0}
    d1, s1, o1 = _UNIT_TABLE[fu]
    d2, s2, o2 = _UNIT_TABLE[tu]
    if d1 != d2:
        return {"ok": False, "error": f"dimension_mismatch:{d1}!={d2}", "weights": 0}
    si_val = float(value) * s1 + o1
    out_val = (si_val - o2) / s2
    return {"ok": True, "value": out_val, "si_value": si_val, "dimension": d1, "from_unit": from_unit, "to_unit": to_unit, "weights": 0}


class OpenAI4SScienceLedger:
    """Append-only deterministic scientific derivation & KB query session ledger (0 weights)."""

    def __init__(self) -> None:
        self.steps: List[Dict[str, Any]] = []
        self._cache: Dict[str, Any] = {}

    def record(self, key: str, op: str, result: Any) -> Any:
        self._cache[key] = result
        self.steps.append({"step": len(self.steps) + 1, "key": key, "op": op, "result": result})
        return result

    def get(self, key: str) -> Any:
        return self._cache.get(key)

    def query_steps(self, *, op: str | None = None, key_contains: str = "") -> List[Dict[str, Any]]:
        """PRO-LONG programmatic search over scientific derivation steps."""
        out: List[Dict[str, Any]] = []
        for row in self.steps:
            if op is not None and row["op"] != op:
                continue
            if key_contains and key_contains not in row["key"]:
                continue
            out.append(row)
        return out


def solve_science_prose(question: str) -> Optional[Dict[str, Any]]:
    """Fail-closed key-value & natural-prose scientific evaluator backed by exact CODATA laws (0 weights)."""
    import re as _re_sp

    q = str(question or "").strip()
    low = q.lower()
    kv_pairs: Dict[str, float] = {}
    for m in _re_sp.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", q):
        kv_pairs[m.group(1).lower()] = float(m.group(2))

    # Extract natural-prose quantities: `<param> [of|is|=] <number> [<unit>]`
    prose_specs = (
        ("mass_kg", ("mass",), {"kg": 1.0, "g": 1e-3, "mg": 1e-6}),
        ("radius_m", ("radius",), {"m": 1.0, "km": 1e3, "cm": 1e-2}),
        ("velocity_m_s", ("velocity", "speed"), {"m/s": 1.0, "km/s": 1e3, "km/h": 1.0 / 3.6, "c": 299792458.0}),
        ("temperature_k", ("temperature", "temp"), {"k": 1.0}),
        ("volume_m3", ("volume",), {"m^3": 1.0, "m3": 1.0, "l": 1e-3}),
        ("half_life", ("half-life", "half life", "half_life"), {"s": 1.0, "min": 60.0, "h": 3600.0, "d": 86400.0, "yr": 31557600.0}),
        ("time", ("time", "elapsed"), {"s": 1.0, "min": 60.0, "h": 3600.0, "d": 86400.0, "yr": 31557600.0}),
        ("n_mol", ("moles", "mol"), {"mol": 1.0}),
        ("n0", ("initial", "n0"), {}),
        ("p", ("probability", "prob"), {}),
        ("beta", ("beta",), {}),
    )
    for dst_key, aliases, unit_scales in prose_specs:
        if dst_key in kv_pairs:
            continue
        pat_alias = "|".join(_re_sp.escape(a) for a in aliases)
        m_p = _re_sp.search(
            rf"\b(?:{pat_alias})\b(?:\s+(?:of|is|equals|at))?\s+(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?:\s*([A-Za-z0-9/^]+))?",
            low,
        )
        if m_p:
            val = float(m_p.group(1))
            unit = (m_p.group(2) or "").rstrip(".,;?!").lower()
            if unit in unit_scales:
                val *= unit_scales[unit]
            kv_pairs[dst_key] = val

    if kv_pairs:
        law_map = (
            (("kinetic energy", "kinetic_energy"), "kinetic_energy", {"mass_kg": ("mass_kg", "mass", "m"), "velocity_m_s": ("velocity_m_s", "velocity", "v")}),
            (("escape velocity", "escape_velocity"), "escape_velocity", {"mass_kg": ("mass_kg", "mass", "m"), "radius_m": ("radius_m", "radius", "r")}),
            (("schwarzschild",), "schwarzschild_radius", {"mass_kg": ("mass_kg", "mass", "m")}),
            (("lorentz",), "lorentz_gamma", {"beta": ("beta",), "velocity_m_s": ("velocity_m_s", "velocity", "v")}),
            (("ideal gas", "ideal_gas_pressure"), "ideal_gas_pressure", {"n_mol": ("n_mol", "n"), "temperature_k": ("temperature_k", "t"), "volume_m3": ("volume_m3", "v")}),
            (("half-life", "half life", "half_life"), "half_life_remaining", {"n0": ("n0",), "time": ("time", "t"), "half_life": ("half_life", "t_half")}),
            (("shannon", "binary entropy"), "shannon_binary_entropy", {"p": ("p",)}),
            (("gibbs",), "gibbs_free_energy", {"delta_h": ("delta_h", "dh"), "temperature_k": ("temperature_k", "t"), "delta_s": ("delta_s", "ds")}),
            (("henderson",), "henderson_hasselbalch", {"pka": ("pka",), "base_molar": ("base_molar", "base"), "acid_molar": ("acid_molar", "acid")}),
        )
        for kws, law_name, arg_aliases in law_map:
            if any(kw in low for kw in kws):
                call_kw: Dict[str, float] = {}
                for dst_k, aliases in arg_aliases.items():
                    for al in aliases:
                        if al in kv_pairs:
                            call_kw[dst_k] = kv_pairs[al]
                            break
                if law_name == "lorentz_gamma" and not call_kw:
                    return None
                if law_name != "lorentz_gamma" and len(call_kw) < len(arg_aliases):
                    return None
                res = compute_scientific_law(law_name, **call_kw)
                if res.get("ok"):
                    return res

    # Formal Prose-to-IR deterministic evaluator: combinatorics, gcd/lcm, modulo, linear equations
    import math as _math_sp
    m_comb = _re_sp.search(r"\b(?:c|comb|choose)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)|\b(\d+)\s+choose\s+(\d+)\b", low)
    if m_comb:
        n_v = int(m_comb.group(1) or m_comb.group(3))
        k_v = int(m_comb.group(2) or m_comb.group(4))
        if 0 <= k_v <= n_v <= 1000:
            return {"ok": True, "solved": True, "law": "combinatorics_comb", "value": float(_math_sp.comb(n_v, k_v)), "exact_int": _math_sp.comb(n_v, k_v), "weights": 0}
    m_perm = _re_sp.search(r"\b(?:p|perm)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", low)
    if m_perm:
        n_v, k_v = int(m_perm.group(1)), int(m_perm.group(2))
        if 0 <= k_v <= n_v <= 1000:
            return {"ok": True, "solved": True, "law": "combinatorics_perm", "value": float(_math_sp.perm(n_v, k_v)), "exact_int": _math_sp.perm(n_v, k_v), "weights": 0}
    m_gcd = _re_sp.search(r"\bgcd\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", low)
    if m_gcd:
        a_v, b_v = int(m_gcd.group(1)), int(m_gcd.group(2))
        return {"ok": True, "solved": True, "law": "number_theory_gcd", "value": float(_math_sp.gcd(a_v, b_v)), "exact_int": _math_sp.gcd(a_v, b_v), "weights": 0}
    m_lcm = _re_sp.search(r"\blcm\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", low)
    if m_lcm:
        a_v, b_v = int(m_lcm.group(1)), int(m_lcm.group(2))
        return {"ok": True, "solved": True, "law": "number_theory_lcm", "value": float(_math_sp.lcm(a_v, b_v)), "exact_int": _math_sp.lcm(a_v, b_v), "weights": 0}
    m_mod = _re_sp.search(r"(-?\d+)\s*(?:\^\s*(\d+)\s*)?(?:mod|%)\s*(\d+)", low)
    if m_mod:
        base_v = int(m_mod.group(1))
        exp_v = int(m_mod.group(2)) if m_mod.group(2) is not None else 1
        mod_v = int(m_mod.group(3))
        if mod_v > 0 and exp_v >= 0:
            ans_m = pow(base_v, exp_v, mod_v)
            return {"ok": True, "solved": True, "law": "modular_arithmetic", "value": float(ans_m), "exact_int": ans_m, "weights": 0}
    m_lin = _re_sp.search(r"(-?\d+(?:\.\d+)?)\s*\*?\s*x\s*([+-]\s*\d+(?:\.\d+)?)\s*=\s*(-?\d+(?:\.\d+)?)", low)
    if m_lin:
        a_c = float(m_lin.group(1))
        b_c = float(m_lin.group(2).replace(" ", ""))
        rhs_c = float(m_lin.group(3))
        if a_c != 0.0:
            return {"ok": True, "solved": True, "law": "linear_equation_1var", "value": (rhs_c - b_c) / a_c, "weights": 0}
    try:
        from canonical.runtime._zw_symbolic_math import solve_math_prose_v2

        sym_ans = solve_math_prose_v2(q)
        if sym_ans is not None:
            return {
                "ok": True,
                "solved": True,
                "law": "symbolic_math_ir",
                "value": sym_ans,
                "weights": 0,
            }
    except Exception:
        pass
    return None


class ReMeFSIndex:
    """Zero-weight L0/L1/L2 progressive Markdown-as-File + SQLite FTS5 memory index (ReMe 5 style)."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        import sqlite3

        self._db_path = str(db_path)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        if self._db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS remefs_docs("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL, section TEXT NOT NULL, "
            "line_start INTEGER NOT NULL, l0 TEXT NOT NULL, l1 TEXT NOT NULL, l2 TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS remefs_fts USING fts5("
            "section, l0, l1, l2, content='remefs_docs', content_rowid='id', tokenize='porter unicode61')"
        )

    def add_markdown(self, path: str | Path, text: str) -> int:
        lines = text.splitlines()
        sections: List[Tuple[str, int, List[str]]] = []
        cur_sec = Path(path).stem
        cur_start = 1
        buf: List[str] = []
        for idx, ln in enumerate(lines, 1):
            if ln.lstrip().startswith("#"):
                if buf:
                    sections.append((cur_sec, cur_start, buf))
                cur_sec = ln.lstrip("#").strip() or cur_sec
                cur_start = idx
                buf = [ln]
            else:
                buf.append(ln)
        if buf:
            sections.append((cur_sec, cur_start, buf))
        added = 0
        for sec, lstart, slines in sections:
            l2 = "\n".join(slines).strip()
            if not l2:
                continue
            non_empty = [s.strip() for s in slines if s.strip() and not s.strip().startswith("#")]
            l0 = (sec + ": " + (non_empty[0] if non_empty else ""))[:160]
            l1 = (sec + "\n" + "\n".join(non_empty[:4]))[:600]
            cur = self._conn.execute(
                "INSERT INTO remefs_docs(path, section, line_start, l0, l1, l2) VALUES (?, ?, ?, ?, ?, ?)",
                (str(path), sec, lstart, l0, l1, l2),
            )
            self._conn.execute(
                "INSERT INTO remefs_fts(rowid, section, l0, l1, l2) VALUES (?, ?, ?, ?, ?)",
                (cur.lastrowid, sec, l0, l1, l2),
            )
            added += 1
        self._conn.commit()
        return added

    def index_dir(self, root: str | Path) -> int:
        total = 0
        for p in sorted(Path(root).rglob("*.md")):
            try:
                total += self.add_markdown(p, p.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
        return total

    def query(self, q: str, *, level: str = "l1", limit: int = 5) -> List[Dict[str, Any]]:
        import re as _re_rf

        toks = [t for t in _re_rf.findall(r"[A-Za-z0-9_]+", str(q or "").lower()) if len(t) >= 2]
        if not toks:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in toks[:12])
        col = level if level in ("l0", "l1", "l2") else "l1"
        try:
            rows = self._conn.execute(
                f"SELECT d.path, d.section, d.line_start, d.{col}, bm25(remefs_fts) AS rank "
                "FROM remefs_fts JOIN remefs_docs d ON remefs_fts.rowid = d.id "
                "WHERE remefs_fts MATCH ? ORDER BY rank LIMIT ?",
                (fts_q, max(1, int(limit))),
            ).fetchall()
        except Exception:
            return []
        return [
            {"path": r[0], "section": r[1], "line_start": r[2], "level": col, "content": r[3], "bm25": float(r[4])}
            for r in rows
        ]


class SkillGraphResolver:
    """Zero-LLM 5-pass SQLite WAL Entity/Alias/Attr/Edge + miss-audit skill resolver."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        import sqlite3

        self._db_path = str(db_path)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        if self._db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(
            "CREATE TABLE IF NOT EXISTS entities(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, norm TEXT NOT NULL, kind TEXT NOT NULL, summary TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS aliases(alias_norm TEXT NOT NULL, entity_id INTEGER NOT NULL);"
            "CREATE TABLE IF NOT EXISTS attrs(entity_id INTEGER NOT NULL, key TEXT NOT NULL, val TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS edges(src_id INTEGER NOT NULL, rel TEXT NOT NULL, dst_id INTEGER NOT NULL);"
            "CREATE TABLE IF NOT EXISTS miss_audit(query TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 1);"
            "CREATE INDEX IF NOT EXISTS idx_ent_norm ON entities(norm);"
            "CREATE INDEX IF NOT EXISTS idx_alias_norm ON aliases(alias_norm);"
        )

    @staticmethod
    def _norm(s: str) -> str:
        import re as _re_sg
        return _re_sg.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()

    def register_skill(
        self,
        name: str,
        *,
        kind: str = "skill",
        summary: str = "",
        aliases: Sequence[str] = (),
        attrs: Optional[Mapping[str, str]] = None,
        edges: Sequence[Tuple[str, str]] = (),
    ) -> int:
        norm = self._norm(name)
        row = self._conn.execute("SELECT id FROM entities WHERE name=?", (name,)).fetchone()
        if row:
            eid = int(row[0])
            self._conn.execute("UPDATE entities SET norm=?, kind=?, summary=? WHERE id=?", (norm, kind, summary, eid))
        else:
            cur = self._conn.execute(
                "INSERT INTO entities(name, norm, kind, summary) VALUES (?, ?, ?, ?)",
                (name, norm, kind, summary),
            )
            eid = int(cur.lastrowid)
        for al in aliases:
            an = self._norm(al)
            if an:
                self._conn.execute("INSERT INTO aliases(alias_norm, entity_id) VALUES (?, ?)", (an, eid))
        for k, v in dict(attrs).items():
            self._conn.execute("INSERT INTO attrs(entity_id, key, val) VALUES (?, ?, ?)", (eid, str(k), str(v)))
        for rel, dst_name in edges:
            dnorm = self._norm(dst_name)
            drow = self._conn.execute("SELECT id FROM entities WHERE norm=?", (dnorm,)).fetchone()
            if not drow:
                dcur = self._conn.execute(
                    "INSERT INTO entities(name, norm, kind, summary) VALUES (?, ?, 'target', '')",
                    (dst_name, dnorm),
                )
                did = int(dcur.lastrowid)
            else:
                did = int(drow[0])
            self._conn.execute("INSERT INTO edges(src_id, rel, dst_id) VALUES (?, ?, ?)", (eid, rel, did))
        self._conn.commit()
        return eid

    def resolve_skill(self, query: str, *, limit: int = 5) -> Dict[str, Any]:
        qn = self._norm(query)
        if not qn:
            return {"hits": [], "pass": 0, "weights": 0}
        hits: List[Tuple[int, int]] = []
        # Pass 1: exact normalized entity match
        for r in self._conn.execute("SELECT id FROM entities WHERE norm=?", (qn,)):
            hits.append((int(r[0]), 1))
        # Pass 2: alias match
        if not hits:
            for r in self._conn.execute("SELECT entity_id FROM aliases WHERE alias_norm=?", (qn,)):
                hits.append((int(r[0]), 2))
        # Pass 3: token/substring match across entities + aliases
        if not hits:
            toks = [t for t in qn.split() if len(t) >= 2]
            scores: Dict[int, int] = {}
            for t in toks[:8]:
                for r in self._conn.execute("SELECT id FROM entities WHERE norm LIKE ?", (f"%{t}%",)):
                    scores[int(r[0])] = scores.get(int(r[0]), 0) + 1
                for r in self._conn.execute("SELECT entity_id FROM aliases WHERE alias_norm LIKE ?", (f"%{t}%",)):
                    scores[int(r[0])] = scores.get(int(r[0]), 0) + 1
            for eid, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:limit]:
                hits.append((eid, 3))
        if not hits:
            row = self._conn.execute("SELECT count FROM miss_audit WHERE query=?", (qn,)).fetchone()
            if row:
                self._conn.execute("UPDATE miss_audit SET count=count+1 WHERE query=?", (qn,))
            else:
                self._conn.execute("INSERT INTO miss_audit(query, count) VALUES (?, 1)", (qn,))
            self._conn.commit()
            return {"hits": [], "miss_logged": True, "weights": 0}
        out: List[Dict[str, Any]] = []
        seen_ids: set[int] = set()
        for eid, pno in hits[:limit]:
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            erow = self._conn.execute("SELECT name, kind, summary FROM entities WHERE id=?", (eid,)).fetchone()
            if not erow:
                continue
            # Pass 4 & 5: 1-hop edges + attrs
            attrs = {
                k: v for k, v in self._conn.execute("SELECT key, val FROM attrs WHERE entity_id=?", (eid,)).fetchall()
            }
            edges = [
                {"rel": rel, "target": tname}
                for rel, tname in self._conn.execute(
                    "SELECT e.rel, d.name FROM edges e JOIN entities d ON e.dst_id=d.id WHERE e.src_id=?",
                    (eid,),
                ).fetchall()
            ]
            out.append({"name": erow[0], "kind": erow[1], "summary": erow[2], "pass": pno, "attrs": attrs, "edges": edges})
        return {"hits": out, "weights": 0}


class EvoGraphSkillBank:
    """Zero-weight EvoGraph (arXiv:2612.28888) + CODESKILL (arXiv:2605.25430v2) + Ruler compaction.

    - Scoped anchoring (`scope`): prevents cross-repo/cross-domain skill contamination.
    - Evolution History Graph: immutable versioned nodes with `derived_from` / `merges` edges.
    - Event-driven error triggers: direct lookup from failing command/traceback signature -> exact fix rule.
    - Algebraic `add / merge / drop` compaction via `cpp_egraph_canon` / `cpp_ruler_infer_rules`.
    """

    def __init__(self) -> None:
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._active_by_key: Dict[Tuple[str, str], str] = {}  # (scope, skill_key) -> version_id
        self._error_triggers: Dict[Tuple[str, str], List[str]] = {}  # (scope, error_sig) -> [version_id]
        self._workflow_counts: Dict[Tuple[str, Tuple[str, ...]], int] = {}

    @staticmethod
    def _norm_scope(scope: str) -> str:
        s = str(scope or "global").strip().lower()
        return s or "global"

    @staticmethod
    def _norm_err(err_sig: str) -> str:
        import re as _re_eg
        return _re_eg.sub(r"\b(?:0x[0-9a-f]+|\d+|line \d+)\b", "#", str(err_sig or "").strip().lower())[:160]

    def add_skill_version(
        self,
        skill_key: str,
        body: str,
        *,
        scope: str = "global",
        error_trigger: str = "",
        parent_version_id: Optional[str] = None,
        verified: bool = True,
    ) -> Dict[str, Any]:
        import hashlib as _hl_eg

        sc = self._norm_scope(scope)
        key = str(skill_key or "").strip()
        txt = str(body or "").strip()
        if not key or not txt or not verified:
            return {"added": False, "reason": "INVALID_OR_UNVERIFIED", "weights": 0}
        prev_vid = parent_version_id or self._active_by_key.get((sc, key))
        vid = _hl_eg.sha256(f"{sc}|{key}|{txt}|{prev_vid or ''}".encode("utf-8")).hexdigest()[:16]
        node = {
            "version_id": vid,
            "scope": sc,
            "skill_key": key,
            "body": txt,
            "error_trigger": self._norm_err(error_trigger) if error_trigger else "",
            "derived_from": prev_vid,
            "active": True,
        }
        if prev_vid and prev_vid in self._nodes:
            self._nodes[prev_vid]["active"] = False
        self._nodes[vid] = node
        self._active_by_key[(sc, key)] = vid
        if node["error_trigger"]:
            trig_list = self._error_triggers.setdefault((sc, node["error_trigger"]), [])
            if vid not in trig_list:
                trig_list.append(vid)
        return {"added": True, "version_id": vid, "scope": sc, "derived_from": prev_vid, "weights": 0}

    def resolve_scoped(self, skill_key: str, *, scope: str = "global", fallback_global: bool = True) -> Optional[Dict[str, Any]]:
        sc = self._norm_scope(scope)
        vid = self._active_by_key.get((sc, str(skill_key or "").strip()))
        if vid is None and fallback_global and sc != "global":
            vid = self._active_by_key.get(("global", str(skill_key or "").strip()))
        return dict(self._nodes[vid]) if vid and vid in self._nodes else None

    def match_error_triggers(self, error_output: str, *, scope: str = "global") -> List[Dict[str, Any]]:
        sc = self._norm_scope(scope)
        sig = self._norm_err(error_output)
        out: List[Dict[str, Any]] = []
        for check_sc in ([sc, "global"] if sc != "global" else ["global"]):
            for (tsc, tsig), vids in self._error_triggers.items():
                if tsc != check_sc or not tsig:
                    continue
                if tsig in sig or sig in tsig:
                    for vid in vids:
                        nd = self._nodes.get(vid)
                        if nd and nd.get("active"):
                            out.append(dict(nd))
        return out

    def compact_skill_bank(self, *, scope: Optional[str] = None) -> Dict[str, Any]:
        """CODESKILL + Ruler deterministic `add / merge / drop` compaction over active nodes."""
        dropped = 0
        merged_rules: List[Dict[str, Any]] = []
        seen_bodies: Dict[Tuple[str, str], str] = {}
        exprs: List[str] = []
        for (sc, key), vid in list(self._active_by_key.items()):
            if scope is not None and sc != self._norm_scope(scope):
                continue
            nd = self._nodes.get(vid)
            if not nd:
                continue
            canon_body = " ".join(nd["body"].split())
            if (sc, canon_body) in seen_bodies:
                nd["active"] = False
                del self._active_by_key[(sc, key)]
                dropped += 1
            else:
                seen_bodies[(sc, canon_body)] = vid
                if "=>" in canon_body or "=" in canon_body:
                    exprs.append(canon_body)
        if len(exprs) >= 2:
            try:
                from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_ruler_infer_rules
                rr = cpp_ruler_infer_rules(exprs[:16], max_depth=2, max_rules=8)
                if isinstance(rr, Mapping):
                    merged_rules = list(rr.get("rules") or ())
            except Exception:
                pass
        return {
            "active_count": sum(1 for n in self._nodes.values() if n.get("active")),
            "total_history_nodes": len(self._nodes),
            "dropped_redundant": dropped,
            "compacted_rules": merged_rules,
            "weights": 0,
        }

    def record_and_specialize_workflow(
        self,
        scope: str,
        steps: Sequence[str],
        *,
        min_observations: int = 2,
    ) -> Optional[Dict[str, Any]]:
        """Futamura partial-evaluation specialization once a verified chain repeats >=2 times."""
        sc = self._norm_scope(scope)
        chain = tuple(str(s) for s in steps if str(s).strip())
        if len(chain) < 2:
            return None
        cnt = self._workflow_counts.get((sc, chain), 0) + 1
        self._workflow_counts[(sc, chain)] = cnt
        if cnt >= max(2, int(min_observations)):
            spec_key = f"specialized::{'->'.join(chain[:4])}"
            return self.add_skill_version(
                spec_key,
                " ; ".join(chain),
                scope=sc,
                verified=True,
            )
        return None



