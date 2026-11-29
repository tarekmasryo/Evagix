# Local PR-summary evaluation

The [post-fix rerun](#rerun-after-the-underscore-prefix-fix) matched all 30 cases
without changing the corpus. The original result below remains the baseline.

The first valid integrated evaluation matched **29 of 30 frozen synthetic cases**.
One local-JUnit privacy case exposed a credential-redaction gap. No product code
or expected result was changed to obtain these measurements. The result is a
bounded contract evaluation, not a claim of production accuracy or release readiness.

The [machine-readable result](../evaluations/pr-summary-v1.json) includes per-label
denominators, descriptive Wilson intervals, timing distributions, case outcomes,
and the identities of prior invalid harness attempts. The frozen cases and their
specification are in `tests/fixtures/pr-summary-evaluation/` in the source checkout.

## Reproduce locally

Run from a development checkout with Git, Python 3.11 or newer, and the source
commit recorded in the corpus available in local history:

The v1 manifest also verifies the exact documentation bytes used to define its
expectations. Use an isolated checkout of
`d42c4494bbe0c306998134c8adb29fc414cf0297` to reproduce this frozen evaluation
with the redaction and context fixes. Later documentation updates, including CI
pin changes, intentionally fail that setup check; they are not product failures.
Keep existing work intact and do not edit the frozen manifest to accept them.

```bash
python -m scripts.evaluate_pr_summary --output build/pr-summary-evaluation-run --repeats 3
```

This is a development script, not an installed Evagix command. The output directory
must not already exist. Exit `0` means all case expectations and harness invariants
matched; `1` means a disagreement; `2` means invalid setup or a runner failure.
The original baseline returned `1` because of case E19. The post-fix version returns
`0`; both results are retained separately rather than replacing the baseline.

The runner preserves each sample's stdout, stderr, exit code, duration, and audit
trace. It saves the first observation and assessment before subsequent repetitions.
Timeouts retain partial output and are harness failures, not clean product results.
Raw evidence stays in the ignored output directory; the checked-in JSON contains
only aggregate metrics and case identifiers, without local machine paths.

## What is exercised

Thirty new cases were authored from the public guides without consulting the
implementation, existing tests, runner, or observed output. Expectations and source
documents were hashed before the first invocation. Cases use controlled overlays on
the tracked Evagix source snapshot at:

```text
2d29510c3c4fd3ebc75b438e3ddd7ac831754902
```

Each case has local base/head commits. The actual CLI entry point, Git snapshot
readers, HTTP-response decoding and collectors, XML/ZIP readers, and Markdown
renderer process the inputs. Only the HTTP opener is replaced with declared local
provider responses. Real network connections and non-Git subprocesses are blocked
in the worker, credentials and user Git configuration are omitted from its
environment, and repository state is compared before and after inspection. These
checks are process instrumentation, not an operating-system sandbox.

The cases include healthy repositories, repaired instructions, simultaneous
findings, rename and conditional-skip exclusions, working-tree isolation, base-file
expectations, incomplete inventories, unavailable merge evidence, malformed
documents, failed/skipped/empty/inconsistent JUnit, stale attempts, mismatched
revisions/digests, and unknown PR repository identity. Synthetic privacy markers
are used instead of real credentials.

The observer compares public output and exit status with exact expected finding
identities and counts. Duplicated or unexpected findings count as noise. A fatal,
unparseable, or incomplete section cannot count as a healthy negative. Completeness,
test outcomes, evidence linkage, and privacy assertions are checked separately.

## Observed results

Measured on 2026-11-29, on one Windows development host with Python 3.11.9 and
Git 2.55.0.windows.3. The evaluated runtime source was unchanged from the commit
above. Fingerprints of the runtime and evaluation implementation are in the JSON.

| Measurement | Result |
| --- | --- |
| Full case agreement | 29/30 |
| Advisory finding identities matched | 18/18 across 11 semantic labels |
| Unexpected or duplicated findings | 0 |
| Missing expected advisory findings | 0 |
| Incorrect complete exit for incomplete/fatal input | 0 |
| Partial stdout for fatal inputs | 0 |
| Repeat stability | Identical exit/stdout/stderr for all 30 cases, three invocations each |
| Inspected repository state | Unchanged in all 30 cases |
| Real network, non-Git execution, or repository-write attempts observed by instrumentation | 0 |

The product returned exit `0` for 17 cases, `1` for 10, and `2` for 3, matching
the completeness/error contract. Complete reports can still contain failed tests
or advisory findings. All 90 invocations are timing samples; accuracy denominators
count each of the 30 cases once.

Finding metrics do **not** absorb the privacy failure into an otherwise perfect
finding score. E19 fails the full-case result. In particular, matching all 18
advisory findings does not mean that the report is safe in every tested respect.

| Semantic label | TP | FP | FN | Evaluable negative cases |
| --- | ---: | ---: | ---: | ---: |
| `check.failed` | 2 | 0 | 0 | 20 |
| `check.other` | 1 | 0 | 0 | 21 |
| `check.pending` | 1 | 0 | 0 | 21 |
| `check.unknown` | 1 | 0 | 0 | 21 |
| `coverage.threshold_lowered` | 1 | 0 | 0 | 25 |
| `expectation.missing` | 2 | 0 | 0 | 1 |
| `expectation.unverified` | 3 | 0 | 0 | 2 |
| `reference.deleted_target` | 3 | 0 | 0 | 23 |
| `script.deleted_target` | 2 | 0 | 0 | 24 |
| `test.deleted_file` | 1 | 0 | 0 | 25 |
| `test.unconditional_skip_added` | 1 | 0 | 0 | 25 |

Precision is `TP / (TP + FP)` and recall is `TP / (TP + FN)` for each eligible
label. False-positive rate uses evaluable negative cases, not all findings or all
cases. These point ratios are based on very few positive examples: several labels
have only one. The descriptive Wilson interval for overall agreement is
83.33%–99.41%; the synthetic, correlated cases are not a random field sample, so
this interval is not a production-accuracy guarantee.

### Confirmed privacy finding

E19 places a synthetic GitHub-token-shaped marker immediately after an underscore
inside a failed test's name. The local-JUnit section displays the marker unchanged.
The shared redaction pattern requires a leading regex word boundary; the underscore
is also a word character, so this occurrence is missed.

This is a redaction defect in untrusted display data, not evidence that an actual
credential was exposed. The dedicated case uses fabricated input. The archive-based
summary cases, which suppress original test identities, matched their expectations.
The failure and original expectations remain recorded; a focused fix and regression
coverage should precede reliance on credential removal from such names.

The bounded underscore-prefix case is addressed by the fix recorded below; the
original observation is retained as evidence of the defect before that change.

### Noise and report size

No extra advisory rows appeared. Passed check/test details were hidden where the
contract requires it. The first outputs, including three empty fatal outputs,
had a median size of 4,204.5 bytes / 107.5 lines and a p95 of 5,654 bytes / 129 lines.
These are output-size measures, not a usability study. A report can contain no
false positives and still require too much reading; this evaluation does not measure
human review time or perceived noise.

### Performance

| Invocation group | Samples | Median | p95, nearest rank | Maximum |
| --- | ---: | ---: | ---: | ---: |
| All invocations | 90 | 0.806 s | 0.931 s | 1.047 s |
| First observation per case | 30 | 0.809 s | 0.937 s | 0.938 s |
| Later repetitions | 60 | 0.800 s | 0.910 s | 1.047 s |
| Cases expected to produce complete reports | 51 | 0.829 s | 0.937 s | 1.047 s |

Timing includes fresh process startup, CLI inspection, local fixture-response
handling, and captured output. Fixture construction is excluded. Processes are
fresh but share operating-system caches; there was no cold-cache procedure or
standardized hardware/load profile. These numbers do not measure GitHub network
latency, hosted CI, large-repository capacity, or performance on other systems.

## Integrity and limitations

The frozen manifest SHA-256 is:

```text
2d189d2114e87d59cefb62ba63eb10b0d7f0b850c2e0b8da0ad5bacf4d2d2e7d
```

Before the valid run, one attempt stopped during fixture setup because isolated Git
configuration exposed checkout ownership restrictions. A second attempt reached
the worker but its audit hook incorrectly blocked Git on Windows, where the
`Popen` event reports `executable=None`. Both attempts were preserved and excluded
from valid product/performance measurements. The corrections changed only the
harness, with regression tests; the corpus and runtime remained unchanged.

The checked-in result is the first valid run after those harness repairs. No
output-driven oracle changes or production fixes were made. Once used to guide
repairs, these cases become regression evidence; subsequent independent accuracy
claims require a new held-out set.

This evaluation does not independently cover live GitHub authentication, hosted
runner behavior, commit statuses, available test-merge inventories, every supported
syntax, transport races, all resource limits, every hostile archive, execution
provenance, task completion, or effectiveness compared with an existing CI setup.
No external repository was inspected. No claim of general precision/recall, security,
user value, or readiness to merge follows from this result.

## Validation of the original evaluation addition

Before the runtime fix, on the local Windows/Python 3.11.9 environment, `compileall`, Ruff lint and format
checks, and mypy passed. The full pytest suite completed with **3,560 passed and
37 skipped**, with branch coverage of **91.65%** against the 80% gate. Wheel and
sdist builds and `twine check --strict` passed; neither archive contained local
evaluation fixtures or raw reports. The runtime, CLI, schemas, dependencies, and
CI workflow were not modified.

The documentation navigation and result links were checked locally. A MkDocs site
build was not run because MkDocs was not installed in this environment. No hosted
CI or additional operating-system run was performed for this evaluation addition.
These development checks do not change the recorded 29/30 evaluation outcome.

## Rerun after the underscore-prefix fix

On 2026-11-29 the GitHub credential pattern was changed to accept an immediately
preceding underscore as an additional boundary. The existing token shapes,
minimum lengths, trailing boundary, and handling of other preceding word characters
were retained. No CLI, schema, dependency, or CI workflow change was made.

New regression tests first produced **16 failures and 8 passes** against the
unmodified runtime. The failures covered all six supported GitHub prefixes,
local JUnit text/JSON identities, and both modes of the combined summary. The
passing negative cases protect short placeholders, unsupported prefixes, and
non-underscore word-character prefixes. After the fix, the targeted suites passed
with **257 passed and 2 skipped**, plus **2 passed** combined-summary regressions.

The [post-fix result](../evaluations/pr-summary-v1-token-fix.json) records a fresh
runtime fingerprint and references the unchanged baseline result by digest. The
manifest, all case expectations, evaluator scripts, and original result were
preserved. The fixture source revision remains the same; the measured runtime is
that base plus the recorded change to `evagix/security/redaction.py`.

| Measurement | Baseline | Post-fix rerun |
| --- | ---: | ---: |
| Whole-case agreement | 29/30 | 30/30 |
| Advisory finding identities matched | 18/18 | 18/18 |
| Unexpected findings / missing expected findings | 0 / 0 | 0 / 0 |
| Incorrect complete exits | 0 | 0 |
| Stable repetitions | 30/30 cases | 30/30 cases |
| Median invocation time | 0.806 s | 0.956 s |
| p95 invocation time, nearest rank | 0.931 s | 1.656 s |
| Maximum invocation time | 1.047 s | 2.306 s |

Both evaluations used three invocations per case, or 90 timing samples. Comparing
the saved observations shows that only E19's displayed text changed: the synthetic
credential was replaced by the redaction marker. Outcomes, counts, completeness,
other report observations, and repository state were unchanged. No forbidden
operation or unexpected fixture request was observed by the harness.

The rerun was slower overall. The two runs do not control host load or filesystem
caches, so they cannot establish the cause of that difference. A separate paired
diagnostic alternated the old and new pattern in the complete redaction function
over the 30 saved baseline strings, with six batches of 150 calls per variant.
Median time per call was 1.601 ms before and 1.635 ms after the fix. This diagnostic
does not establish an end-to-end performance budget or eliminate other costs;
neither the diagnostic nor the rerun is evidence of a speed improvement.

This is now regression evidence from a known corpus, not an independent estimate
of general accuracy. The original limitations and the need for a new held-out set
before making new independent-accuracy claims still apply.

Validation after the fix passed `compileall`, Ruff lint and format checks, mypy,
and the full pytest suite: **3,584 passed, 37 skipped, 91.65% branch coverage**.
Wheel/sdist builds and strict Twine checks passed. Both archives contained the
exact fixed redaction module and no local evaluation artifacts. Installing the
wheel into a separate local target and exercising JUnit text/JSON output also
confirmed redaction and preserved counts and trust fields, with network and
subprocess execution blocked. No hosted CI or additional OS run was performed;
the MkDocs site build remains unrun because MkDocs is not installed locally.
