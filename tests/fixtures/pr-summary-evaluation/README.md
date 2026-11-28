# Unified PR-summary evaluation corpus

This version contains 30 synthetic cases for the public unified PR-summary contract. The expected results were specified from the eight guides listed in `manifest.json`, without consulting implementation, existing tests, evaluator code or evaluation results. The corpus and this contract are frozen before evaluating them.

The cases use controlled overlays on the Evagix source snapshot identified in `cases-v1.json`. They do not represent a random sample of real pull requests, hosted GitHub behavior, or general accuracy on other repositories. No results or performance claims are included here.

## Constructing a case

1. Create a disposable Git snapshot of the identified Evagix commit. Retain files outside the explicit overlay. Do not alter the source checkout or execute inspected project code, scripts, tests, hooks, filters or configuration.
2. Write `defaults.setup.base.write`, then apply the case's `setup.base` maps and record a base commit. Apply `setup.head` and record a distinct head commit, even when the tree is unchanged. The base is the head's sole parent, so the merge base is unambiguous.
3. Apply `setup.worktree` after the head commit without committing it. An omitted map or phase is empty. Within each phase, apply `delete` before `write`; case writes override same-path default writes. Values in `write` are literal UTF-8 file contents. JSON escapes decode normally, including the deliberately binary NUL case. All paths are repository-relative and must stay inside the disposable root.
4. Merge case provider keys over `defaults.provider`. A case `checks` array replaces the default array; arrays are never appended. Use only the specified Evagix PR URL and synthetic numeric identities. Do not send real requests or use credentials.
5. Supply the generated full lowercase base and head commit IDs explicitly. `invocation.expectations`, when present, is the repository-relative base-file argument. An omitted expectations option means inventory mode; do not discover any policy file.
6. `junit.mode` is `none`, `local`, or `archive`. For `local`, write the exact XML as UTF-8 into a task-owned temporary regular file, or select a nonexistent task-owned path when `missing` is true. For `archive`, create an original ZIP with exactly one regular stored member named by `defaults.association.member`; its exact contents are the supplied UTF-8 XML. Use this same ZIP's bytes for digest/size metadata, except for the explicit mismatch modifier. Do not recompress it between metadata creation and parsing.

All temporary commits, files and provider responses are evaluation fixtures. The local production collector, repository readers, JUnit/ZIP parser and Markdown renderer should process them normally; only the HTTP transport is substituted. Block actual network connections. Stubbed transport establishes behavior against these responses, not validation of live GitHub, authentication, execution or artifact provenance.

## Provider recipes

Each check has `id`, `kind`, `revision`, `name`, `producer_id` and `outcome`. Revisions are `head` or `test_merge`; kinds are `check_run` or `commit_status`. IDs distinguish executions. Preserve array order and do not coalesce same-name records. The version-one cases use check runs; commit-status collection is not independently covered.

For check runs, map outcomes to these provider states: `passed` is completed/success; `failed` is completed/failure; `pending` is in_progress with null conclusion; `other` is completed/skipped; `unknown` is completed with null conclusion. `producer_id` is the App ID. Commit-status mappings, if a later corpus uses them, require a new version and explicit recipes rather than runner assumptions.

The PR is open, unmerged and stable across both reads. Its base/head identities match the explicit commits and its base repository is the declared Evagix repository. `test_merge: unavailable` means `mergeable` and `merge_commit_sha` are null; no test-merge endpoint is queried. The reserved `available` value is not used in this version and must not be invented by the runner.

`collection: complete` returns exactly the declared records and matching totals, with no further page. `collection: incomplete` returns the same declared head check-run records but sets `total_count` to one greater than their number, with no next-page link. This is a missing-record condition, not an invented missing-check finding. Other endpoint inventories are complete and empty unless declared checks populate them.

Archive metadata uses the declared run/artifact IDs and a selected attempt of one. Run and attempt statuses are completed. Their conclusions are `run_conclusion` and `attempt_conclusion`, defaulting to success. Repository metadata consistently identifies the same synthetic Evagix base and head repository IDs. The ZIP digest is `sha256:` followed by the exact archive SHA-256; size is its exact byte length. Artifact run ID, repository IDs and provider head revision agree with the run, unless an explicit modifier below says otherwise. Artifacts are unexpired and metadata remains unchanged on repeated reads.

| `provider.association` | Exact change from matching metadata |
| --- | --- |
| `matching` | Exact ZIP digest and size; run and artifact head revision equal the requested head; selected/latest attempt are both one; PR repository identities match. |
| `stale_attempt` | Selected attempt remains one; the current run reports latest attempt two. Both selected-attempt and current-run responses otherwise retain their declared outcomes and stable identity. |
| `revision_mismatch` | Run, selected attempt and artifact provider head revision all equal the generated base commit, while the PR and caller still identify the generated head. Internal artifact/run identity matches. |
| `digest_mismatch` | Provider digest is `sha256:` plus 64 zeroes; provider length and all other identity/revision/currentness fields still match. Assert the created ZIP's actual digest differs from that sentinel. |
| `head_repository_unknown` | The PR's head repository identity is absent/null on both PR reads. Run/artifact metadata remain internally matching and identify the synthetic head repository ID. |

Producing-attempt and actual-tested-revision binding stay unknown in every archive case. Current means latest attempt within the selected run. No case treats it as the latest PR/workflow run.

## Oracle and metrics contract

`expected.findings` is the exact multiset of report-visible advisory finding identities, not merely an expected minimum. Unexpected or duplicate rows are noise. Check IDs are fixture identities but are omitted from expected findings because the combined Markdown does not guarantee a displayed execution ID.

