# Release and upgrade guide: 0.2.0

`0.2.0` is being prepared locally. It has not been tagged or published to PyPI;
the published stable release remains `0.1.2`. The instructions below use local
artifacts and do not publish a release.

The package version does not promote Preview or experimental interfaces to
stable contracts. Pin the exact package version when consuming those interfaces
and review their [schemas and stability status](../schemas.md).

## What is included

The existing readiness, README-audit, generated-context and integrity commands
remain available. This candidate also includes these Preview capabilities:

| Capability | What the report establishes |
| --- | --- |
| `verify-check` | Whether a selected GitHub Actions push job reports success for the requested repository, revision, run and attempt. It does not prove checkout or test provenance. |
| `pr-checks` | Observed head and available test-merge check outcomes, with optional comparison against caller-supplied expectations. It does not discover required-check policy or approve merging. |
| `changed --references` | Supported local Markdown links in root `README.md` and `AGENTS.md` whose tracked file targets disappeared since the merge base. |
| `changed --scripts` | Supported literal script instructions in those documents whose targets were removed or renamed. Commands are interpreted relative to the repository root. |
| `changed --tests` | Removed Python test-file paths and supported unconditional skip markers added to existing named tests. It does not establish lost coverage or weaker test behavior. |
| `changed --coverage` | Lower literal `pytest-cov` thresholds in matching supported GitHub Actions steps. It compares declarations, not measured coverage or effective merge policy. |
| `junit-report` | Outcomes and completeness of an explicitly supplied local pytest XML report. Source, tested revision and actual execution remain unverified. |
| `junit-github` | Whether an original local artifact ZIP matches GitHub's digest and run identity, its provider revision matches the requested revision, and the selected attempt is current. The producing attempt and actual test inputs remain unknown. |
| `evagix.pr_summary` | An advisory Markdown summary of PR checks, deleted-file links, stale script instructions, test changes and coverage declarations for matching immutable revisions. Optional local or GitHub-associated JUnit input stays a separate evidence section. No expectations file is required. |

