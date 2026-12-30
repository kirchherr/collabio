# Supply Chain Security

This runbook defines the minimum software-supply-chain evidence for Collabio. It applies to application dependencies,
the runtime container image, CI actions, SBOMs, and tagged release artifacts.

## Non-negotiable Rules

- Runtime, development, preview and decoder use `requirements.lock`, `requirements-dev.lock`,
  `requirements-preview.lock` and `requirements-decoder.lock` respectively.
  The decoder includes the preview Pillow constraint.
- Docker builds install only lockfiles with **pip --require-hashes**. A declaration change without a regenerated lock
  fails CI before the development image is built.
- Every third-party GitHub Action uses an immutable commit SHA. The readable version comment is informational only.
- No scan may silently continue after a policy failure.
- Runtime base images use an immutable manifest digest; Dependabot proposes digest updates for review.
- High and critical runtime vulnerabilities block CI, including vulnerabilities without a published fix.
- A `not_affected` result is accepted only through an exact, reviewable OpenVEX statement backed by an executable
  code-reachability guard and a non-expired decision-register entry.
- Repository and runtime-image scans cover vulnerabilities, secrets, and infrastructure misconfiguration.
- License evidence includes unknown, restricted, and forbidden findings. Forbidden licenses block CI.
- Embedded third-party build SBOMs are excluded from runtime evaluation; installed package metadata and the complete
  image filesystem remain authoritative scan inputs.
- The CycloneDX SBOM is generated from the built runtime image, not only from the input requirement file.
- A tagged release is not complete without its GHCR OCI digest, runtime archive, SBOM, checksums, provenance
  attestation, and SBOM attestation.
- Deployment admission and promotion use OCI digests. Mutable registry tags are discovery aliases, never trust anchors.
- Scan output and SBOMs contain component metadata only. Secrets, credentials, source content, or tenant data must never be added.

## Hosted use and future customer delivery

Start with the [collection runbook](DISTRIBUTION_READINESS.md) and
[16 December evidence](DISTRIBUTION_REVIEW_2026-12-16.md). The first deployment
is operator-hosted. Customer delivery requires a separate scope decision.
The PR and tag jobs bind notice hashes, the browser inventory and a digest
of each native wheel inventory to the image license reports. Keep raw
captures and the source cache private. The offline
review package includes build inputs that may be inappropriate for redistribution.
The two delivery decisions remain independent of scan severity.

