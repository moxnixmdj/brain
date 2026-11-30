#!/usr/bin/env python3
"""Contract & live integration tests covering Phases 1-5 upgrades (zero monkeypatching, zero cloud calls)."""
from __future__ import annotations

import http.server
import json
import pathlib
import threading
import numpy as np

from canonical.runtime.hle_exact_cas_solver_v1 import self_check as cas_self_check
from canonical.swe_kernel.minimal_arc3_agent_v1 import ObjectWorldModel
from canonical.swe_kernel.minimal_epistemic_core_v1 import (
    CompactSpecialistBus,
    GBNF_JSON_PATCH,
    LocalMicroModelBackend,
)
from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG, UnifiedFastSpine


def test_phase1_unified_front_doors_and_dark_catalog() -> None:
    spine = UnifiedFastSpine()
    assert len(DARK_ENGINE_CATALOG) >= 148
    for slug in (
        "meta_circular_organ_graph",
        "epistemic_doc_compiler_agent",
        "epistemic_spec_synthesizer",
        "zero_llm_operator_planner",
        "hle_exact_cas_solver",
    ):
        assert slug in DARK_ENGINE_CATALOG
        mod = spine.dark_registry.load_module(slug)
        assert mod is not None
    res_cli = spine.compile_doc_and_cli_contracts(
        "usage: git status [--short] [--branch]\n  -s, --short  Give the output in the short-format\n",
    )
    assert res_cli["model_calls"] == 0


def test_phase2_arc3_corridor_wall_physics_and_edge_guard() -> None:
    wm = ObjectWorldModel()
    wm.move_step["RIGHT"] = (2, 0)
    frame = np.zeros((16, 16), dtype=np.int32)
    # No walls learned yet -> must not mark positions as wall (preserves wrap/edge sprites)
    assert wm.is_predicted_wall_at("RIGHT", frame, (0, 0, 1, 1)) is False
    # 1x1 specks must NOT trigger corridor wall learning
    assert wm._corridor_patch(frame, (5, 5, 5, 5), 4, 0) is None
    # 2x2 agent (x=4..5, y=4..5) moving dx=+4 across corridor x=6..7 sees obstacle band 9
    frame[4:6, 6:8] = 9
    patch = wm._corridor_patch(frame, (4, 4, 5, 5), 4, 0)
    assert patch is not None and int(np.all(patch == 9)) == 1


def test_phase3_memory_binary_choice_temporal_and_abstention() -> None:
    spine = UnifiedFastSpine()
    turns = [
        {"dia_id": "D1:1", "session": "session_1", "session_date": "1:00 pm on 8 May, 2023",
         "speaker": "Alice", "text": "Yesterday I attended a robotics workshop and started building a drone."},
        {"dia_id": "D1:2", "session": "session_1", "session_date": "1:00 pm on 8 May, 2023",
         "speaker": "Bob", "text": "Nice! I prefer hiking in the mountains rather than sailing."},
    ]
    idx = spine.build_hybrid_memory(turns)
    r_when = spine.answer_hybrid_memory(idx, "When did Alice attend the robotics workshop?", top_k=5)
    assert not r_when["abstained"]
    assert "7 May 2023" in r_when["answer"]
    r_bin = spine.answer_hybrid_memory(idx, "Would Bob prefer hiking or sailing?", top_k=5)
    assert not r_bin["abstained"]
    assert "hiking" in r_bin["answer"].lower()
    r_abs = spine.answer_hybrid_memory(idx, "When did Bob attend the robotics workshop?", top_k=5)
    assert r_abs["abstained"] is True