The release also includes default-context safety checks, command-analysis and
redaction fixes, more precise prompt-injection exemptions, and scan-discovery
improvements described in the
[changelog](https://github.com/tarekmasryo/Evagix/blob/main/CHANGELOG.md).
Prompt-injection findings identify supported textual indicators; they do not
prove malicious intent or provide comprehensive protection.

## Build and install local artifacts

Use a separate environment so evaluation does not replace a working `0.1.2`
installation. With the project's development and build tools already installed,
build the wheel and source distribution into a directory containing no older
artifacts:

```bash
python -m build --no-isolation --outdir dist/release-0.2.0
python -m twine check --strict dist/release-0.2.0/*
python scripts/verify_artifacts.py dist/release-0.2.0 --offline
```

The offline artifact verifier uses the current interpreter's installed build
toolchain for the source distribution. It installs each artifact in a separate
temporary environment and exercises the installed package outside the source
checkout. Missing build dependencies must be supplied before this offline check;
it does not download them. These commands are verification instructions, not a
record that the final release candidate has passed them.

Evagix has no runtime dependencies. To install the local wheel without contacting
a package index:

Windows PowerShell:

```powershell
python -m venv .venv-release
.\.venv-release\Scripts\python.exe -m pip install --no-index --no-deps dist/release-0.2.0/evagix-0.2.0-py3-none-any.whl
.\.venv-release\Scripts\python.exe -I -m evagix --version
.\.venv-release\Scripts\evgx.exe --version
```

Linux or macOS:

```bash
python -m venv .venv-release
./.venv-release/bin/python -m pip install --no-index --no-deps dist/release-0.2.0/evagix-0.2.0-py3-none-any.whl
./.venv-release/bin/python -I -m evagix --version
./.venv-release/bin/evgx --version
```

Expected version: `evagix 0.2.0`. Use this environment's interpreter or executable
for subsequent commands. `-I -m evagix` avoids importing the source checkout in
place of the installed package.

For a manual source-distribution installation, activate a separate environment
that already contains the build dependencies declared in `pyproject.toml`, then
run:

```bash
python -m pip install --no-index --no-deps --no-build-isolation dist/release-0.2.0/evagix-0.2.0.tar.gz
python -I -m evagix --version
```

This installation requires the local build toolchain even though Evagix itself
has no runtime dependencies. Do not substitute a source-checkout invocation for
an installed-package acceptance check.

## Try the reports

Offline change checks inspect committed Git snapshots. Choose the base branch
and committed head you want to compare; uncommitted changes are not included.
Each mode is a separate invocation:

```bash
evagix changed . --references --base main --head HEAD
evagix changed . --scripts --base main --head HEAD
evagix changed . --tests --base main --head HEAD
evagix changed . --coverage --base main --head HEAD
evagix junit-report results.xml
```

Use an existing local pytest XML file for the last command. Evagix does not run
pytest to create it. See the supported [Markdown links](deleted-references.md),
[script instructions](deleted-scripts.md), [test changes](test-changes.md),
[coverage declarations](coverage-thresholds.md) and [JUnit input](local-junit-reports.md).
Those guides define the bounded syntax and incomplete-data behavior.

For optional live GitHub.com metadata, use [PR check collection](pull-request-checks.md),
[selected-check verification](github-check-collection.md) or
[JUnit artifact association](github-junit-association.md). These are explicit
network operations; default repository scans and `junit-report` remain offline.
The [combined summary](pr-review-summary.md) also requires explicit invocation,
GitHub metadata and matching local Git snapshots.

## Upgrade from 0.1.2

- Default `doctor` now checks dangerous commands, prompt-injection indicators
  and incomplete reads in discovered and configured agent-context files.
  Previously passing repositories can show additional findings, lower scores
  or a failing existing threshold. Review the findings before changing CI policy.
  `--strict` retains its additional checks. The exit policy remains error-level
  findings or a score below the configured threshold; warnings alone need not
  make the process fail.
- Existing CLI flag meanings, exit-code values, stable JSON schemas and
  generated-context formats are preserved. `check` still checks generated
  context freshness and integrity; it is not a new work-verification command.
- New evidence and change reports retain separate
  [Preview contracts](../schemas.md#preview-evidence-contracts), including in the
  `0.2.0` package. A packaged schema does not make an interface stable.
- In advisory collection reports, exit `0` does not mean that checks or tests
  passed. For `pr-checks`, the four change modes, `junit-report` and the combined
  summary, it means complete inspection within the supported scope. For
  `junit-github` and the summary with association enabled, it also requires matching/current
  linkage. Exit `1` covers incomplete data and applicable association mismatches;
  `2` covers input or operational errors. `verify-check` instead uses `0` for
  supported provider-reported success and `1` for contradicted or unverified claims.
- Default scans do not execute repository commands, call model APIs or upload
  repository files. None of the Preview reports establishes overall task
  completion, test quality or merge readiness.

For an offline upgrade check, first install a trusted local `0.1.2` wheel into a
disposable environment, record the version, then install the candidate wheel
there using `pip install --no-index --no-deps --upgrade`. Check both `evagix`
and `evgx`, and exercise the existing commands and relevant new reports outside
the checkout. Keep the original working environment for rollback; installing
the package does not migrate repository configuration or generated files.

## CI and installation pins

`init-ci` retains its existing defaults: the Git ref follows the installed
version, and PyPI mode uses that version unless overridden. While `0.2.0` is
unpublished, `v0.2.0` and `evagix==0.2.0` are not available installation sources.
Do not deploy a generated workflow with those defaults yet.

For an existing readiness workflow using the published package, select it
explicitly:

```bash
evagix init-ci . --install-mode pypi --package-version 0.1.2 --fail-under 85
```

That workflow uses the `0.1.2` features. The advisory summary in Evagix's own CI
continues to install the independently reviewed tool commit
`d42c4494bbe0c306998134c8adb29fc414cf0297`, as documented in its
[integration recipe](pr-review-summary.md). Preparing this candidate does not
change that pin. The summary tool runs independently of the PR code it inspects;
it does not run `doctor`, `eval-context` or prompt-injection scans.

Publication requires a separate maintainer decision. Follow the
[release runbook](releasing.md) for final-candidate checks, authorization,
publication and recovery. Creating local artifacts does not require a tag or a
published GitHub release.