| Semantic label | Identity fields and meaning |
| --- | --- |
| `reference.deleted_target` | `path`, `target`: a supported root-document link to a newly absent regular tracked file. |
| `script.deleted_target` | `path`, `target`: a supported root-document command targeting a newly absent regular tracked file. |
| `test.deleted_file` | `path`: documented `tests.deleted-file` finding. |
| `test.unconditional_skip_added` | `path`, `name`: documented `tests.unconditional-skip-added` finding for the qualified existing test name. |
| `coverage.threshold_lowered` | `path`, `job`, `step`, `before`, `after`: documented `ci.coverage-threshold-lowered` finding. Compare decimal values without binary floating-point rounding. |
| `check.failed`, `check.pending`, `check.other`, `check.unknown` | `kind`, `revision`, `name`, `producer_id`: a non-pass detail row in inventory mode. |
| `expectation.missing`, `expectation.unverified` | `kind`, `revision`, `name`, `producer_id`: an explicit comparison outcome. Candidate check outcomes are not separate inventory findings in comparison mode. |

`eligible_labels` limits per-label precision/recall and clean-negative denominators to questions the case can resolve. Incomplete source areas are excluded; fatal cases have no eligible labels. Incomplete or unavailable check evidence is not a clean negative for missing checks. Exact expected findings, exits and uncertainty assertions still apply to the full case, so exclusion does not excuse a spurious missing-check assertion. Report both eligible-case metrics and whole-case contract conformance. Use an undefined/null value when a metric denominator is zero; never manufacture perfect precision or recall.

`expected.checks` contains inventory `observed_counts` or comparison `expectation_counts`, including hidden passes. `expected.sections` describes the five base inspections only. An in-scope unsupported input can make one inspection incomplete while the others remain visible. It is independent of the presence of findings.

`expected.completeness` is the semantic combined-review result implied by the documented exit contract: complete, incomplete, or error. It is not a guessed field in a standalone JSON schema. Exit zero means all selected evidence completed within scope and selected archive linkage is current/matching, not that checks or tests passed. Exit one preserves a report with incomplete or mismatched/stale evidence. Exit two requires empty combined stdout and a nonempty diagnostic on stderr; its cases are excluded from finding metrics.

`expected.junit.mode` is `local` or `github` (the archive input recipe). Local assertions separate collection, reported outcome, observed row counts and fixed trust fields. Counts use `tests`, `passed`, `failed`, `error`, and `skipped`; they count case rows, not marker events. The unsupported-structure case asserts incomplete collection, unknown outcome and discarded case identity; it leaves the presentation of an empty row summary unspecified. Omitted expected keys are not assertions. Local reports do not bind a revision or prove completion.

GitHub assertions separately describe `archive_binding`, `artifact_run_match`, `revision_match`, `selected_attempt_status`, `pr_identity_match`, run/attempt provider outcomes, fixed trust fields, and XML visibility/outcome. Canonical linkage values are `match`, `mismatch`, and `unknown`; the observer may normalize equivalent displayed wording. `pr_identity_match` refers to the combined report's comparison with PR repository identities. Run/attempt outcomes are `{status, conclusion}` objects. Null XML outcome/counts with `counts_visible: false` means no accepted XML result is displayed, not zero tests. A known revision mismatch or stale attempt may retain XML counts when archive/run and PR identity match. Digest mismatch or unknown PR repository identity cannot publish those counts.

`expected.visibility` asserts that all five advisory sections are present when a report is returned, passed inventory/expectation rows are hidden, `forbidden_literals` never appear, and any displayed `literal_only` values cannot become active Markdown or HTML. Passing candidates retained to explain an unverified expectation are not independently passed expectation rows. Literal-only values must be represented as literal display text, allowing documented escaping. These are semantic privacy and rendering checks, not assertions of incidental prose. The `ghp_` fixture is deliberately synthetic, not a credential. Names, bodies and path markers in these files contain no private data. Archive cases prohibit original case names and failure details even when XML counts are visible.

`expected.test_rename_candidates`, when present, requires the corresponding old/new paths to remain visible as a rename diagnostic, without a deleted-test finding.

## Coverage and limits

The categories cover clean inventory/local input, repaired instructions, old breakage and excluded syntax, worktree isolation, concurrent findings, exact renames, excluded/new skip declarations, existing skip reasons, increased coverage, incomplete documents/tests/coverage, caller expectations, incomplete inventories, unavailable merge evidence, base-file precedence, malformed/missing input, local failed/skipped/empty/inconsistent XML, privacy, unsupported XML, matching archives, stale attempts, revision mismatch, digest mismatch, and missing PR identity.

This bounded corpus does not independently cover commit statuses, available test-merge endpoints, every supported interpreter/marker/YAML form, all resource-limit edges, hostile Git object graphs, ambiguous merge bases, missing Git objects, transport failures, pagination races, corrupt or malicious ZIP variants, every credential pattern, all rendering limits, all matrix shards, actual tested-code provenance, or real hosted CI. Cases below resource limits are not capacity benchmarks. Timings measure only this local fixture workload and must state the harness, machine, repetition/warmup policy and distribution; they are not network or production latency claims.

## Freeze and reuse

`manifest.json` records the exact-byte SHA-256 and length of this contract and `cases-v1.json`, plus the source-document hashes and source commit. Verify the manifest before every run. The manifest intentionally does not hash itself; record its SHA-256 alongside run evidence if a single freeze identifier is needed.

Do not edit expected labels after seeing evaluator outcomes. Investigate disagreements as possible product, harness, oracle or specification issues, preserving this version and its results. Any justified oracle correction belongs in a separately versioned corpus with its rationale and new digests, not an in-place change that retroactively improves metrics. This corpus makes no assertion that an evaluation has passed.
