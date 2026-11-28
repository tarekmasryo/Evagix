"""Fault-injection tests for the evaluation oracle, not the Evagix renderers."""

from __future__ import annotations

from copy import deepcopy

import pytest

from scripts.pr_summary_metrics import aggregate, assess, observe, proportion

LABEL = "reference.deleted_target"
SECTIONS = {key: "complete" for key in ("checks", "references", "scripts", "tests", "coverage")}


def report(*, references: str = "", reference_count: int = 0, checks: str = "", counts: str | None = None) -> str:
    """Small independent transcript with only the documented semantic fields."""
    return f"""## Evagix PR checks
Collection: **complete**; test-merge availability: `unavailable`.
### Head checks
Revision: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`.
Inventory: **complete**. {counts or "passed: 0; failed: 0; pending: 0; other: 0; unknown: 0"}.
{checks}
### Test-merge checks
Availability: `unavailable`. No inventory available.
## Deleted-file reference review
**Inspection:** complete within this scope. **Findings:** {reference_count}.
{references}
## Deleted-script instruction review
**Inspection:** complete within this scope. **Findings:** 0.
## Test change review
**Inspection:** complete within this scope. **Findings:** 0.
## CI coverage threshold review
**Inspection:** complete within this scope. **Comparable declarations:** 0.
"""


def reference(path: str = "README.md", target: str = "docs/old.md") -> str:
    return f"- Source: ` {path}:3:1 `\n  - Deleted target: ` {target} `"


def case(*findings: dict, eligible: tuple[str, ...] = (LABEL,)) -> dict:
    return {
        "id": "synthetic-unit-case",
        "expected": {
            "exit_code": 0,
            "stdout": "report",
            "completeness": "complete",
            "sections": SECTIONS.copy(),
            "findings": list(findings),
            "eligible_labels": list(eligible),
            "checks": {
                "mode": "inventory",
                "observed_counts": dict.fromkeys(("passed", "failed", "pending", "other", "unknown"), 0),
            },
            "junit": None,
            "visibility": {
                "all_advisory_sections": True,
                "passing_check_details": False,
                "passing_test_details": False,
            },
        },
    }


def finding(path: str = "README.md", target: str = "docs/old.md") -> dict:
    return {"label": LABEL, "path": path, "target": target}


def row(oracle: dict, text: str, code: int = 0) -> dict:
    observation = observe(text, "", code)
    return {
        "id": oracle["id"],
        "expected": oracle["expected"],
        "actual": observation,
        "assessment": assess(oracle, observation),
    }


def test_complete_empty_inventory_is_distinct_from_absent_report() -> None:
    assert row(case(), report())["assessment"]["ok"]
    missing = row(case(), "")
    assert not missing["assessment"]["ok"]
    metric = aggregate([missing])["per_label"][LABEL]
    assert metric["true_negative_cases"] == 0
    assert metric["unavailable_negative_cases"] == 1
    assert metric["false_positive_rate"]["value"] is None


@pytest.mark.parametrize("text", ["arbitrary output", "## Another report\nNo findings.", " "])
def test_unknown_or_blank_output_cannot_score_as_clean(text: str) -> None:
    result = row(case(), text)
    assert not result["assessment"]["ok"]
    assert not result["actual"]["parse_valid"]


def test_missing_one_section_is_not_a_complete_clean_report() -> None:
    text = report().split("## CI coverage threshold review")[0]
    result = row(case(), text)
    assert result["actual"]["completeness"] == "error"
    assert "report: missing coverage section" in result["actual"]["parse_errors"]
    assert aggregate([result])["per_label"][LABEL]["true_negative_cases"] == 0


def test_finding_identity_distinguishes_wrong_document_and_wrong_target() -> None:
    oracle = case(finding())
    result = row(oracle, report(references=reference("AGENTS.md", "docs/different.md"), reference_count=1))
    assessment = result["assessment"]
    assert assessment["per_label"][LABEL]["tp"] == 0
    assert assessment["per_label"][LABEL]["fp"] == 1
    assert assessment["per_label"][LABEL]["fn"] == 1
    assert assessment["missing_findings"] == [finding()]
    assert assessment["unexpected_findings"][0]["path"] == "AGENTS.md"


