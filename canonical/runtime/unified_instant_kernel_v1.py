#!/usr/bin/env python3
"""Small deterministic hot path for local observation, synthesis, verification, and memory.

This module is intentionally a composition boundary rather than another agent
loop.  It has four load-bearing parts:

* `TomographyAndJITCompiler` observes a workspace and compiles relational
  specifications into a safe executable micro-simulator.
* `BidirectionalObsEGraphSynthesizer` groups programs by observed behaviour and
  retains invertible witnesses only when both directions check.
* `CoWZygoteDifferentialVerifier` sends boundary probes through the existing
  copy-on-write verifier rather than repeatedly starting subprocesses.
* `DBSPCompoundingMemoryBus` materialises first-order rules in the existing
  provenance memory so retraction has an inspectable explanation.

The kernel contains no model client, network operation, repository-specific
repair rule, or task-name lookup table.  Inputs are programs, relation facts,
transition systems, or grids; their structure selects a general primitive.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, Sequence

from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
from canonical.swe_kernel.concept_library_v1 import UnsafeOrUnsupportedAST, eval_pure_ast_expr
from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import EGraph, ENode
from canonical.swe_kernel.meme_protocol_memory_v1 import (
    ABSENCE_SUPPORT_INVALIDATED,
    DependencyMemory,
    Rule,
)
from canonical.swe_kernel.speculative_cow_petri_agent_v1 import (
    CrossModalPetriPlanner,
    PetriTransition,
)

SCHEMA = "PROJECT_BRAIN_UNIFIED_INSTANT_KERNEL_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
MAX_SOURCE_BYTES = 1_000_000
MAX_RELATIONS = 4096
MAX_PETRI_TRANSITIONS = 4096

Triple = tuple[str, str, str]


class KernelInputError(ValueError):
    """Input violates a bounded, inspectable kernel protocol."""


def _as_text(value: Any, name: str, *, limit: int = 100_000) -> str:
    if not isinstance(value, str):
        raise KernelInputError(f"{name}_MUST_BE_STRING")
    if len(value) > limit:
        raise KernelInputError(f"{name}_TOO_LONG")
    return value


def _as_triple(raw: Any, name: str) -> Triple:
    if not isinstance(raw, (list, tuple)) or len(raw) != 3:
        raise KernelInputError(f"{name}_MUST_BE_THREE_TERMS")
    terms = tuple(_as_text(v, name + "_TERM", limit=512) for v in raw)
    return terms  # type: ignore[return-value]


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SourceObservation:
    path: str
    sha256: str
    function_names: tuple[str, ...]
    class_names: tuple[str, ...]
    imports: tuple[str, ...]
    assigned_names: tuple[str, ...]
    loaded_names: tuple[str, ...]
    calls: tuple[str, ...]
    ast_nodes: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "sha256": self.sha256,
            "function_names": list(self.function_names),
            "class_names": list(self.class_names),
            "imports": list(self.imports),
            "assigned_names": list(self.assigned_names),
            "loaded_names": list(self.loaded_names),
            "calls": list(self.calls),
            "ast_nodes": self.ast_nodes,
        }


def _called_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts: list[str] = []
        cur: ast.AST = node
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
            return ".".join(reversed(parts))
    return None


def _source_observation(path: str, source: str) -> SourceObservation:
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        raise KernelInputError(f"SOURCE_SYNTAX_ERROR:{path}:{exc.lineno}") from exc
    fn_names: list[str] = []
    class_names: list[str] = []
    imports: list[str] = []
    assigned: set[str] = set()
    loaded: set[str] = set()
    calls: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_names.append(node.name)
        elif isinstance(node, ast.ClassDef):
            class_names.append(node.name)
        elif isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append("." * node.level + (node.module or ""))
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                assigned.add(node.id)
            elif isinstance(node.ctx, ast.Load):
                loaded.add(node.id)
        elif isinstance(node, ast.Call):
            name = _called_name(node.func)
            if name:
                calls.add(name)
    return SourceObservation(
        path=path,
        sha256=_sha_text(source),
        function_names=tuple(sorted(fn_names)),
        class_names=tuple(sorted(class_names)),
        imports=tuple(sorted(set(imports))),
        assigned_names=tuple(sorted(assigned)),
        loaded_names=tuple(sorted(loaded)),
        calls=tuple(sorted(calls)),
        ast_nodes=sum(1 for _ in ast.walk(tree)),
    )


def _normalized_ast_shape(node: ast.AST) -> tuple[Any, ...]:
    """A name- and literal-independent AST shape for cross-file macro mining."""
    if isinstance(node, ast.Name):
        return ("Name",)
    if isinstance(node, ast.Constant):
        return ("Constant", type(node.value).__name__)
    children = tuple(_normalized_ast_shape(child) for child in ast.iter_child_nodes(node)
                     if not isinstance(child, ast.expr_context))
    return (type(node).__name__,) + children


def _estitch_macro_candidates(sources: Mapping[str, str]) -> list[dict[str, Any]]:
    """Find repeated structural subtrees without using repository or task vocabulary."""
    occurrences: dict[tuple[Any, ...], list[tuple[str, int, int]]] = defaultdict(list)
    for path, source in sorted(sources.items()):
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            size = sum(1 for _ in ast.walk(node))
            if size < 4 or size > 96:
                continue
            shape = _normalized_ast_shape(node)
            occurrences[shape].append((path, int(getattr(node, "lineno", 0)), size))
    macros: list[dict[str, Any]] = []
    for shape, uses in occurrences.items():
        files = {path for path, _, _ in uses}
        if len(uses) < 2 or len(files) < 2:
            continue
        average_size = sum(size for _, _, size in uses) // len(uses)
        macros.append({
            "macro_id": "shape_" + _sha_text(repr(shape))[:16],
            "shape_root": shape[0],
            "occurrences": len(uses),
            "files": sorted(files),
            "mean_ast_nodes": average_size,
            "estimated_node_reduction": (len(uses) - 1) * max(0, average_size - 1),
        })
    return sorted(macros, key=lambda row: (-row["estimated_node_reduction"], row["macro_id"]))[:64]


class TomographyAndJITCompiler:
    """Bounded workspace observation plus data-driven relation compilation."""

    def workspace_tomography(
        self,
        sources: Mapping[str, str],
        *,
        focus_names: Sequence[str] = (),
    ) -> dict[str, Any]:
        if not isinstance(sources, Mapping) or not sources:
            raise KernelInputError("SOURCES_MUST_BE_NONEMPTY_MAPPING")
        if len(sources) > 512:
            raise KernelInputError("TOO_MANY_SOURCES")
        observations: list[SourceObservation] = []
        validated_sources: dict[str, str] = {}
        for raw_path, raw_source in sorted(sources.items(), key=lambda item: str(item[0])):
            path = _as_text(raw_path, "SOURCE_PATH", limit=4096)
            source = _as_text(raw_source, "SOURCE", limit=MAX_SOURCE_BYTES)
            validated_sources[path] = source
            observations.append(_source_observation(path, source))

        providers: dict[str, set[str]] = defaultdict(set)
        for observed in observations:
            for name in observed.function_names + observed.class_names + observed.assigned_names:
                providers[name].add(observed.path)

        edges: set[tuple[str, str, str]] = set()
        for observed in observations:
            for name in observed.loaded_names:
                for producer in providers.get(name, set()):
                    if producer != observed.path:
                        edges.add((observed.path, producer, name))
            for target in observed.calls:
                root = target.split(".", 1)[0]
                for producer in providers.get(root, set()):
                    if producer != observed.path:
                        edges.add((observed.path, producer, target))

        focus = {_as_text(name, "FOCUS_NAME", limit=512) for name in focus_names}
        neighbors = {
            path: sorted({dst for src, dst, label in edges if src == path and (not focus or label.split(".", 1)[0] in focus)})
            for path in sorted(observed.path for observed in observations)
        }
        digest_source = json.dumps(
            {o.path: o.as_dict() for o in observations}, sort_keys=True, separators=(",", ":")
        )
        return {
            "schema": SCHEMA,
            "operation": "WORKSPACE_TOMOGRAPHY",
            "files": [o.as_dict() for o in observations],
            "dependency_edges": [list(edge) for edge in sorted(edges)],
            "def_use_neighbors": neighbors,
            "estitch_macro_candidates": _estitch_macro_candidates(validated_sources),
            "source_digest_sha256": _sha_text(digest_source),
            "model_calls": 0,
        }

    def observe_directory(
        self,
        root: str | pathlib.Path,
        *,
        relative_paths: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        base = pathlib.Path(root).resolve()
        candidates = [base / p for p in relative_paths] if relative_paths else sorted(base.rglob("*.py"))
        sources: dict[str, str] = {}
        for path in candidates:
            try:
                resolved = path.resolve()
                if not resolved.is_file() or not resolved.is_relative_to(base):
                    continue
                if resolved.stat().st_size > MAX_SOURCE_BYTES:
                    continue
                sources[resolved.relative_to(base).as_posix()] = resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        if not sources:
            raise KernelInputError("NO_READABLE_PYTHON_SOURCES")
        return self.workspace_tomography(sources)

    def compile_relations(
        self,
        facts: Iterable[Any],
        rules: Iterable[Mapping[str, Any]],
    ) -> "RelationMicroSimulator":
        memory = DependencyMemory()
        materialized_facts = [_as_triple(raw, f"FACT_{index}") for index, raw in enumerate(facts)]
        if len(materialized_facts) > MAX_RELATIONS:
            raise KernelInputError("RELATION_LIMIT_EXCEEDED")
        for triple in materialized_facts:
            memory.assert_premise(*triple)

        parsed_rules: list[tuple[str, Triple, list[Triple]]] = []
        for index, raw_rule in enumerate(rules):
            if not isinstance(raw_rule, Mapping):
                raise KernelInputError(f"RULE_{index}_MUST_BE_MAPPING")
            rule_id = _as_text(raw_rule.get("id", f"rule_{index}"), f"RULE_{index}_ID", limit=512)
            head = _as_triple(raw_rule.get("head"), f"RULE_{index}_HEAD")
            raw_body = raw_rule.get("body")
            if not isinstance(raw_body, (list, tuple)) or not raw_body:
                raise KernelInputError(f"RULE_{index}_BODY_MUST_BE_NONEMPTY_LIST")
            body = [_as_triple(atom, f"RULE_{index}_BODY") for atom in raw_body]
            parsed_rules.append((rule_id, head, body))

        def _is_var(term: str) -> bool:
            return len(term) >= 2 and term.startswith("?")

        def _unify(pattern: Triple, fact: Triple, env: dict[str, str]) -> dict[str, str] | None:
            nxt = dict(env)
            for p_term, f_term in zip(pattern, fact):
                if _is_var(p_term):
                    bound = nxt.get(p_term)
                    if bound is not None and bound != f_term:
                        return None
                    nxt[p_term] = f_term
                elif p_term != f_term:
                    return None
            return nxt

        def _ground_atom(atom: Triple, env: Mapping[str, str]) -> Triple:
            return tuple(env.get(t, t) if _is_var(t) else t for t in atom)  # type: ignore[return-value]

        known_facts: list[Triple] = list(dict.fromkeys(materialized_facts))
        seen_facts: set[Triple] = set(known_facts)
        instantiated_ids: set[str] = set()
        for _round in range(8):
            added_any = False
            for rule_id, head, body in parsed_rules:
                if not any(_is_var(t) for atom in (head, *body) for t in atom):
                    if rule_id not in instantiated_ids:
                        memory.add_rule(rule_id, head, body)
                        instantiated_ids.add(rule_id)
                    continue
                envs: list[dict[str, str]] = [{}]
                for pat in body:
                    next_envs: list[dict[str, str]] = []
                    for env in envs:
                        for fact in known_facts:
                            unified = _unify(pat, fact, env)
                            if unified is not None:
                                next_envs.append(unified)
                    envs = next_envs
                    if not envs:
                        break
                for idx, env in enumerate(envs):
                    g_head = _ground_atom(head, env)
                    g_body = [_ground_atom(pat, env) for pat in body]
                    if any(_is_var(t) for t in g_head):
                        continue
                    g_id = f"{rule_id}__{_sha_text(repr((g_head, g_body)))[:12]}_{idx}"
                    if g_id not in instantiated_ids:
                        memory.add_rule(g_id, g_head, g_body)
                        instantiated_ids.add(g_id)
                    if g_head not in seen_facts:
                        seen_facts.add(g_head)
                        known_facts.append(g_head)
                        added_any = True
            if not added_any:
                break
        return RelationMicroSimulator(memory)


class RelationMicroSimulator:
    """Executable first-order specification backed by provenance-aware DBSP memory."""

    def __init__(self, memory: DependencyMemory) -> None:
        self.memory = memory

    def ask(self, subject: str, relation: str) -> dict[str, Any]:
        return self.memory.query(_as_text(subject, "SUBJECT"), _as_text(relation, "RELATION"))

    def remove(self, subject: str, relation: str, obj: str) -> dict[str, Any]:
        return self.memory.retract(
            _as_text(subject, "SUBJECT"), _as_text(relation, "RELATION"), _as_text(obj, "OBJECT")
        )

    def snapshot(self) -> dict[str, Any]:
        return self.memory.snapshot()


class BidirectionalObsEGraphSynthesizer:
    """Observational e-classes and checked finite witness inversion."""

    @staticmethod
    def _expression_signature(expression: str, probes: Sequence[Mapping[str, Any]]) -> tuple[str, ...] | None:
        try:
            parsed = ast.parse(expression, mode="eval")
        except SyntaxError:
            return None
        outcomes: list[str] = []
        for env in probes:
            try:
                value = eval_pure_ast_expr(parsed, env)
                outcomes.append("V:" + repr(value))
            except (UnsafeOrUnsupportedAST, ArithmeticError, TypeError, ValueError) as exc:
                outcomes.append("E:" + type(exc).__name__)
        return tuple(outcomes)

    def observational_eclasses(
        self,
        expressions: Sequence[str],
        probes: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        if not expressions or not probes:
            raise KernelInputError("EXPRESSIONS_AND_PROBES_REQUIRED")
        if len(expressions) > 256 or len(probes) > 256:
            raise KernelInputError("OBSERVATION_BUDGET_EXCEEDED")
        graph = EGraph()
        by_signature: dict[tuple[str, ...], list[str]] = defaultdict(list)
        class_ids: dict[str, int] = {}
        for expression in expressions:
            text = _as_text(expression, "EXPRESSION", limit=8192)
            signature = self._expression_signature(text, probes)
            if signature is None:
                continue
            node = graph.add(ENode("obs:" + _sha_text("\x1f".join(signature)), ()))
            class_ids[text] = node
            by_signature[signature].append(text)
        for members in by_signature.values():
            for other in members[1:]:
                graph.union(class_ids[members[0]], class_ids[other])
        graph.rebuild()
        classes = [sorted(group) for _, group in sorted(by_signature.items(), key=lambda item: item[1])]
        return {
            "schema": SCHEMA,
            "operation": "OBSERVATIONAL_EGRAPH",
            "eclass_count": len(classes),
            "classes": classes,
            "accepted_expression_count": len(class_ids),
            "rejected_expression_count": len(expressions) - len(class_ids),
            "model_calls": 0,
        }

    def invert_witnesses(self, pairs: Iterable[Any]) -> dict[str, Any]:
        forward: dict[str, str] = {}
        backward: dict[str, str] = {}
        materialized = list(pairs)
        if not materialized:
            return {"status": "REFUSED_EMPTY_WITNESSES", "verified": False}
        for index, raw in enumerate(materialized):
            if not isinstance(raw, (list, tuple)) or len(raw) != 2:
                raise KernelInputError(f"WITNESS_{index}_MUST_BE_PAIR")
            left = _as_text(raw[0], f"WITNESS_{index}_LEFT", limit=4096)
            right = _as_text(raw[1], f"WITNESS_{index}_RIGHT", limit=4096)
            old_right = forward.setdefault(left, right)
            old_left = backward.setdefault(right, left)
            if old_right != right or old_left != left:
                return {
                    "status": "REFUSED_NON_BIJECTIVE_WITNESSES",
                    "verified": False,
                    "witness_count": index + 1,
                }
        forward_ok = all(backward[value] == key for key, value in forward.items())
        backward_ok = all(forward[value] == key for key, value in backward.items())
        return {
            "status": "BIDIRECTIONAL_WITNESS_VERIFIED" if forward_ok and backward_ok else "REFUSED_WITNESS_CHECK",
            "verified": forward_ok and backward_ok,
            "forward": dict(sorted(forward.items())),
            "backward": dict(sorted(backward.items())),
            "witness_count": len(materialized),
        }


class CoWZygoteDifferentialVerifier:
    """Adapter around the isolated boundary fuzzer with a bounded vector budget."""

    def verify(
        self,
        before_source: str,
        after_source: str,
        function_name: str,
        *,
        max_cases: int = 64,
        timeout_s: float = 3.0,
    ) -> dict[str, Any]:
        from canonical.swe_kernel.reverse_tomography_algebra_v1 import cow_differential_boundary_fuzz

        count = int(max_cases)
        if not 1 <= count <= 64:
            raise KernelInputError("MAX_CASES_OUT_OF_RANGE")
        report = cow_differential_boundary_fuzz(
            _as_text(before_source, "BEFORE_SOURCE", limit=MAX_SOURCE_BYTES),
            _as_text(after_source, "AFTER_SOURCE", limit=MAX_SOURCE_BYTES),
            _as_text(function_name, "FUNCTION_NAME", limit=512),
            max_cases=count,
            timeout_s=max(0.1, min(float(timeout_s), 15.0)),
        )
        return {
            "schema": SCHEMA,
            "operation": "COW_DIFFERENTIAL_VERIFY",
            "verified": bool(report.get("passed")),
            "boundary_report": report,
            "model_calls": 0,
        }


class DBSPCompoundingMemoryBus:
    """A thin API over first-order dependency memory; no duplicate fact store."""

    def materialize(self, facts: Iterable[Any], rules: Iterable[Mapping[str, Any]]) -> RelationMicroSimulator:
        return TomographyAndJITCompiler().compile_relations(facts, rules)

    def execute(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        simulator = self.materialize(payload.get("facts") or [], payload.get("rules") or [])
        queries = payload.get("queries") or []
        if not isinstance(queries, (list, tuple)):
            raise KernelInputError("QUERIES_MUST_BE_LIST")
        answers: list[dict[str, Any]] = []
        for index, query in enumerate(queries):
            if not isinstance(query, Mapping):
                raise KernelInputError(f"QUERY_{index}_MUST_BE_MAPPING")
            answers.append(simulator.ask(query.get("subject"), query.get("relation")))
        return {
            "schema": SCHEMA,
            "operation": "FIRST_ORDER_MEMORY",
            "answers": answers,
            "snapshot": simulator.snapshot(),
            "model_calls": 0,
        }


class ActiveMealyWorldLearner:
    """Use the existing apartness learner through a small callable-only boundary."""

    def learn(
        self,
        alphabet: Sequence[str],
        execute_trace: Callable[[Sequence[str]], Sequence[str]],
        *,
        held_out_traces: Sequence[Sequence[str]] = (),
        target_output: str | None = None,
        max_basis_states: int = 24,
    ) -> dict[str, Any]:
        from canonical.swe_kernel.unified_unfamiliar_leapfrog_v1 import ApartnessTreeInstantLearner

        actions = [_as_text(action, "MEALY_ACTION", limit=512) for action in alphabet]
        if not callable(execute_trace):
            raise KernelInputError("MEALY_EXECUTOR_MUST_BE_CALLABLE")
        report = ApartnessTreeInstantLearner().learn(
            alphabet=actions,
            execute_trace=execute_trace,
            held_out_traces=held_out_traces,
            target_output=target_output,
            max_basis_states=max(1, min(int(max_basis_states), 64)),
        )
        return {"schema": SCHEMA, "operation": "APARTNESS_MEALY", "result": report, "model_calls": 0}

    @staticmethod
    def raw_frame_token(frame: Sequence[Sequence[int]]) -> str:
        """Canonicalize a bounded raw integer frame without labels or a task oracle."""
        if not isinstance(frame, (list, tuple)) or not frame or len(frame) > 256:
            raise KernelInputError("FRAME_MUST_BE_NONEMPTY_BOUNDED_GRID")
        rows: list[tuple[int, ...]] = []
        width: int | None = None
        for raw_row in frame:
            if not isinstance(raw_row, (list, tuple)) or not raw_row or len(raw_row) > 256:
                raise KernelInputError("FRAME_ROW_MUST_BE_NONEMPTY_BOUNDED_GRID")
            row: list[int] = []
            for value in raw_row:
                if isinstance(value, bool) or not isinstance(value, int):
                    raise KernelInputError("FRAME_CELL_MUST_BE_INT")
                row.append(value)
            if width is None:
                width = len(row)
            elif len(row) != width:
                raise KernelInputError("FRAME_MUST_BE_RECTANGULAR")
            rows.append(tuple(row))
        return _sha_text(json.dumps(rows, separators=(",", ":")))

    def learn_raw_frames(
        self,
        alphabet: Sequence[str],
        execute_frame_trace: Callable[[Sequence[str]], Sequence[Sequence[Sequence[int]]]],
        *,
        held_out_traces: Sequence[Sequence[str]] = (),
        target_frame: Sequence[Sequence[int]] | None = None,
        max_basis_states: int = 24,
    ) -> dict[str, Any]:
        """Learn a resettable interactive world using only frame hashes as outputs."""
        if not callable(execute_frame_trace):
            raise KernelInputError("RAW_FRAME_EXECUTOR_MUST_BE_CALLABLE")

        def execute_trace(actions: Sequence[str]) -> list[str]:
            frames = execute_frame_trace(actions)
            if len(frames) != len(actions):
                raise KernelInputError("RAW_FRAME_TRACE_LENGTH_MISMATCH")
            return [self.raw_frame_token(frame) for frame in frames]

        target = self.raw_frame_token(target_frame) if target_frame is not None else None
        return self.learn(
            alphabet,
            execute_trace,
            held_out_traces=held_out_traces,
            target_output=target,
            max_basis_states=max_basis_states,
        )

    @staticmethod
    def rhae(reference_action_count: int, agent_action_count: int) -> float:
        """Return the declared action-efficiency ratio; invalid counts refuse by error."""
        reference = int(reference_action_count)
        agent = int(agent_action_count)
        if reference < 0 or agent <= 0:
            raise KernelInputError("RHAE_REQUIRES_NONNEGATIVE_REFERENCE_AND_POSITIVE_AGENT_COUNT")
        return round((reference / agent) ** 2, 8)


class PetriCutSupervisor:
    """Compile a plain transition relation into a checkpointed Petri execution."""

    def run(
        self,
        initial_tokens: Iterable[str],
        goal_tokens: Iterable[str],
        transitions: Iterable[Mapping[str, Any]],
        *,
        forbidden_tokens: Iterable[str] = (),
        max_episode_len: int = 30,
        fault_once_at: int | None = None,
    ) -> dict[str, Any]:
        raw_transitions = list(transitions)
        if len(raw_transitions) > MAX_PETRI_TRANSITIONS:
            raise KernelInputError("PETRI_TRANSITION_LIMIT_EXCEEDED")
        failed_once: set[int] = set()
        compiled: list[PetriTransition] = []
        for index, raw in enumerate(raw_transitions):
            if not isinstance(raw, Mapping):
                raise KernelInputError(f"TRANSITION_{index}_MUST_BE_MAPPING")
            action_id = _as_text(raw.get("id", f"t_{index}"), f"TRANSITION_{index}_ID", limit=512)
            modality = _as_text(raw.get("modality", "sim"), f"TRANSITION_{index}_MODALITY", limit=128)
            pre = frozenset(_as_text(v, "PRECONDITION", limit=512) for v in raw.get("pre", []))
            add = frozenset(_as_text(v, "ADD_TOKEN", limit=512) for v in raw.get("add", []))
            delete = frozenset(_as_text(v, "DELETE_TOKEN", limit=512) for v in raw.get("delete", []))

            def executor(i: int = index) -> None:
                if fault_once_at == i and i not in failed_once:
                    failed_once.add(i)
                    raise RuntimeError("INJECTED_TRANSIENT_FAULT")

            compiled.append(PetriTransition(action_id, modality, pre, add, delete, executor=executor))
        initial = frozenset(_as_text(v, "INITIAL_TOKEN", limit=512) for v in initial_tokens)
        goals = frozenset(_as_text(v, "GOAL_TOKEN", limit=512) for v in goal_tokens)
        forbidden = frozenset(_as_text(v, "FORBIDDEN_TOKEN", limit=512) for v in forbidden_tokens)
        plan = CrossModalPetriPlanner.plan_trajectory(initial, goals, forbidden, compiled)
        if plan is None:
            return {"schema": SCHEMA, "operation": "PETRI_CUT_SUPERVISION", "completed": False, "reason": "NO_SAFE_PLAN"}
        report = CrossModalPetriPlanner.execute_checkpointed_horizon(
            initial_tokens=initial,
            goal_tokens=goals,
            forbidden_tokens=forbidden,
            plan=plan,
            max_episode_len=max(1, min(int(max_episode_len), 60)),
        )
        report.update({"schema": SCHEMA, "operation": "PETRI_CUT_SUPERVISION", "plan_length": len(plan), "model_calls": 0})
        return report


class UnifiedInstantKernel:
    """Single object exposing the four hot-path parts and their generic adjuncts."""

    def __init__(self) -> None:
        self.tomography = TomographyAndJITCompiler()
        self.synthesizer = BidirectionalObsEGraphSynthesizer()
        self.verifier = CoWZygoteDifferentialVerifier()
        self.memory = DBSPCompoundingMemoryBus()
        self.mealy = ActiveMealyWorldLearner()
        self.petri = PetriCutSupervisor()
        self.grid_solver = ArcGestaltEStitchSolver()

    def solve_grid(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        train = payload.get("train") or []
        test = payload.get("test") or []
        if not isinstance(train, (list, tuple)) or not isinstance(test, (list, tuple)):
            raise KernelInputError("GRID_TRAIN_AND_TEST_MUST_BE_LISTS")
        result = self.grid_solver.solve_task(train, test)
        return {"schema": SCHEMA, "operation": "GRID_ESTITCH", "result": result, "model_calls": 0}

    def solve_with_unified_router(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Delegate general tasks directly through the single canonical UnifiedCapabilityRouter."""
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter

        return UnifiedCapabilityRouter().solve(dict(payload))

    def dispatch(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        action = str(payload.get("action") or "self_check")
        handlers: dict[str, Callable[[Mapping[str, Any]], dict[str, Any]]] = {
            "self_check": lambda p: self_check(),
            "tomography": lambda p: self.tomography.workspace_tomography(p.get("sources") or {}, focus_names=p.get("focus_names") or ()),
            "relations": self.memory.execute,
            "observational_egraph": lambda p: self.synthesizer.observational_eclasses(p.get("expressions") or [], p.get("probes") or []),
            "witness_inversion": lambda p: self.synthesizer.invert_witnesses(p.get("pairs") or []),
            "verify": lambda p: self.verifier.verify(p.get("before_source"), p.get("after_source"), p.get("function_name"), max_cases=p.get("max_cases", 64), timeout_s=p.get("timeout_s", 3.0)),
            "grid": self.solve_grid,
            "petri": lambda p: self.petri.run(p.get("initial_tokens") or [], p.get("goal_tokens") or [], p.get("transitions") or [], forbidden_tokens=p.get("forbidden_tokens") or [], max_episode_len=p.get("max_episode_len", 30), fault_once_at=p.get("fault_once_at")),
        }
        handler = handlers.get(action)
        if handler is None:
            return {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": "UNKNOWN_KERNEL_ACTION", "action": action}
        try:
            result = handler(payload)
        except (KernelInputError, TypeError, ValueError) as exc:
            return {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": str(exc), "action": action}
        return {"schema": SCHEMA, "status": "OK", "action": action, "result": result, "model_calls": 0, "spend_usd": 0.0}


def self_check() -> dict[str, Any]:
    """Exercise distinct structures with an external-result-shaped oracle."""
    kernel = UnifiedInstantKernel()
    checks: dict[str, bool] = {}
    tomo = kernel.tomography.workspace_tomography({
        "producer.py": "def make(v):\n    return v + 1\n",
        "consumer.py": "from producer import make\ndef use(v):\n    return make(v)\n",
        "other.py": "def bump(v):\n    return v + 1\n",
    })
    checks["tomography_def_use_edge"] = ["consumer.py", "producer.py", "make"] in tomo["dependency_edges"]
    checks["estitch_repeated_shape"] = bool(tomo["estitch_macro_candidates"])

    memory = kernel.memory.execute({
        "facts": [["ada", "parent", "bea"], ["bea", "parent", "cy"]],
        "rules": [{"id": "ancestor", "head": ["?x", "ancestor", "?z"], "body": [["?x", "parent", "?y"], ["?y", "parent", "?z"]]}],
        "queries": [{"subject": "ada", "relation": "ancestor"}],
    })
    checks["first_order_join"] = memory["answers"] == [{"status": "ESTABLISHED", "values": ["cy"], "why_provenance": memory["answers"][0].get("why_provenance", {})}]

    observed = kernel.synthesizer.observational_eclasses(
        ["x", "x + 0", "x + 1"], [{"x": -2}, {"x": 0}, {"x": 7}]
    )
    checks["observational_eclass"] = sorted(["x", "x + 0"]) in observed["classes"]
    inverted = kernel.synthesizer.invert_witnesses([["north", "N"], ["south", "S"]])
    checks["witness_roundtrip"] = bool(inverted["verified"] and inverted["backward"].get("N") == "north")
    cow = kernel.verifier.verify(
        "def identity(value):\n    return value\n",
        "def identity(value):\n    return value\n",
        "identity",
        max_cases=16,
    )["boundary_report"]
    checks["cow_boundary_execution"] = bool(cow.get("passed") and cow.get("isolated_cow"))

    transitions_by_state = {
        0: {"open": (1, "OPEN"), "close": (0, "REFUSED")},
        1: {"open": (1, "READY"), "close": (0, "CLOSED")},
    }

    def execute_trace(actions: Sequence[str]) -> list[str]:
        state = 0
        outputs: list[str] = []
        for action in actions:
            state, output = transitions_by_state[state][action]
            outputs.append(output)
        return outputs

    learned = kernel.mealy.learn(
        ["open", "close"], execute_trace,
        held_out_traces=[["open", "close"], ["open", "open", "close"]],
        target_output="CLOSED",
    )["result"]
    checks["apartness_mealy"] = bool(learned.get("pass") and learned.get("shortest_plan_to_target") == ["open", "close"])

    grid = kernel.solve_grid({
        "train": [{"input": [[0, 1, 0], [0, 0, 0]], "output": [[0, 0, 0], [0, 1, 0]]}],
        "test": [{"input": [[0, 2, 0], [0, 0, 0]]}],
    })
    checks["grid_program"] = grid["result"].get("predictions") == [[[0, 0, 0], [0, 2, 0]]]

    transitions = [
        {"id": f"s{i}", "pre": [f"p{i}"], "add": [f"p{i + 1}"]}
        for i in range(31)
    ]
    petri = kernel.petri.run(["p0"], ["p31"], transitions, max_episode_len=10, fault_once_at=15)
    checks["petri_checkpoint_recovery"] = bool(petri.get("completed") and petri.get("rollbacks_performed") == 1)

    count = len(checks)
    return {
        "schema": SCHEMA,
        "checks": checks,
        "passed": sum(1 for value in checks.values() if value),
        "total": count,
        "model_calls": 0,
        "spend_usd": 0.0,
        "verdict": "SELF_CHECK_PASS" if all(checks.values()) else "SELF_CHECK_FAIL",
    }


def dispatch(**payload: Any) -> dict[str, Any]:
    """Capability-bus entry point; the bus supplies the payload as keyword arguments."""
    return UnifiedInstantKernel().dispatch(payload)


def run(args: Mapping[str, Any] | None = None, root: str | pathlib.Path = ROOT) -> dict[str, Any]:
    """Unified-model bridge entry point using the same protocol as `dispatch`."""
    _ = root
    return UnifiedInstantKernel().dispatch(dict(args or {}))


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(self_check(), indent=2, sort_keys=True))