def test_phase4_hle_exact_cas_and_multifile_repo_repair(tmp_path: pathlib.Path) -> None:
    sc = cas_self_check()
    assert sc["pass"] is True and sc["checks_passed"] == sc["checks_total"]

    spine = UnifiedFastSpine()
    r_math = spine.solve_hle_native_zero_llm(question="What is 17 * 19?", task_id="t_math")
    raw_m = r_math.get("result") or r_math
    assert raw_m["final_answer"] == "323" and raw_m["abstained"] is False

    r_trivia = spine.solve_hle_native_zero_llm(question="Who painted the fictional sky city of Zorblax?", task_id="t_triv")
    raw_t = r_trivia.get("result") or r_trivia
    assert raw_t["final_answer"] == "UNKNOWN" and raw_t["abstained"] is True

    # Genuine 2-file coordinated cross-module bug
    (tmp_path / "pricing.py").write_text("def with_tax(price, rate):\n    return price - price * rate\n")
    (tmp_path / "checkout.py").write_text(
        "from pricing import with_tax\n"
        "def final_total(price, rate, limit):\n"
        "    total = with_tax(price, rate)\n"
        "    return total if total > limit else limit\n"
    )
    (tmp_path / "test_checkout.py").write_text(
        "from pricing import with_tax\nfrom checkout import final_total\n"
        "def test_tax():\n    assert abs(with_tax(100.0, 0.1) - 110.0) < 1e-6\n"
        "def test_checkout():\n    assert abs(final_total(100.0, 0.1, 150.0) - 110.0) < 1e-6\n"
        "    assert abs(final_total(200.0, 0.1, 150.0) - 150.0) < 1e-6\n"
    )
    rep = spine.repair_repo_fast(tmp_path, "with_tax and final_total fail tax and limit", timeout_s=0.15)
    assert rep["repaired"] is True
    assert rep["multifile"] is True
    assert set(rep["patched_files"].keys()) == {"pricing.py", "checkout.py"}
    assert rep["model_calls"] == 0


def test_phase5_compact_specialist_bus_gbnf_verifier_and_futamura_crystallization() -> None:
    # 1. Default unconfigured bus honestly reports zero neural weights & zero cloud calls
    empty_bus = CompactSpecialistBus(coder_endpoint="", reasoner_endpoint="", reader_endpoint="")
    st = empty_bus.status()
    assert st["neural_weights_configured"] is False
    assert st["cloud_api_calls"] == 0

    # 2. Loopback-only SSRF guard rejects remote or credentialed URLs strictly
    for bad_url in (
        "https://api.openai.com/v1/chat/completions",
        "http://10.0.0.5:8080/v1/chat/completions",
        "http://user:pass@127.0.0.1:8080/v1/chat/completions",
        "ftp://127.0.0.1/x",
    ):
        b = LocalMicroModelBackend(endpoint=bad_url)
        assert b.enabled is False
        assert b.propose_python_patches("def f(x):\n    return x\n", "err") == []
        assert b.calls == 0

    # 3. Live loopback HTTP server verifying GBNF grammar payload, Rung-0 rejection of bad
    #    proposals, acceptance of verified patches, and Futamura Rung-2 -> Rung-0 crystallization!
    seen_payloads: list[dict] = []

    class _LoopbackHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            seen_payloads.append(body)
            # First candidate is intentionally WRONG (must be rejected by FastCoWVerifier!),
            # second candidate is CORRECT and wrapped in GBNF JSON `{"patch": "..."}`!
            resp = {
                "choices": [
                    {"message": {"content": json.dumps({"patch": "def add_bonus(a, b):\n    return a * b\n"})}},
                    {"message": {"content": json.dumps({"patch": "def add_bonus(a, b):\n    return a + b + 1\n"})}},
                ]
            }
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _LoopbackHandler)
    port = server.server_address[1]
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        endpoint = f"http://127.0.0.1:{port}/v1/chat/completions"
        bus = CompactSpecialistBus(coder_endpoint=endpoint, reasoner_endpoint="", reader_endpoint="")
        assert bus.status()["neural_weights_configured"] is True

        buggy_1 = "def add_bonus(a, b):\n    return a - b\n"
        test_1 = "assert add_bonus(3, 4) == 8\nassert add_bonus(10, 2) == 13\n"
        r1 = bus.solve_or_crystallize_python_patch(buggy_1, test_1)
        assert r1["fixed"] is True
        assert r1["rung"] == "RUNG_2_VERIFIED_AND_CRYSTALLIZED"
        assert r1["neural_calls_used"] == 1
        assert bus.rung2_rejected_candidates == 1  # wrong candidate was rejected by Rung-0 verifier!
        assert bus.rung2_verified_hits == 1
        assert seen_payloads and seen_payloads[0].get("grammar") == GBNF_JSON_PATCH

        # Isomorphic second bug: MUST now be solved at Rung-0 with 0 neural calls!
        buggy_2 = "def sum_plus(x, y):\n    return x - y\n"
        test_2 = "assert sum_plus(5, 6) == 12\nassert sum_plus(1, 2) == 4\n"
        r2 = bus.solve_or_crystallize_python_patch(buggy_2, test_2)
        assert r2["fixed"] is True
        assert r2["rung"] == "RUNG_0_CRYSTALLIZED"
        assert r2["neural_calls_used"] == 0
        assert len(seen_payloads) == 1  # proves ZERO extra neural requests were sent!
    finally:
        server.shutdown()
        server.server_close()