def test_duplicate_predictions_are_false_positive_instances() -> None:
    result = row(case(finding()), report(references=reference() + "\n" + reference(), reference_count=2))
    metric = aggregate([result])["per_label"][LABEL]
    assert (metric["tp"], metric["fp"], metric["fn"]) == (1, 1, 0)
    assert metric["precision"]["value"] == 0.5
    assert metric["recall"]["value"] == 1
    assert metric["negative_cases"] == 0
    assert metric["false_positive_rate"]["value"] is None


def test_duplicate_oracle_instances_each_require_a_prediction() -> None:
    result = row(case(finding(), finding()), report(references=reference(), reference_count=1))
    assert result["assessment"]["per_label"][LABEL]["fn"] == 1


def test_matching_uses_maximum_assignment_for_partial_identities() -> None:
    oracle = case({"label": LABEL}, finding("README.md"))
    text = report(references=reference("README.md") + "\n" + reference("AGENTS.md"), reference_count=2)
    assert row(oracle, text)["assessment"]["ok"]


def test_false_positive_case_rate_is_not_instance_precision() -> None:
    positive = row(case(finding()), report(references=reference(), reference_count=1))
    clean = row(case(), report())
    noisy = row(case(), report(references=reference() + "\n" + reference(), reference_count=2))
    metric = aggregate([positive, clean, noisy])["per_label"][LABEL]
    assert metric["precision"]["value"] == pytest.approx(1 / 3)
    assert metric["false_positive_rate"]["value"] == 0.5
    assert metric["negative_cases"] == metric["evaluated_negative_cases"] == 2
    assert metric["false_positive_cases"] == 1


def test_ineligible_labels_do_not_enter_denominators() -> None:
    result = row(case(eligible=()), report(references=reference(), reference_count=1))
    metrics = aggregate([result])
    assert metrics["per_label"] == {}
    assert metrics["false_positive_instances"] == 1
    assert not result["assessment"]["ok"]


def test_incomplete_scope_is_not_a_negative_observation() -> None:
    oracle = case()
    oracle["expected"]["sections"]["references"] = "incomplete"
    oracle["expected"].update(completeness="incomplete", exit_code=1)
    text = report().replace(
        "## Deleted-file reference review\n**Inspection:** complete",
        "## Deleted-file reference review\n**Inspection:** incomplete",
    )
    result = row(oracle, text, 1)
    assert result["assessment"]["ok"]
    metric = aggregate([result])["per_label"][LABEL]
    assert metric["unavailable_negative_cases"] == 1
    assert metric["true_negative_cases"] == 0


def test_missing_report_is_false_negative_for_expected_positive() -> None:
    metrics = aggregate([row(case(finding()), "")])
    assert metrics["per_label"][LABEL]["fn"] == 1
    assert metrics["per_label"][LABEL]["recall"]["value"] == 0


def test_incorrect_complete_exit_and_fatal_partial_stdout_are_explicit() -> None:
    oracle = case()
    oracle["expected"].update(exit_code=1, completeness="incomplete")
    assert row(oracle, report())["assessment"]["incorrect_complete_exit"]
    fatal = {
        "id": "fatal",
        "expected": {
            "exit_code": 2,
            "stdout": "empty",
            "completeness": "error",
            "sections": {},
            "checks": None,
            "junit": None,
            "findings": [],
            "eligible_labels": [],
        },
    }
    good = assess(fatal, observe("", "invalid input", 2))
    assert good["ok"]
    partial = assess(fatal, observe("partial", "invalid input", 2))
    assert partial["fatal_partial_stdout"]
    assert not partial["ok"]
    assert not assess(fatal, observe("", "", 2))["ok"]
    assert assess(fatal, observe(report(), "", 0))["incorrect_complete_exit"]


