# Maintainer release runbook

This runbook describes the existing
[`publish-pypi.yml`](https://github.com/tarekmasryo/Evagix/blob/main/.github/workflows/publish-pypi.yml)
workflow and the maintainer checks around it. Local preparation does not
authorize a tag, a GitHub release, an upload to TestPyPI or PyPI, or changes to
publisher settings.

## Prepare the final candidate

1. Review and merge the release preparation, then record the exact candidate
   SHA. Confirm that package metadata, both CLI entry points, installation
   defaults, release notes and support documentation agree on the version.
   Keep Preview interface labels separate from package release status.
2. Complete the required compile, lint, format, typing, full-test/coverage,
   contract, security and self-governance checks. Record results against that
   SHA. Require the Linux, Windows and macOS matrix for Python 3.11 through 3.14.
3. Build and inspect the wheel and source distribution. Run `twine check
   --strict`, clean installation and upgrade checks, and representative CLI
   acceptance outside the checkout. Follow the [release guide](preview-release.md)
   for local commands. Keep a single version's artifacts in each output directory.
4. Build the documentation with `python -m mkdocs build --strict` using
   `docs/requirements.txt`. Verify dependency-audit and hosted security results,
   including CodeQL, for the same final SHA. The publication workflow runs
   `pip-audit`, but does not itself run the strict documentation build or CodeQL;
   missing results remain an explicit release prerequisite.
5. Evaluate the installed candidate where applicable. Run the
   [frozen summary evaluation](pr-summary-evaluation.md) from its documented
   immutable snapshot against the installed candidate, retaining the original
   harness, specifications and expectations. Record the candidate artifact and
   its own results separately; do not attribute a previous commit's metrics to
   the new package or change expectations to obtain a pass.

These are required checks, not claims that they have already passed. Recheck
affected gates after candidate changes and obtain the final hosted results
before publication.

## Verify external prerequisites

Before publishing, confirm rather than infer:

- The version and intended tag are available, the tag will point to the approved
  SHA, and the maintainer has permission to publish the project.
- Both TestPyPI and PyPI Trusted Publisher mappings match this repository,
  workflow and their respective GitHub environments, `testpypi` and `pypi`.
- Environment restrictions and required reviewers match the intended approval
  policy. Naming an environment in YAML does not establish its protections.
- Immutable releases are enabled. Plan artifact preservation before publication;
  the current workflow builds files only after the GitHub release is published.
- The reviewed source and workflow are the ones that will run for the release.

The workflow requests `id-token: write` for publication. That configuration is
not evidence that the external publishers or environment protections are set up
correctly; those settings have not been verified by local release preparation.
Do not work around a publisher failure by introducing credentials into source,
logs or release notes.

## Publish only with explicit approval

Obtain maintainer authorization for the exact version, candidate SHA and
publication destinations before creating or pushing a tag or publishing a
GitHub release. The tag must be `v` followed by the package version, such as
`v0.2.0`.

**Publishing a GitHub release starts publication, including for a prerelease.**
The workflow is triggered by `release: published`; a prerelease checkbox does
not make it TestPyPI-only. A GitHub release can therefore be public while its
package publication is still pending or has failed. Track those states separately.

The current pipeline then:

1. Verifies the tag, checked-out commit and release event SHA agree, checks the
   package version, and runs the release gates and platform matrix.
2. Builds the release wheel and source distribution once, checks them and
   clean-installs both. It creates a source ZIP from the same Git revision and
   checks its paths and member bytes against that revision.
3. Records SHA-256 checksums and stores the distributions and source archive as
   Actions artifacts.
4. Publishes the distributions to TestPyPI through Trusted Publishing. It
   verifies the release file set, declared hashes and downloaded bytes against
   the original build, then clean-installs the downloaded wheel.
5. Publishes the same stored distributions to production PyPI, without rebuilding
   between indexes. It repeats byte comparison and a clean wheel installation.

Monitor every job. A successful upload alone is not a completed release; retain
the final verification results and exact artifact checksums.

## Preserve artifacts and verify user installation

The workflow retains three Actions artifacts for **seven days**:

| Artifact | Contents |
| --- | --- |
| `evagix-pypi-dist` | Wheel and source distribution |
| `evagix-pypi-checksums` | `SHA256SUMS` for those distributions |
| `evagix-source-zip` | Verified source ZIP and `SOURCE_SHA256SUMS` |

### Immutable releases and storage

This repository uses immutable GitHub releases. After publication, GitHub does
not allow adding, replacing or deleting release assets, or moving the associated
tag. Release notes and the latest-release label remain editable. See
[GitHub's release documentation](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository#editing-a-release).

The current workflow starts after publication and does not attach assets to the
GitHub release. Wheels and source distributions are delivered through TestPyPI
and PyPI; the separately verified source ZIP and checksum files remain Actions
artifacts until preserved elsewhere. Release immutability does not extend their
seven-day retention. Preserve them before expiry, even if production approval
is still pending.

Do not disable immutability, delete and recreate a release, or move its tag to
attach files later. Attaching assets to a draft before publication would require
a separately reviewed change to the build and publication sequence; it is not
part of this workflow.

### Download and preserve the original files

1. Select the release's publication run and record the version, tag, source SHA,
   run URL, run ID, attempt, job results, artifact IDs and expiry times. Confirm
   the run's source SHA matches the approved tag and that its build succeeded.
   Do not select artifacts by name across unrelated runs or rebuild missing files.
2. Download the three artifacts into a new directory. In the commands below,
   replace `RUN_ID` with that verified run ID and `ARCHIVE_DIR` with a dedicated
   path outside the source checkout. Each command selects one artifact, so
   `gh run download` extracts its contents directly into the requested directory:

   ```bash
   gh run download RUN_ID --repo tarekmasryo/Evagix --name evagix-pypi-dist --dir "ARCHIVE_DIR/dist"
   gh run download RUN_ID --repo tarekmasryo/Evagix --name evagix-pypi-checksums --dir "ARCHIVE_DIR"
   gh run download RUN_ID --repo tarekmasryo/Evagix --name evagix-source-zip --dir "ARCHIVE_DIR"
   ```

3. Verify every downloaded file against the original checksum manifests. Keep
   the `dist/` layout: `SHA256SUMS` references `dist/<filename>`, while
   `SOURCE_SHA256SUMS` references the source ZIP in the archive directory.
   With `sha256sum` available, run these checks from `ARCHIVE_DIR` and stop on
   any missing file or mismatch:

   ```bash
   sha256sum --check SHA256SUMS
   sha256sum --check SOURCE_SHA256SUMS
   ```

   On PowerShell, compare `Get-FileHash -Algorithm SHA256` results for every
   listed file with the corresponding manifest entry.
4. From the repository checkout, verify the preserved source ZIP against the
   recorded release commit. Replace `VERSION` and `RELEASE_SHA` with the recorded
   values and use an absolute `ARCHIVE_DIR` path:

   ```bash
   python scripts/verify_source_archive.py "ARCHIVE_DIR/evagix-VERSION-source.zip" --repository . --revision RELEASE_SHA --prefix evagix-VERSION/
   ```

   Do not substitute GitHub's automatically generated source archive or regenerate
   manifests from different bytes. The verifier checks both paths and member
   contents against Git.
5. Keep the verified files, original manifests and run records in maintainer-controlled
   durable storage with a backup, retaining the directory layout. Check the copy's
   hashes again. A temporary download directory or an expiring Actions artifact
   alone is not long-term preservation. Uploading to another storage service
   requires separate authorization.

### Verify installation from the package index

The pipeline's index checks install a verified downloaded wheel with `--no-index`.
After production publication, also test the normal index resolver in separate
clean environments outside the checkout:

```bash
python -m pip install evagix==0.2.0
python -m pip check
evagix --version
evgx --version
evagix --help
```

Use another clean environment to check `python -m pip install evagix` and a
disposable `0.1.2` environment to check `python -m pip install --upgrade evagix`.
Confirm the installed version and representative CLI behavior in each. When
running this procedure for a later release, use that release's expected version.
Verify preserved artifacts, release notes and package metadata agree before announcing
completion. These network checks are publication follow-up work, not local-only
candidate checks.

## Recover from a partial failure

Stop before retrying publication. Record the release/tag SHA, workflow run,
successful and failed jobs, files already visible on each index, and their
checksums. Preserve the original Actions artifacts before their retention expires.
Do not assume a failed job means nothing was uploaded.

| Failure point | Recovery boundary |
| --- | --- |
| Validation or build failed before upload | No package publication has been established. Fix and review the cause. Do not move a public tag to changed code; use a new version when the candidate changes. |
| Upload completed but verification failed | Compare existing index bytes with the preserved build. Repair the verification failure and rerun only the necessary verification when appropriate; do not republish files that already exist. |
| Only some distributions were uploaded | Inventory both indexes. If all existing files match the original build, obtain authorization for a controlled completion using only missing original files. The current workflow has no dedicated production recovery job. |
| Published bytes differ or original artifacts are unavailable | Do not overwrite distributions, recreate uncertain bytes or move the tag. Stop publication, document the discrepancy and prepare a reviewed new version if necessary. |

TestPyPI publication uses `skip-existing`, followed by exact-byte verification;
the production publication step does not use `skip-existing`. Blindly rerunning
the entire workflow can rebuild artifacts and is not a recovery procedure. Never
reuse a version for modified bytes or bypass Trusted Publishing to force a retry.

After any recovery, repeat the relevant byte comparisons and installation checks,
then report the final GitHub, TestPyPI and PyPI states separately. A recovery that
requires a workflow or publisher-setting change needs its own review and approval.
