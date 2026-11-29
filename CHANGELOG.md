# Changelog

All notable user-facing changes to Evagix are documented here.

## [Unreleased]

## [0.2.0]

This release consolidates the unpublished `0.2.0a1` preview and subsequent
changes. See the [installation and upgrade guide](docs/guides/preview-release.md).
New evidence and change-report contracts remain Preview; they are advisory and
do not establish tested-code provenance, task completion, or merge approval.

### Added

- Preview `verify-check` contract and CLI, with an optional GitHub.com collector for an explicitly selected push job execution. Results separate provider-reported outcomes, source assessment, revision matching, and collection completeness.
- Preview `pr-checks <PR_URL>` inventory of head and available test-merge checks, with provider identity, detail links, and optional expected-check comparison. Complete collection does not imply successful checks or satisfaction of required-check policy.
- Preview `changed --references` and `changed --scripts` for supported root README and agent instructions left behind by committed file deletions or renames. Reports include source locations, assumptions, and incomplete-inspection diagnostics.
- Preview `changed --tests` for removed Python test-file paths and added literal unconditional pytest skip declarations, with rename candidates shown separately. Conditional skips and test execution are outside its scope.
- Preview `changed --coverage` for lower literal pytest-cov thresholds in committed GitHub Actions workflows. Missing or dynamic declarations are not treated as zero.
- Preview `junit-report PATH` for bounded local pytest JUnit XML inspection. Outcomes and marker counts are reported without logs or failure bodies; source verification and execution/revision binding remain unverified or unknown.
- Preview `junit-github` for associating an original local artifact ZIP with GitHub run metadata, comparing digest, identity, expected revision, and selected-attempt currentness. Producing-attempt and tested-code provenance remain unknown.
- Combined advisory PR summaries for checks, deleted references and scripts, test changes, coverage declarations, and optional local JUnit or GitHub artifact association. Reports use matching committed revisions; missing or incomplete evidence remains explicit. Without base-commit expectations, required-check coverage remains unknown.
- Reproducible synthetic evaluations for check verification and combined PR summaries, with frozen expectations, recorded failures, and explicit measurement limits.

### Changed

- This repository's CI runs advisory summaries with an independently reviewed tool pin and read-only permissions. Minimized JUnit transfers use ordinal labels and one-day retention. Complete findings remain advisory; incomplete or unavailable reporting is a visible job failure, separate from existing quality gates.

### Fixed

- Inspect agent-context command safety, prompt-injection indicators, and incomplete reads in default `doctor`, including configured custom targets. Strict mode retains its additional checks without duplicate context-safety findings.
- Detect supported `.env` reads with relative paths, options, multiple arguments, and PowerShell `Get-Content` / `gc`, including bare instructions. Environment templates remain excluded.
- Filter nonmatching filenames before repository-boundary resolution during named-file and suffix discovery, preserving traversal budgets and validation for returned files.
- Detect deleted-file links in adjacent continuation lines of plain Markdown list paragraphs, preserving source locations and conservative code-example filtering.
- Keep protective or neutral context from suppressing a separate prompt-injection indicator on the same line. Report medium confidence for the five textual indicators, matching their rule definitions; high severity and existing penalties remain unchanged.
- Redact supported GitHub token patterns after underscore prefixes, including local JUnit display identities.
- Keep JSON output parseable when final text redaction would consume delimiters or insert literal newlines, using structured-value redaction before serialization when needed.

### Compatibility

- Default `doctor` can report additional findings and lower scores. Existing thresholds and error-level findings still determine its exit status. Review CI expectations before upgrading; existing flags, schema contracts, and exit-code values are unchanged.
- `check` continues to verify generated context. New Preview reports have separate contracts; successful collection is not evidence of successful tests or merge readiness.
- Python 3.11 through 3.14 remains supported, with no runtime dependencies. Default scans stay offline and never execute repository commands.

## [0.1.2]

### Fixed

- Redacted quoted CLI secrets and rejected unsafe multiline commands, shell wrappers, referenced scripts, and inline Make recipes.
- Aligned generated-context evaluation with integrity checks and configured custom targets.
- Corrected Python dependency-file risk classification and diagnosed malformed dependency metadata without crashes.
- Quoted generated command paths containing spaces and respected configured doctor thresholds in the pre-commit hook.
- Reported truncated configuration and oversized discovered files as incomplete.
- Kept custom context generation fresh on the first run and stable across repeated generation.
- Safely handled supported repository-derived paths in generated command arguments and rejected unsupported shell-sensitive path characters before publication.
- Reserved built-in and integrity output paths, rejected conflicting or duplicate custom targets, and validated all output paths before writing to prevent silent overwrites or partial generation from invalid configuration.

## [0.1.1]

Backward-compatible CLI presentation and terminal UX patch.

### Changed

- Improved hierarchy, spacing, alignment, and restrained semantic status styling for human-readable CLI output.
- Added TTY-aware ANSI styling with `--no-color` and `NO_COLOR`; non-TTY, redirected, piped, CI, and machine-readable output remains plain.
- Expanded regression coverage for terminal behavior and structured-output contracts.
- No runtime dependencies were added; rules, scoring, evidence, validation semantics, schemas, exit-code calculations, and machine-readable contracts remain unchanged.

## [0.1.0]

First public release.

### Added

- Local-first repository classification, readiness checks, and explainable findings.
- README claim auditing against static repository evidence.
- Agent-context discovery, safety analysis, scoring, and generated context exports.
- Generated-context ownership, fingerprint, integrity, drift, and tamper checks.
- CI workflow generation, changed-file risk analysis, and PR-oriented reports.
- JSON, Markdown, SARIF, annotation, and machine-readable report formats.
- Python, Node.js, GitHub Actions, container, infrastructure, and AI/ML repository evidence.
- Packaged JSON schemas for stable machine-readable outputs.

### Important behavior

- Scans are static and do not execute project commands, install dependencies, call model APIs, or upload repository content.
- Risky generated commands and unsafe output paths are rejected conservatively.
- Ambiguous evidence is reported for review rather than treated as verified truth.
- The package supports Python 3.11 through 3.14 and has no runtime dependencies.

[0.2.0]: https://github.com/tarekmasryo/Evagix/releases/tag/v0.2.0
[0.1.2]: https://github.com/tarekmasryo/Evagix/releases/tag/v0.1.2
[0.1.1]: https://github.com/tarekmasryo/Evagix/releases/tag/v0.1.1
[0.1.0]: https://github.com/tarekmasryo/Evagix/releases/tag/v0.1.0