def test_nonpassing_check_counts_and_identity_are_independent() -> None:
    name = "CI ` special; kind: adversarial"
    detail = f"- **failed** — `` {name} ``; kind: ` check_run `; producer: `CI`; (ignored)"
    malformed = observe(report(checks=detail, counts="passed: 0; failed: 1; pending: 0; other: 0; unknown: 0"), "", 0)
    assert not malformed["parse_valid"]
    detail = f"- **failed** — `` {name} ``; kind: ` check_run `; producer: ` CI ` (ID: ` 3 `); status: ` completed `; conclusion: ` failure `."
    observed = observe(report(checks=detail, counts="passed: 2; failed: 1; pending: 0; other: 0; unknown: 0"), "", 0)
    assert observed["parse_valid"]
    assert observed["checks"]["observed_counts"]["passed"] == 2
    assert observed["findings"] == [
        {"label": "check.failed", "name": name, "kind": "check_run", "producer_id": "3", "revision": "head"}
    ]
    oracle = case(
        {"label": "check.failed", "name": name, "kind": "check_run", "producer_id": 3, "revision": "test_merge"},
        eligible=("check.failed",),
    )
    assert assess(oracle, observed)["per_label"]["check.failed"]["fn"] == 1


def test_count_claim_without_visible_negative_row_is_not_clean() -> None:
    observed = observe(report(counts="passed: 0; failed: 1; pending: 0; other: 0; unknown: 0"), "", 0)
    assert not observed["parse_valid"]
    assert "checks: failed count does not match visible rows" in observed["parse_errors"]


def test_expectation_missing_is_not_an_observed_check_failure() -> None:
    text = report()
    start, rest = text.split("## Deleted-file reference review", 1)
    start = """## Evagix PR checks
Collection: **complete**; test-merge availability: `unavailable`.
### Expected checks
passed: 1; failed: 0; pending: 0; missing: 1; unverified: 0.
- **missing** — ` Quality `; scope: ` head `; kind: ` check_run `; producer ID: ` 3 `.
  Revision: ` bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb `; inventory: ` complete `; reason: ` not_observed `.
"""
    observed = observe(start + "## Deleted-file reference review" + rest, "", 0)
    assert observed["parse_valid"]
    assert observed["checks"]["mode"] == "expectations"
    assert observed["findings"][0]["label"] == "expectation.missing"
    assert not observed["visibility"]["passing_check_details"]


def test_test_and_coverage_identity_include_name_job_step_and_numeric_values() -> None:
    text = (
        report()
        .replace(
            "## Test change review\n**Inspection:** complete within this scope. **Findings:** 0.",
            """## Test change review
**Inspection:** complete within this scope. **Findings:** 1.
- ` tests.unconditional-skip-added `: ` tests/test_alpha.py:8:1 ` (head). Existing named test gained a supported unconditional skip declaration.
  - Test: ` test_alpha `; previous declaration: ` tests/test_alpha.py:4 ` (merge base).""",
        )
        .replace(
            "**Comparable declarations:** 0.",
            """**Comparable declarations:** 1.
- ` ci.coverage-threshold-lowered `: ` .github/workflows/ci.yml:10:7 ` (head). Literal --cov-fail-under declaration decreased from 80.0% to 70%.
  - Job: ` quality `; step name: ` Evaluation coverage `. Previous declaration: ` .github/workflows/ci.yml:10:7 ` (merge_base).""",
        )
    )
    observed = observe(text, "", 0)
    assert observed["parse_valid"]
    oracle = case(
        {"label": "test.unconditional_skip_added", "path": "tests/test_alpha.py", "name": "test_alpha"},
        {
            "label": "coverage.threshold_lowered",
            "path": ".github/workflows/ci.yml",
            "job": "quality",
            "step": "Evaluation coverage",
            "before": "80",
            "after": "70.00",
        },
        eligible=("test.unconditional_skip_added", "coverage.threshold_lowered"),
    )
    assert assess(oracle, observed)["ok"]
    oracle["expected"]["findings"][1]["after"] = "60"
    assert not assess(oracle, observed)["ok"]