The [hosted Office check](HOSTED_READINESS_2026-12-30.md#auslieferung-an-browser)
compares the public HTML, script and license responses to the packaged
files and emits their SHA-256 values in the runtime smoke step. Compare
all three with the ingress at the intended deployment. Keep the matching
image digest and workflow run with those hashes.

### Native Python wheels

The inventory covers the Linux platform package directory in each frozen
image. It checks SHA-256 values against installed RECORD entries, including
extension modules, private shared libraries and embedded SBOMs. The separate
offline comparison in [the runbook](DISTRIBUTION_READINESS.md) requires the
same set of files and digests in the original wheels verified against the
project locks. It also checks the sources for registry crates referenced in
the vendor CycloneDX component lists. Preserve the private reports for each
build. A matching wheel digest does not establish source completeness.

The package-level Trivy jobs exclude nested SBOM files. An Alpine package
update alone cannot demonstrate that a Python wheel uses the same library
version. Review independently bundled copies, statically linked components
and build-only dependencies separately. Check the actual libraries loaded
by database clients after a change to Psycopg or its base image.

### PostgreSQL client on Alpine

The application, preview and quality stages share the pure Python package
`psycopg==3.3.10` and Alpine `libpq=18.7-r0`. The decoder derives directly
from the Python base and does not receive this client. The
[upstream loader](https://github.com/psycopg/psycopg/blob/3.3.10/psycopg/psycopg/pq/misc.py)
uses automatic discovery. In this Alpine image discovery returned no path.
The [build step](../../tools/bind_system_libpq.py) changes the Linux lookup
to the absolute path `/usr/lib/libpq.so.5` without altering other packages.
It checks the original file digest and RECORD entry, adds a dated change
comment, updates the installed RECORD and writes the two file hashes to
`/usr/share/doc/collabio-psycopg/CHANGES`. Preserve the original license,
source and transformation in any review of this modified library.

For an upgrade, review the new loader and package versions before changing
the pins. Run the networkless import during build, the packaged smoke check
and the database workload. The smoke check verifies the implementation,
client version and loaded system path. The image checks also reject a
reintroduced binary or C distribution, missing Alpine client package or
inconsistent change notice. Review all image inventories after rebuilding.

## Image license review

The [review register](IMAGE_LICENSE_REVIEW_2026-12-15.md) covers the three dev001
images. For a new build, use the matching `*-licenses.json` and CycloneDX reports
from the same manifest. A finding records the scanner label and severity alongside
the package URL, version, installed declaration and source package. Alpine entries
include the packaging revision when supplied. Python names use normalized separators.
An upstream source archive and an Alpine packaging commit are distinct inputs.

The isolated inventory reader uses the installed Alpine database and Python distribution
metadata. It never imports inspected libraries. The exporter checks both package lists
and versions against CycloneDX and rejects missing declarations for reported packages,
ambiguous matches and loss of scanner coverage for either ecosystem. A non-SPDX label
can have spaces replaced by hyphens in CycloneDX. Keep the original label and the
installed expression. Do not infer a choice of terms from separate scanner rows.

Review additions, removals, changed expressions and changed package revisions against
the last approved **distribution**. Obtain matching notices and source materials for
the selected delivery model. Check code, data, fonts, patent terms and exceptions
separately. The reports carry `review_required`. They cannot record an approval.

The [embedded materials review](EMBEDDED_MATERIALS_2026-12-17.md) found
AOM, dav1d and libyuv markers inside the original Pillow AVIF library.
Retain the original manifests and supplement together as baseline evidence.

## Pillow in the two Office images

The [follow-up](PILLOW_AND_FONTS_2026-12-17.md) removes Pillow's AVIF
and WebP extensions and their five private libraries in a separate build
stage. The base image for each product stage excludes the original wheel.
Keep the original vendor SBOM, all notices, the exact wheel and the
Collabio change notice. The image scan checks the 22 retained binaries.
The private wheel comparison checks both sides of the transformation.
Alpine packages have their own inventory. The preview still uses Alpine
libwebp outside Pillow.

For a version or architecture change, review the new wheel against the
lock, inspect direct and embedded dependencies and repeat the isolated
decoder, preview and layer comparisons before updating the two inventory
digests. Never copy a digest directly from a failed scan into the policy.
Keep rebuilt fonts and the analysis tools outside application images.

## Alpine WebP dependency

The [December 18 comparison](WEBP_AND_FONT_EVIDENCE_2026-12-18.md)
confirmed that both the LibreOffice VCL library and Alpine TIFF import
WebP symbols directly. Poppler also loads TIFF. A preview with the system
library masked failed before it could render a text-only document.
Retain Alpine libwebp and libsharpyuv in this image. Switching LibreOffice
to its bundled WebP build would retain the codec. The private collector
requires the original COPYING, AUTHORS and PATENTS texts together in the
libwebp source archive. Check the actual delivery configuration separately.

## Headless LibreOffice package

For the document preview and the LibreOffice fidelity runner, start from the
signed Alpine `libreoffice-common` package. The offline build step in
[`build_headless_office.py`](../../tools/build_headless_office.py) verifies the
signature, package version, origin, packaging revision and license. It removes
three multimedia plug-ins and LibreOfficeKit's GTK bridge, along with their
service entries and exported library names. It compares ELF dependencies of
removed and retained files and requires exactly the reviewed eleven unused
library dependencies. All remaining dependencies go through the APK solver.

The package `collabio-libreoffice-headless` provides the matching version of
`libreoffice-common`. Its source package remains `libreoffice`. The signing key
is temporary and the public key directory is mounted for installation only.
The build signature is local to this transfer. Verify release provenance and
scan the final image separately. Archive the original APK, its corresponding
sources, the Alpine recipe, this transformation and the resulting notices.
The installed `/usr/share/doc/collabio-libreoffice-headless/` contains the
upstream package metadata, original checksum and change record.

For upgrades, review the registry, plugin set, ELF edges, APK origin and
CycloneDX inventory together. Update version and revision checks in the
builder and evidence exporter. Run `tools/preview_office_smoke.py` offline
against the frozen image and repeat the representative layout comparison.
The smoke covers static DOCX, XLSX and PPTX, including the Arial Narrow
substitution. It provides no playback support or multimedia fidelity claim.
Keep the separate Narrow font review open until the release owner has
verified the actual distribution terms.

## Office decoder inventory

The networkless decoder uses the patched Python base directly. It installs
`requirements-decoder.lock` with CairoSVG and Pillow and a pinned native Cairo
library. Keep the API, database client and second Python installation out of it.

The EPS build pins the Rust builder by digest and verifies SHA-256 for the PSCat and
cargo-auditable source crates. Both builds use the packaged Cargo locks. The decoder
contains the headless binary and notices under `/usr/share/licenses/pscat`. The
[cargo-auditable](https://github.com/rust-secure-code/cargo-auditable) metadata lets
Trivy identify embedded Rust packages independently of the Cargo build directory.

For an update, verify upstream checksums and the packaged lockfiles, review code,
font and asset terms, and compare the candidate CycloneDX Cargo package URLs to
[`tools/pscat-runtime.txt`](../../tools/pscat-runtime.txt). Review transitive additions
and removals before updating the inventory. Keep both versions of a crate when both
are present. The build collects crate notices and the image smoke checks their presence.
CI rejects a missing, extra or changed Cargo package and any recurrence of Ghostscript
or jbig2dec. Preserve the existing license and vulnerability thresholds. Passing these
checks does not authorize distribution or expand the tagged release scope.

## Dependency Locks

The CI and tagged-release smoke tests read `tools/runtime_image_smoke.py` through stdin inside the built
runtime image. The test boots the application as UID 10001, loads the packaged KMS, storage, retention,
legacy SQL and module policies, and checks the continuity status with no production evidence supplied.
The expected state is `missing` with runtime enablement and pilot traffic both disabled.

The lock generator is uv 0.12.2 in an official Python 3.12 Alpine image pinned by manifest digest. It is available
only through the **tooling** Compose profile and is not copied into development or runtime images.

All four generators share the UTC upload cutoff `UV_EXCLUDE_NEWER` in `docker-compose.yml`.
Advance it in a dependency update, regenerate all four files and inspect versions and hashes.
Use the same process for urgent fixes. The cutoff controls package resolution. Vulnerability
databases still need a fresh download for the release assessment.
[uv resolution](https://docs.astral.sh/uv/concepts/resolution/)

Regenerate all locks after changing a direct declaration:

~~~bash
sh docker/regenerate-dependency-locks.sh
docker compose build
docker compose run --rm quality
~~~

The host-side script captures the four container outputs in temporary files and replaces the committed locks only
after every generator succeeds. The locked-down generators need only read-only declaration mounts; they never write
through bind mounts and therefore do not depend on host UID, root capabilities, or workspace permissions.

Review the direct and transitive version changes before commit. Lock regeneration is intentionally networked;
application, test, and release containers consume the resulting committed files without resolving a new dependency
graph. CI runs the same four generators and rejects any lock drift with **git diff --exit-code**.

## Pull Request And Main Gate

The importable repository ruleset is `.github/rulesets/main.json`. It targets the default branch, has no bypass
actors, requires an up-to-date pull request with resolved review threads and linear history, blocks force pushes and
deletion, and binds both required checks (`quality` and `supply-chain`) to GitHub Actions application ID `15368`.
Because the user-owned repository currently has only one human administrator, the policy requires zero approving
reviews; this avoids a self-lockout without permitting direct pushes. Raise the review count only when a second
independent maintainer can approve changes.

The `image-checks` matrix in `.github/workflows/ci.yml` runs after Compose quality.
It checks `runtime`, `preview-renderer` and `office-image-decoder` independently with
fail-fast disabled. The required `supply-chain` job accepts only successful quality and
matrix results. A failed or skipped image job cannot satisfy that gate.

1. Save each local image by immutable Docker image ID. Run its smoke test by the same ID
   with networking disabled. Preview runs the engine self-test. The decoder compares exact
   PNG pixels and transparent EPS and SVG corners under the decoder resource limits.
   Packaged root-owned policy files and decoder modules have mode 0444. Their directories
   have mode 0555 so non-root users can traverse them even with a restrictive build context.
2. Run the repository scan in the runtime job. Scan each frozen archive for vulnerabilities,
   secrets, configuration problems and forbidden licenses. All three enforce the same policy.
3. Generate one CycloneDX SBOM per archive. Export the image ID, summaries, SBOM and
   SHA-256 manifest per target and revision for 30 days. Hash the single configuration object
   in the Docker archive. Both Trivy reports and the CycloneDX ImageID must match that digest.
   Docker's local ID may refer to a manifest index. Release promotion requires its own verified
   registry digest and attestations.

A decoder license failure blocks the required check. The release workflow still publishes only
runtime and preview. No change to a license decision or distribution scope is implied.

After the evidence directory exists, later checks run even when a preceding scan fails.
Every failed gate still fails the job. Raw JSON stays in the runner temporary directory.
`tools/scan_evidence.py` exports locations, identifiers, severities and package metadata.
Missing reports fail the export and the available summaries remain useful for diagnosis.

The image scan is authoritative for shipped Python and operating-system dependencies because it evaluates the resolved,
installed runtime rather than only direct declarations in `requirements.txt`.

Trivy skips only `**/*.dist-info/sboms/*.json` and `**/pip/_vendor/bom.cdx.json`. These vendor files describe build
environments and can contain components that are not installed in the image. The gate still scans every installed
`*.dist-info/METADATA` record, operating-system package, application file, and image configuration. Any new skip
pattern requires the same review and tests as a vulnerability exception.

## GenOffice Evaluation Candidate

The unimported GenOffice DOCX candidate has its own `office-supply-chain` profile. It does not weaken or replace the
runtime-image rules above. The profile verifies vendored `emf-converter@2.0.2` bytes against a pinned npm tarball,
generates a deterministic CycloneDX 1.6 **pre-build** SBOM, validates it with digest-pinned CycloneDX CLI, updates the
Trivy DB in a dedicated networked service, and scans the exact 23-PURL inventory in a separate no-network container
with a read-only cache. The final admission step rejects component drift, a stale DB, scanner drift, malformed reports,
and HIGH/CRITICAL findings.

The same profile now separates cryptographic provenance acquisition from policy admission. A credential-less,
digest-pinned Node 24.18.0/npm 11.16.0 service runs `npm audit signatures` with scripts disabled on a one-package lock;
a second no-network service pins and validates the package subject, publish and SLSA predicates, Fulcio identity OIDs,
and Rekor inclusion records. The retained 2026-08-10 evidence passes both this gate and the pre-build
SBOM/vulnerability gate with zero findings. It does not approve licenses, prove a reproducible worker build, admit
source, execute the engine, or replace the mandatory SBOM and scan of a future built worker image. See
`docs/operations/GENOFFICE_SOURCE_ADMISSION.md`.

## Tagged Releases

Pushing a **v*** tag starts **.github/workflows/release-provenance.yml**. The workflow validates
the release tag against the promotion format and gates repository findings before the build.
It freezes each image by local ID before smoke tests. All release image scans read
the corresponding saved archive. Both security and license reports and both SBOMs
must match the respective configuration digests before registry login. The final
checksums cover the archives, IDs, report summaries, SBOMs and registry receipts.
It rejects dependency-lock drift, reruns the quality gate, checks runtime and preview images
and exports their archives and CycloneDX SBOMs. After authenticating to GHCR, the publisher
tags each tested local image ID with the commit alias and pushes it. It pulls by the returned
digest and compares the resulting local image ID against the tested ID before pushing the
release alias. Both push receipts must identify the same manifest. A missing or ambiguous
receipt, a failed pull or a mismatch blocks attestation. Inspect any published aliases after
a failed run before retrying. The workflow emits **SHA256SUMS** and two attestations per image.

- SLSA-compatible build provenance bound to the GHCR image digest.
- A CycloneDX SBOM attestation bound to the same GHCR image digest.

GitHub artifact attestations use OIDC-backed Sigstore signing. No long-lived signing key is stored in the repository or
workflow. Release evidence is retained for 90 days; production release storage must copy it into the release evidence
retention domain before expiry.

Verify a registry image by digest against this repository and release workflow:

~~~bash
gh attestation verify oci://ghcr.io/kirchherr/collabio@sha256:<digest> \
  --repo kirchherr/collabio \
  --signer-workflow github.com/kirchherr/collabio/.github/workflows/release-provenance.yml \
  --source-ref refs/tags/vX.Y.Z \
  --deny-self-hosted-runners
sha256sum --check SHA256SUMS
~~~

The verifier must confirm the expected repository, workflow identity, tag, and digest before deployment admission.

## Staging And Production Promotion

**.github/workflows/promote-release.yml** is a manual registry-promotion boundary. It never builds an image and never
accepts a tag as the artifact identity. Its required inputs are the release OCI digest, the matching **v*** tag, a
target environment, and a reviewed change reference.

Repository administrators must create protected GitHub Environments named **staging** and **production**:

1. Configure required reviewers and prevent self-review.
2. Select custom deployment branches with exactly one branch rule for **main**.
   Disable administrator bypass and have an administrator verify it independently.
3. Add the environment variable **PROMOTION_POLICY_CONFIGURED=true** only after those controls are active.
4. Keep registry credentials environment-scoped; the current GHCR path uses the short-lived workflow GITHUB_TOKEN.

The first job runs only on **main**. It reads the existing environment before any job
references it. Missing resources, unreadable settings or insufficient protection block
the job. The second job requires the environment approval and the configuration variable,
then compares a fresh fingerprint of the environment, reviewers and branch rule with the
first result. A policy change requires a new run. Omitted bypass settings cannot be
verified through this check. See [GitHub environments](https://docs.github.com/en/rest/deployments/environments)
and [branch policies](https://docs.github.com/en/rest/deployments/branch-policies).

After approval the workflow performs these checks and publication steps.

1. Check that the release tag resolves to the requested digest.
2. Verify provenance and CycloneDX against the release signer workflow and tag.
3. Before production, require a signed staging admission with matching repository, version,
   source branch, digest and release-specific staging tag. Check that tag live.
4. Create a metadata-only admission and sign it through GitHub OIDC.
5. Push both promotion tags and check both registry receipts for the requested digest.
6. Retain the admission, promoted references, staging verification and checksums.

Consumers and deployment manifests must still pull **ghcr.io/kirchherr/collabio@sha256:digest**. Staging, production,
and environment-release tags are operator conveniences and cannot replace digest verification.

Promotion is software-release admission only. It does not deploy infrastructure, open the productivity runtime switch,
change DNS or traffic, authorize failover, satisfy production-continuity evidence, or write tenant/business data. A
production deployment needs both an admitted image digest and the independently green production continuity gate.

## Exceptions

Do not weaken a workflow inline to make a build green. Every vulnerability, secret, misconfiguration, or license
exception requires an owner, reason, exact scope, expiry date, upstream reference, compensating control, and approving
security reviewer. Exceptions must use the narrowest supported Trivy rule or path and must never suppress an entire
scanner. Expired exceptions fail the next release review and are removed rather than renewed automatically.

An OpenVEX `not_affected` decision is not a general vulnerability exception. It is valid only for the exact package
URL, version, vulnerability, and execution-path assessment in `security/vex/`. The paired decision-register entry
records role ownership, upstream evidence, compensating control, review date, and hard expiry. CI fails after expiry or
as soon as prohibited vulnerable functionality enters application code. A dependency update, upstream-advisory change,
or new use of the affected API requires a new assessment and a versioned VEX statement.

The cryptography 49.0.0 decision expired on 2026-12-06. Its statement and register entry remain as
historical evidence. CI and tagged releases scan the replacement 51.0.1 dependency without that statement.
The upstream fix first shipped in 50.0.0. [Upstream advisory](https://github.com/pyca/cryptography/security/advisories/GHSA-g6cj-pr64-35w5)

## Tool Updates

Dependabot proposes GitHub Action updates. Trivy versions and Action SHAs are reviewed together. An update is accepted
only after workflow-policy tests pass and the official release notes show no incompatible scanner, SBOM, or attestation
change. The immutable SHA is resolved from the official upstream tag and recorded with the readable version comment.
