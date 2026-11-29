# Development roadmap

Evagix develops along three connected goals: understand repository evidence,
verify changes and reported outcomes, and help maintainers resolve findings.
Shared evidence should preserve its source, scope, and uncertainty across these
steps. This roadmap describes direction, not a commitment to ship every capability.

## 0.2.0 scope

The published release brings together existing readiness and context checks, advisory
change reports, GitHub check collection, local pytest JUnit inspection, optional
artifact/run association, and a combined PR summary. These new report contracts
remain Preview. See the [release and upgrade guide](guides/preview-release.md)
for supported inputs, compatibility changes, and current publication status.

The release prioritizes installation, upgrade behavior, documentation,
output contracts, redaction, and reproducible checks. It does not add general task
verification, unrestricted agent execution, or a new architecture engine.

## After 0.2.0

| Direction | First useful boundary | Evidence needed before expansion |
| --- | --- | --- |
| Stabilization | Resolve confirmed regressions and confusing reports | Reproducible cases, compatibility checks, and measured performance |
| Agent-context security | Supported instruction, skill, hook, and MCP risk indicators | Labeled positive and legitimate negative cases, including multilingual text |
| Repository relationships | More explicit command, path, configuration, and version relationships | Accurate source locations and justified distinctions between contradictions and intentional differences |
| Developer and agent integrations | Reuse existing structured reports in a focused integration | A real workflow that saves effort with bounded permissions and maintenance cost |
| Task constraints | Explicit acceptance criteria mapped to supported checks | Agreement on the condition and evidence needed; inferred constraints remain separate |
| Remediation | Small, reviewable deterministic patches | Preconditions, preserved user content, and successful static re-verification |
| Broader intelligence | Additional ecosystems and deeper relationships | Demonstrated demand and evaluation against a simpler implementation |

These directions cover repository understanding, context, tasks, change impact,
work verification, security, remediation, and integrations. They share one evidence
model; they do not require eight separate services. Release numbers and delivery
dates for this work are not assigned yet.

## Design constraints

- Keep the core local, deterministic, and free of runtime dependencies. Network
  collection and any future model assistance require explicit opt-in.
- Never execute repository instructions as part of static scanning. A future
  execution path needs its own authorization and isolation boundary.
- Separate a condition's result from inspection completeness, evidence source
  verification, revision matching, severity, confidence, and policy decisions.
- Preserve stable CLI, schema, and file-format contracts. Describe any required
  migration before changing them.
- Treat generated context and model suggestions as hypotheses to evaluate, not
  independent proof of task completion or safety.

## Expansion decisions

Measure additional useful findings, false alarms, incomplete results, setup and
review effort, performance, and repeated use. Compare with a well-configured CI
workflow and a simpler deterministic check for the same condition. Synthetic
holdouts test bounded contracts; they do not establish field accuracy.

Current release validation uses local fixtures and Evagix itself. External pilots
and connected integrations are separate work. If an experiment does not show
useful additional value, narrow, redesign, defer, or stop that investment rather
than adding features to justify it.

A future 1.0 requires a documented stable core and demonstrated reliability in
supported workflows; completing every item in this roadmap is not its definition.