def test_local_junit_failure_retains_unverified_trust() -> None:
    text = (
        report()
        + """## Local pytest JUnit report
Source verification: `unverified`; revision binding: `unknown`; run completion: `unknown`.
Policy decision: `not_evaluated`.
**Collection:** complete; **Reported outcome:** failed.
Observed case rows: cases=1, passed=0, failed=1, error=0, skipped=0.
- **failed**: ` suite::test_one `; markers: ` failure `.
"""
    )
    observed = observe(text, "", 0)
    assert observed["parse_valid"]
    assert observed["completeness"] == "complete"
    assert observed["junit"]["source_verification"] == "unverified"
    assert observed["junit"]["reported_outcome"] == "failed"
    oracle = case()
    oracle["expected"]["junit"] = deepcopy(observed["junit"])
    changed = observe(text.replace("Source verification: `unverified`", "Source verification: `verified`"), "", 0)
    disagreement = assess(oracle, changed)
    assert not disagreement["ok"]
    assert any(item["field"] == "junit.source_verification" for item in disagreement["disagreements"])


def test_stale_github_association_does_not_hide_failed_xml_or_claim_trust() -> None:
    text = (
        report()
        + """## GitHub-associated JUnit report
Collection: `complete`.
PR repository identity: `match`; head repository identity: `match`.
Archive digest binding: `matched`; artifact/run match: `match`.
Expected provider revision (requested PR head): `bbbb`; revision match: `match`.
Selected attempt: `1`; currentness: `stale`.
Run state: `completed`; conclusion: `failure`.
Selected attempt state: `completed`; conclusion: `failure`.
XML collection: `complete`; reported outcome: `failed`.
Observed case rows: cases=1, passed=0, failed=1, error=0, skipped=0.
Artifact-producing attempt: `unknown`; tested revision: `unknown`; execution verification: `unverified`.
Policy decision: `not_evaluated`.
"""
    )
    observed = observe(text, "", 1)
    assert observed["parse_valid"]
    assert observed["completeness"] == "incomplete"
    assert observed["junit"]["archive_binding"] == "match"
    assert observed["junit"]["reported_outcome"] == "failed"
    assert observed["junit"]["run_outcome"] == {"status": "completed", "conclusion": "failure"}
    assert observed["junit"]["artifact_attempt_binding"] == "unknown"
    assert observed["junit"]["tested_revision_binding"] == "unknown"


def test_literal_visibility_rejects_active_injection_and_missing_text() -> None:
    literal = "[Open](javascript:alert(1)) <img src=x>"
    oracle = case(finding(target=literal))
    oracle["expected"]["visibility"].update(
        literal_only=[literal], forbidden_literals=["secret-value"], required_literals=["Deleted target:"]
    )
    safe = report(references=reference(target=literal), reference_count=1)
    assert row(oracle, safe)["assessment"]["ok"]
    unsafe = safe + "\n" + literal
    assert not row(oracle, unsafe)["assessment"]["ok"]
    assert not row(oracle, safe + "\nsecret-value")["assessment"]["ok"]
    missing = deepcopy(oracle)
    missing["expected"]["visibility"]["literal_only"] = ["not present"]
    assert not row(missing, safe)["assessment"]["ok"]


def test_passing_details_visibility_is_checked_separately_from_outcome_counts() -> None:
    detail = "- **passed** — ` Tests `; kind: ` check_run `; producer: ` CI ` (ID: ` 3 `); status: ` completed `; conclusion: ` success `."
    observed = observe(report(checks=detail, counts="passed: 1; failed: 0; pending: 0; other: 0; unknown: 0"), "", 0)
    assert observed["visibility"]["passing_check_details"]
    assert observed["findings"] == []
    oracle = case()
    oracle["expected"]["checks"]["observed_counts"]["passed"] = 1
    assert not assess(oracle, observed)["ok"]


