from llm.evaluation.regression import run_regression, score_case

CASE = {
    "id": "synthetic-capa-1",
    "input": "Extract synthetic CAPA disposition from source S1.",
    "expected": {"decision": "review", "citations": ["S1"]},
    "allowed_citations": ["S1"],
    "critical_fields": ["decision"],
}


def test_golden_scores_and_fail_closed_missing_baseline():
    report = run_regression([CASE], lambda _: CASE["expected"])
    assert report["summary"]["field_f1"] == 1
    assert report["promotion"] == "BLOCKED"
    assert not report["gates"]["latency"]
    passed = run_regression([CASE], lambda _: CASE["expected"], baseline_p95=1.0)
    assert passed["promotion"] == "AWAITING_HUMAN_REVIEW"


def test_critical_and_unknown_citation_block():
    row = score_case(CASE, '{"decision":"approve","citations":["invented"]}')
    assert row["critical_errors"] == row["unsupported_claims"] == 1
    invalid = score_case(CASE, "not json")
    assert invalid["json_valid"] == 0 and invalid["critical_errors"] == 1
