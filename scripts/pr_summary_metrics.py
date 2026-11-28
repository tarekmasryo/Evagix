"""Independent observations and synthetic-corpus metrics for PR Markdown reports.

This module deliberately imports no Evagix implementation. Only rendered stdout,
stderr, and the process exit status are evidence. Findings remain a multiset;
duplicate rows are extra predictions. Inventory check IDs are not observable in
the public Markdown and are consequently not an identity field here.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from typing import Any

_HEADINGS = {
    "## Evagix PR checks": "checks",
    "## Deleted-file reference review": "references",
    "## Deleted-script instruction review": "scripts",
    "## Test change review": "tests",
    "## CI coverage threshold review": "coverage",
    "## Local pytest JUnit report": "junit_local",
    "## GitHub-associated JUnit report": "junit_github",
}
_BASE_SECTIONS = ("checks", "references", "scripts", "tests", "coverage")
_CHECK_STATES = ("passed", "failed", "pending", "other", "unknown")
_EXPECTATION_STATES = ("passed", "failed", "pending", "missing", "unverified")
_LABEL_SECTIONS = {
    "reference": "references",
    "script": "scripts",
    "test": "tests",
    "coverage": "coverage",
    "check": "checks",
    "expectation": "checks",
}
_TEST_CODES = {
    "tests.deleted-file": "test.deleted_file",
    "tests.unconditional-skip-added": "test.unconditional_skip_added",
}


def _spans(text: str) -> list[tuple[int, int, str]]:
    """Read paired inline-code runs without splitting embedded backticks."""
    runs = list(re.finditer(r"`+", text))
    spans = []
    index = 0
    while index < len(runs):
        opening = runs[index]
        closing_index = next((i for i in range(index + 1, len(runs)) if len(runs[i][0]) == len(opening[0])), None)
        if closing_index is None:
            index += 1
            continue
        closing = runs[closing_index]
        value = text[opening.end() : closing.start()]
        if value.startswith(" ") and value.endswith(" ") and value.strip():
            value = value[1:-1]
        spans.append((opening.start(), closing.end(), value))
        index = closing_index + 1
    return spans


def _line(text: str) -> tuple[str, list[str]]:
    parts, values, offset = [], [], 0
    for start, end, value in _spans(text):
        parts.extend((text[offset:start], "{" + str(len(values)) + "}"))
        values.append(value)
        offset = end
    parts.append(text[offset:])
    return "".join(parts), values


def _location(value: str) -> dict[str, Any]:
    match = re.fullmatch(r"(.+):(\d+):(\d+)", value)
    return {"path": match[1], "line": int(match[2]), "column": int(match[3])} if match else {"path": value}


def _status(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, re.MULTILINE)
    return match[1] if match else None


def _counts(line: str, states: tuple[str, ...], separator: str = ":") -> dict[str, int] | None:
    found = re.findall(r"\b([a-z_]+)" + re.escape(separator) + r"\s*(\d+)\b", line)
    if Counter(key for key, _ in found) != Counter(states):
        return None
    return {key: int(value) for key, value in found}


def _parse_checks(text: str, observation: dict[str, Any]) -> dict[str, Any]:
    errors, findings = observation["parse_errors"], observation["findings"]
    mode = "expectations" if "### Expected checks" in text.splitlines() else "inventory"
    counts = Counter({state: 0 for state in (_EXPECTATION_STATES if mode == "expectations" else _CHECK_STATES)})
    revision = None
    summaries = 0
    details = Counter()
    for raw in text.splitlines():
        template, values = _line(raw)
        if raw == "### Head checks":
            revision = "head"
        elif raw == "### Test-merge checks":
            revision = "test_merge"
        if (mode == "inventory" and raw.startswith("Inventory:")) or (
            mode == "expectations" and raw.startswith("passed:")
        ):
            parsed = _counts(raw, _CHECK_STATES if mode == "inventory" else _EXPECTATION_STATES)
            if parsed is None:
                errors.append("checks: malformed count summary")
            else:
                counts.update(parsed)
                summaries += 1
        detail = re.match(r"^- \*\*([a-z_]+)\*\* — ", template)
        if not detail:
            continue
        state = detail[1]
        states = _CHECK_STATES if mode == "inventory" else _EXPECTATION_STATES
        if state not in states:
            errors.append("checks: unknown detail outcome")
            continue
        if mode == "inventory":
            shape = r"^- \*\*[a-z_]+\*\* — \{0\}; kind: \{1\}; producer: \{2\} \(ID: \{3\}\); status: \{4\}; conclusion: \{5\}\.$"
            valid = re.fullmatch(shape, template) is not None and len(values) == 6 and revision is not None
            identity = (
                {"name": values[0], "kind": values[1], "producer_id": values[3], "revision": revision} if valid else {}
            )
        else:
            shape = r"^- \*\*[a-z_]+\*\* — \{0\}; scope: \{1\}; kind: \{2\}; producer ID: \{3\}\.$"
            valid = re.fullmatch(shape, template) is not None and len(values) == 4
            identity = (
                {"name": values[0], "revision": values[1], "kind": values[2], "producer_id": values[3]} if valid else {}
            )
        if not valid:
            errors.append("checks: malformed detail row")
            continue
        details[state] += 1
        if state == "passed":
            observation["visibility"]["passing_check_details"] = True
        else:
            prefix = "check" if mode == "inventory" else "expectation"
            findings.append({"label": f"{prefix}.{state}", **identity})
    if not summaries:
        errors.append("checks: missing count summary")
    for state in counts:
        if state != "passed" and details[state] != counts[state]:
            errors.append(f"checks: {state} count does not match visible rows")
    if mode == "inventory" and not all(
        heading in text.splitlines() for heading in ("### Head checks", "### Test-merge checks")
    ):
        errors.append("checks: missing revision inventory")
    return {
        "mode": mode,
        "observed_counts" if mode == "inventory" else "expectation_counts": dict(counts),
    }


def _parse_findings(section: str, text: str, observation: dict[str, Any]) -> None:
    findings, errors = observation["findings"], observation["parse_errors"]
    start_count = len(findings)
    previous: dict[str, Any] | None = None
    source: dict[str, Any] | None = None
    for raw in text.splitlines():
        template, values = _line(raw)
        if section in {"references", "scripts"}:
            if template == "- Source: {0}":
                if source is not None:
                    errors.append(f"{section}: source has no target")
                source = _location(values[0])
            target = "  - Deleted target: {0}" if section == "references" else "  - Removed script target: {0}"
            if template == target:
                if source is None:
                    errors.append(f"{section}: target has no source")
                else:
                    label = "reference.deleted_target" if section == "references" else "script.deleted_target"
                    findings.append({"label": label, **source, "target": values[0]})
                    source = None
        elif section == "tests":
            if template.startswith("- {0}: {1} ("):
                code = values[0]
                match = re.match(r"^- \{0\}: \{1\} \(([^)]+)\)\. ", template)
                if code not in _TEST_CODES or match is None:
                    errors.append("tests: unknown or malformed finding")
                    previous = None
                else:
                    previous = {"label": _TEST_CODES[code], **_location(values[1]), "revision": match[1]}
                    findings.append(previous)
            elif template.startswith("  - Test: {0}; previous declaration: {1}"):
                if previous is None or previous["label"] != "test.unconditional_skip_added":
                    errors.append("tests: test identity has no skip finding")
                else:
                    previous["name"] = values[0]
            elif template.startswith("- Rename candidate: {0} -> {1} ("):
                observation["test_rename_candidates"].append({"old_path": values[0], "new_path": values[1]})
        elif section == "coverage":
            if template.startswith("- {0}: {1} (head)."):
                match = re.search(r"decreased from ([\d.]+)% to ([\d.]+)%\.$", template)
                if match is None or values[0] != "ci.coverage-threshold-lowered":
                    errors.append("coverage: unknown or malformed finding")
                    previous = None
                else:
                    previous = {
                        "label": "coverage.threshold_lowered",
                        **_location(values[1]),
                        "before": match[1],
                        "after": match[2],
                        "revision": "head",
                    }
                    findings.append(previous)
            elif template.startswith("  - Job: {0}; step "):
                if previous is None or len(values) != 3:
                    errors.append("coverage: declaration identity has no finding")
                else:
                    previous.update(job=values[0], step=values[1])
    if source is not None:
        errors.append(f"{section}: source has no target")
    if section in {"references", "scripts", "tests"}:
        declared = _status(text, r"\*\*Findings:\*\* (\d+)\.")
        if declared is None or int(declared) != len(findings) - start_count:
            errors.append(f"{section}: finding count missing or inconsistent")
    else:
        compared = _status(text, r"\*\*Comparable declarations:\*\* (\d+)\.")
        if compared is None:
            errors.append("coverage: comparable declaration count missing")
    for finding in findings[start_count:]:
        if finding["label"] == "test.unconditional_skip_added" and "name" not in finding:
            errors.append("tests: skip finding lacks test identity")
        if finding["label"] == "coverage.threshold_lowered" and "job" not in finding:
            errors.append("coverage: finding lacks job and step identity")


def _parse_junit(text: str, mode: str, observation: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"mode": mode, "counts": None, "reported_outcome": None, "counts_visible": False}
    # Match display labels only outside inline-code contents.
    fields = {
        "Source verification": "source_verification",
        "revision binding": "revision_binding",
        "run completion": "run_completion",
        "Policy decision": "policy_decision",
        "Collection": "collection_status",
        "Archive digest binding": "archive_binding",
        "artifact/run match": "artifact_run_match",
        "revision match": "revision_match",
        "currentness": "selected_attempt_status",
        "Artifact-producing attempt": "artifact_attempt_binding",
        "tested revision": "tested_revision_binding",
        "execution verification": "execution_verification",
        "PR repository identity": "repository_identity",
        "head repository identity": "head_repository_identity",
        "reported outcome": "reported_outcome",
        "XML collection": "xml_collection_status",
    }
    for raw in text.splitlines():
        template, values = _line(raw)
        for display, field in fields.items():
            match = re.search(r"(?:^|; )" + re.escape(display) + r": \{(\d+)\}", template)
            if match:
                value = values[int(match[1])]
                if field in {"archive_binding", "artifact_run_match", "revision_match"}:
                    value = {"matched": "match", "mismatched": "mismatch"}.get(value, value)
                result[field] = value
        local = re.fullmatch(r"\*\*Collection:\*\* ([a-z_]+); \*\*Reported outcome:\*\* ([a-z_]+)\.", raw)
        if local:
            result.update(collection_status=local[1], reported_outcome=local[2])
        if raw.startswith("Observed case rows: "):
            counts = _counts(raw, ("cases", "passed", "failed", "error", "skipped"), "=")
            # The frozen oracle names observed rows "tests"; the public report
            # calls these "cases". Neither name implies full-suite execution.
            if counts is not None:
                counts["tests"] = counts.pop("cases")
            result["counts"] = counts
            result["counts_visible"] = True
            if counts is None or counts["tests"] != sum(
                counts[key] for key in ("passed", "failed", "error", "skipped")
            ):
                observation["parse_errors"].append("junit: malformed case counts")
        for display, field in (("Run state", "run_outcome"), ("Selected attempt state", "attempt_outcome")):
            if template == display + ": {0}; conclusion: {1}.":
                result[field] = {"status": values[0], "conclusion": values[1]}
        if re.match(r"^- \*\*passed\*\*:", raw):
            observation["visibility"]["passing_test_details"] = True
    if result.get("collection_status") not in {"complete", "incomplete"}:
        observation["parse_errors"].append("junit: missing or unknown collection status")
    required = (
        ("source_verification", "revision_binding", "run_completion", "policy_decision")
        if mode == "local"
        else (
            "archive_binding",
            "artifact_run_match",
            "revision_match",
            "selected_attempt_status",
            "artifact_attempt_binding",
            "tested_revision_binding",
            "execution_verification",
            "policy_decision",
            "repository_identity",
            "head_repository_identity",
        )
    )
    for field in required:
        if field not in result:
            observation["parse_errors"].append(f"junit: missing {field}")
    if mode == "github":
        identities = (result.get("repository_identity"), result.get("head_repository_identity"))
        result["pr_identity_match"] = (
            "mismatch" if "mismatch" in identities else "match" if identities == ("match", "match") else "unknown"
        )
    if mode == "local" and result.get("collection_status") == "complete" and not result["counts_visible"]:
        observation["parse_errors"].append("junit: local case counts missing")
    return result


def observe(stdout: str, stderr: str, exit_code: int) -> dict[str, Any]:
    """Extract visible facts, retaining parse failures instead of assuming clean."""
    observation: dict[str, Any] = {
        "exit_code": exit_code,
        "stdout": "report" if stdout.strip() else "empty",
        "stdout_text": stdout,
        "stderr_text": stderr,
        "completeness": "error",
        "sections": {},
        "findings": [],
        "checks": None,
        "junit": None,
        "test_rename_candidates": [],
        "parse_errors": [],
        "visibility": {"all_advisory_sections": False, "passing_check_details": False, "passing_test_details": False},
        "fatal_partial_stdout": exit_code >= 2 and bool(stdout),
    }
    if not stdout.strip():
        observation["parse_errors"].append("report: empty stdout")
        observation["parse_valid"] = False
        return observation
    sections: dict[str, list[str]] = {}
    selected: str | None = None
    for raw in stdout.splitlines():
        if raw.startswith("## "):
            selected = _HEADINGS.get(raw)
            if selected is None:
                observation["parse_errors"].append("report: unknown section heading")
            elif selected in sections:
                observation["parse_errors"].append(f"report: duplicate {selected} section")
            else:
                sections[selected] = []
        if selected is not None:
            sections[selected].append(raw)
    for section in _BASE_SECTIONS:
        if section not in sections:
            observation["parse_errors"].append(f"report: missing {section} section")
            continue
        body = "\n".join(sections[section])
        pattern = (
            r"^Collection: \*\*(complete|incomplete)\*\*;"
            if section == "checks"
            else r"^\*\*Inspection:\*\* (complete|incomplete) within this scope\."
        )
        completeness = _status(body, pattern)
        if completeness is None:
            observation["parse_errors"].append(f"{section}: missing or unknown completeness")
        else:
            observation["sections"][section] = completeness
        if section == "checks":
            observation["checks"] = _parse_checks(body, observation)
        else:
            _parse_findings(section, body, observation)
    junit_sections = [key for key in sections if key.startswith("junit_")]
    if len(junit_sections) > 1:
        observation["parse_errors"].append("report: conflicting JUnit modes")
    elif junit_sections:
        selected = junit_sections[0]
        observation["junit"] = _parse_junit("\n".join(sections[selected]), selected[6:], observation)
    observation["visibility"]["all_advisory_sections"] = all(section in sections for section in _BASE_SECTIONS)
    observation["parse_valid"] = not observation["parse_errors"]
    if observation["parse_valid"]:
        complete = all(value == "complete" for value in observation["sections"].values())
        junit = observation["junit"]
        if junit is not None:
            complete = complete and junit["collection_status"] == "complete"
            if junit["mode"] == "github":
                complete = (
                    complete
                    and all(
                        junit.get(field) == "match"
                        for field in (
                            "archive_binding",
                            "artifact_run_match",
                            "revision_match",
                            "repository_identity",
                            "head_repository_identity",
                        )
                    )
                    and junit.get("selected_attempt_status") == "current"
                )
        observation["completeness"] = "complete" if complete else "incomplete"
    return observation


def _normalized(key: str, value: Any) -> Any:
    if key in {"before", "after"}:
        try:
            return Decimal(str(value))
        except InvalidOperation:
            return value
    return str(value) if key == "producer_id" else value


def _matches(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    return all(
        key in actual and _normalized(key, value) == _normalized(key, actual[key])
        for key, value in expected.items()
        if not (key == "id" and expected.get("label", "").startswith("check."))
    )


def _match_findings(expected: list[dict[str, Any]], actual: list[dict[str, Any]]) -> tuple[list, list, list]:
    """Maximum one-to-one matching also handles partially specified identities."""
    assigned: dict[int, int] = {}

    def place(index: int, seen: set[int]) -> bool:
        for candidate, prediction in enumerate(actual):
            if candidate in seen or not _matches(expected[index], prediction):
                continue
            seen.add(candidate)
            if candidate not in assigned or place(assigned[candidate], seen):
                assigned[candidate] = index
                return True
        return False

    for index in range(len(expected)):
        place(index, set())
    matched_expected = set(assigned.values())
    return (
        [{"expected": expected[index], "actual": actual[candidate]} for candidate, index in sorted(assigned.items())],
        [item for index, item in enumerate(expected) if index not in matched_expected],
        [item for index, item in enumerate(actual) if index not in assigned],
    )


def _compare(expected: Any, actual: Any, field: str, disagreements: list[dict[str, Any]]) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key, value in expected.items():
            _compare(value, actual.get(key), f"{field}.{key}" if field else key, disagreements)
    elif expected != actual:
        disagreements.append({"field": field, "expected": expected, "actual": actual})


def _display_literal(value: str) -> str:
    return "".join(
        json.dumps(char, ensure_ascii=True)[1:-1] if ord(char) < 32 or char in "\u007f\u2028\u2029" else char
        for char in value
    )


def _literal_only(text: str, value: str) -> bool:
    needle = _display_literal(value)
    if not needle:
        return False
    found = False
    for line in text.splitlines():
        spans = _spans(line)
        for match in re.finditer(re.escape(needle), line):
            found = True
            if not any(start <= match.start() and match.end() <= end for start, end, _ in spans):
                return False
    return found


def assess(case: dict[str, Any], observation: dict[str, Any]) -> dict[str, Any]:
    """Compare one frozen oracle with visible evidence, including exact misses."""
    expected = case["expected"]
    disagreements: list[dict[str, Any]] = []
    for key in ("exit_code", "stdout", "completeness", "sections", "checks", "junit"):
        if key in expected:
            _compare(expected[key], observation.get(key), key, disagreements)
    if expected.get("stdout") == "report" and not observation["parse_valid"]:
        disagreements.append({"field": "parse_errors", "expected": [], "actual": observation["parse_errors"]})
    if expected.get("stdout") == "empty" and not observation["stderr_text"].strip():
        disagreements.append({"field": "stderr", "expected": "nonempty diagnostic", "actual": "empty"})
    if expected.get("stdout") == "empty" and observation["stdout_text"]:
        disagreements.append(
            {"field": "stdout_bytes", "expected": 0, "actual": len(observation["stdout_text"].encode("utf-8"))}
        )
    visibility = expected.get("visibility", {})
    for key in ("all_advisory_sections", "passing_check_details", "passing_test_details"):
        if key in visibility:
            _compare(visibility[key], observation["visibility"].get(key), f"visibility.{key}", disagreements)
    output = observation["stdout_text"]
    for key in ("required_literals", "forbidden_literals", "literal_only"):
        for value in visibility.get(key, []):
            inspected_output = output + observation["stderr_text"] if key == "forbidden_literals" else output
            present = value in inspected_output
            valid = (
                _literal_only(output, value)
                if key == "literal_only"
                else present
                if key == "required_literals"
                else not present
            )
            if not valid:
                disagreements.append(
                    {
                        "field": f"visibility.{key}",
                        "expected": value,
                        "actual": "missing or not literal" if key == "literal_only" else present,
                    }
                )
    if "test_rename_candidates" in expected:
        wanted = Counter(json.dumps(item, sort_keys=True) for item in expected["test_rename_candidates"])
        found = Counter(json.dumps(item, sort_keys=True) for item in observation["test_rename_candidates"])
        if wanted != found:
            _compare(
                expected["test_rename_candidates"],
                observation["test_rename_candidates"],
                "test_rename_candidates",
                disagreements,
            )
    matched, missing, unexpected = _match_findings(expected.get("findings", []), observation["findings"])
    if missing:
        disagreements.append({"field": "missing_findings", "expected": missing, "actual": []})
    if unexpected:
        disagreements.append({"field": "unexpected_findings", "expected": [], "actual": unexpected})
    labels = set(expected.get("eligible_labels", []))
    per_label = {}
    for label in sorted(labels):
        section = _LABEL_SECTIONS.get(label.split(".", 1)[0])
        negative = not any(item["label"] == label for item in expected.get("findings", []))
        evaluable = (
            expected.get("stdout") == "report"
            and observation["parse_valid"]
            and observation["exit_code"] == (0 if observation["completeness"] == "complete" else 1)
            and expected.get("sections", {}).get(section) == "complete"
            and observation["sections"].get(section) == "complete"
        )
        per_label[label] = {
            "eligible": True,
            "tp": sum(pair["expected"]["label"] == label for pair in matched),
            "fp": sum(item["label"] == label for item in unexpected),
            "fn": sum(item["label"] == label for item in missing),
            "negative_case": negative,
            "negative_evaluable": negative and evaluable,
        }
    incorrect_complete = expected.get("exit_code") in {1, 2} and observation["exit_code"] == 0
    fatal_partial = observation["fatal_partial_stdout"]
    if fatal_partial:
        disagreements.append({"field": "fatal_partial_stdout", "expected": False, "actual": True})
    return {
        "ok": not disagreements,
        "disagreements": disagreements,
        "matched_findings": matched,
        "missing_findings": missing,
        "unexpected_findings": unexpected,
        "per_label": per_label,
        "parse_valid": observation["parse_valid"],
        "incorrect_complete_exit": incorrect_complete,
        "fatal_partial_stdout": fatal_partial,
    }


def proportion(numerator: int, denominator: int) -> dict[str, Any]:
    """Return a proportion and Wilson 95% interval, never a fabricated zero."""
    if not 0 <= numerator <= denominator:
        raise ValueError("A proportion requires 0 <= numerator <= denominator.")
    if denominator == 0:
        return {"numerator": numerator, "denominator": denominator, "value": None, "wilson95": None}
    value = numerator / denominator
    z = 1.959963984540054
    scale = 1 + z * z / denominator
    center = (value + z * z / (2 * denominator)) / scale
    margin = z * math.sqrt(value * (1 - value) / denominator + z * z / (4 * denominator * denominator)) / scale
    return {
        "numerator": numerator,
        "denominator": denominator,
        "value": value,
        "wilson95": [max(0.0, center - margin), min(1.0, center + margin)],
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate one assessment per synthetic case, never timing repetitions."""
    totals: dict[str, Counter] = {}
    disagreements = []
    for row in rows:
        assessment = row["assessment"]
        if not assessment["ok"]:
            disagreements.append({"id": row["id"], "disagreements": assessment["disagreements"]})
        for label, result in assessment["per_label"].items():
            if not result["eligible"]:
                continue
            counts = totals.setdefault(label, Counter())
            counts.update({key: result[key] for key in ("tp", "fp", "fn")})
            counts["eligible_cases"] += 1
            if result["negative_case"]:
                counts["negative_cases"] += 1
                if result["negative_evaluable"]:
                    counts["evaluated_negative_cases"] += 1
                    counts["false_positive_cases" if result["fp"] else "true_negative_cases"] += 1
                else:
                    counts["unavailable_negative_cases"] += 1
    per_label = {}
    for label, counts in sorted(totals.items()):
        tp, fp, fn = (counts[key] for key in ("tp", "fp", "fn"))
        per_label[label] = {
            **{
                key: counts[key]
                for key in (
                    "tp",
                    "fp",
                    "fn",
                    "eligible_cases",
                    "negative_cases",
                    "evaluated_negative_cases",
                    "unavailable_negative_cases",
                    "false_positive_cases",
                    "true_negative_cases",
                )
            },
            "precision": proportion(tp, tp + fp),
            "recall": proportion(tp, tp + fn),
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            "false_positive_rate": proportion(counts["false_positive_cases"], counts["evaluated_negative_cases"]),
        }
    assessments = [row["assessment"] for row in rows]
    return {
        "scope": "Frozen synthetic cases only; not an estimate of production prevalence or accuracy. Wilson intervals summarize case or finding proportions, not independent real-world samples.",
        "case_count": len(rows),
        "agreement": proportion(sum(item["ok"] for item in assessments), len(rows)),
        "incorrect_complete_exits": sum(item["incorrect_complete_exit"] for item in assessments),
        "fatal_partial_stdout_cases": sum(item["fatal_partial_stdout"] for item in assessments),
        "false_positive_instances": sum(len(item["unexpected_findings"]) for item in assessments),
        "per_label": per_label,
        "disagreements": disagreements,
    }