def test_undefined_rates_are_null_and_wilson_interval_has_known_bounds() -> None:
    assert proportion(0, 0) == {"numerator": 0, "denominator": 0, "value": None, "wilson95": None}
    interval = proportion(0, 10)["wilson95"]
    assert interval[0] == pytest.approx(0, abs=1e-15)
    assert interval[1] == pytest.approx(0.2775328, abs=1e-6)
    assert proportion(5, 10)["wilson95"] == pytest.approx([0.2365931, 0.7634069], abs=1e-6)
    with pytest.raises(ValueError):
        proportion(2, 1)
    assert aggregate([])["agreement"]["value"] is None


def test_aggregate_counts_cases_once_even_with_many_timing_samples() -> None:
    result = row(case(), report())
    result["samples"] = [{"elapsed_seconds": 1.0}] * 5
    summary = aggregate([result])
    assert summary["case_count"] == 1
    assert summary["agreement"]["denominator"] == 1
    assert summary["per_label"][LABEL]["evaluated_negative_cases"] == 1


def test_fatal_process_with_complete_looking_report_is_not_a_true_negative() -> None:
    result = row(case(), report(), 2)
    metrics = aggregate([result])
    assert metrics["fatal_partial_stdout_cases"] == 1
    assert metrics["per_label"][LABEL]["true_negative_cases"] == 0
    assert metrics["per_label"][LABEL]["unavailable_negative_cases"] == 1


def test_forbidden_literal_on_stderr_is_a_visibility_failure() -> None:
    oracle = case()
    oracle["expected"]["visibility"]["forbidden_literals"] = ["fixture-secret"]
    result = assess(oracle, observe(report(), "warning includes fixture-secret", 0))
    assert not result["ok"]
    assert any(item["field"] == "visibility.forbidden_literals" for item in result["disagreements"])


@pytest.mark.parametrize(
    ("repository", "head", "expected_match"),
    [
        ("match", "match", "match"),
        ("match", "unknown", "unknown"),
        ("mismatch", "match", "mismatch"),
        ("unknown", "mismatch", "mismatch"),
    ],
)
def test_combined_pr_identity_preserves_unknown_and_mismatch(repository: str, head: str, expected_match: str) -> None:
    text = (
        report()
        + f"""## GitHub-associated JUnit report
Collection: `incomplete`.
PR repository identity: `{repository}`; head repository identity: `{head}`.
Archive digest binding: `unknown`; artifact/run match: `unknown`.
Expected provider revision (requested PR head): `bbbb`; revision match: `unknown`.
Selected attempt: `1`; currentness: `unknown`.
Artifact-producing attempt: `unknown`; tested revision: `unknown`; execution verification: `unverified`.
Policy decision: `not_evaluated`.
"""
    )
    observed = observe(text, "", 1)
    assert observed["parse_valid"]
    assert observed["junit"]["pr_identity_match"] == expected_match
    oracle = case()
    oracle["expected"].update(exit_code=1, completeness="incomplete")
    oracle["expected"]["junit"] = {"mode": "github", "pr_identity_match": expected_match}
    assert assess(oracle, observed)["ok"]
    oracle["expected"]["junit"]["pr_identity_match"] = "wrong"
    assert any(item["field"] == "junit.pr_identity_match" for item in assess(oracle, observed)["disagreements"])


def test_omitted_incomplete_junit_counts_are_unasserted() -> None:
    text = (
        report()
        + """## Local pytest JUnit report
Source verification: `unverified`; revision binding: `unknown`; run completion: `unknown`.
Policy decision: `not_evaluated`.
**Collection:** incomplete; **Reported outcome:** unknown.
"""
    )
    observed = observe(text, "", 1)
    assert observed["parse_valid"]
    oracle = case()
    oracle["expected"].update(exit_code=1, completeness="incomplete")
    oracle["expected"]["junit"] = {
        "mode": "local",
        "collection_status": "incomplete",
        "reported_outcome": "unknown",
        "source_verification": "unverified",
        "revision_binding": "unknown",
        "run_completion": "unknown",
        "policy_decision": "not_evaluated",
    }
    assert assess(oracle, observed)["ok"]
    with_counts = observe(text + "Observed case rows: cases=0, passed=0, failed=0, error=0, skipped=0.\n", "", 1)
    assert assess(oracle, with_counts)["ok"]
