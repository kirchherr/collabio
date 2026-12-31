# Production-ready v1

Assessment opened 2026-12-07 against the twelve v1 criteria in the [master roadmap](../ROADMAP.md#production-ready-v1-monat-15-16).
The release decision is **open**. Office development milestone 1087 is accepted. Bind release evidence
to the candidate commit, OCI digest, deployment configuration and assessment date.

## Hosted read timeouts on 2026-12-31

Candidate `f931fea9` adds an [optional interactive workspace read profile](WORKSPACE_S3_READS_2026-12-31.md).
The API and Helm chart 0.3.0 default to `sdk`. With the profile enabled,
eight simultaneous requests to the stopped source store failed as expected
within 5.103 s, including their database queries. The healthy replacement
remained readable. At concurrency eight, p95 for a restored 5 MiB version
was 482.35 ms with the profile and 424.62 ms with SDK defaults.
Validate site load, file sizes, dependency failure and recovery under
saturation before enabling this profile. See the [dev001 record](DEV001_OPERATIONS_LOG.md#2026-12-31-workspace-s3-read-limits).
No live deployment or acceptance decision was made.

## Hosted recovery on 2026-12-30

The [development rehearsal](HOSTED_RECOVERY_2026-12-30.md) for `89b12c5a` measured
1,200 successful calls across two runs of six profiles. A logical restore preserved
the audit chain and the two native Office revisions. After the test
primary stopped, the promoted standby served a verified write within
5.276 s. A separate point-in-time restore took 7.581 s through content
verification with the original object store offline. These timings use
prepared in-memory storage on a single host. A read from the unavailable
original store took 31.624 s to fail. The repeat run demonstrated stale
reads despite complete WAL receipt and verified a switch to a newly
seeded replica in 4.428 s after catch-up. The unavailable-source read
took 34.646 s on that run. Set and test an end-to-end failure
budget at the site before rollout.

See the [operations record](DEV001_OPERATIONS_LOG.md#2026-12-30-hosted-load-and-recovery)
for the exact inputs and measurement boundaries. Production recovery
objectives, availability and peak load remain unverified.

## Hosted checks on 2026-12-30

Technical candidate `d7493ffb` verifies the actual Office page, script
and license responses in the packaged runtime. The [hosted assessment](HOSTED_READINESS_2026-12-30.md)
records the development API differences, Alpine updates and remaining
site work. See the [dev001 evidence](DEV001_OPERATIONS_LOG.md#2026-12-30-hosted-office-and-dependency-checks).
The current scans found no HIGH or CRITICAL security findings. No
environment was promoted. The [two licensing drafts](DISTRIBUTION_READINESS.md#vorbereitete-rückfragen-zur-späteren-auslieferung)
are unsent and neither delivery decision has been approved.

## Preview dependencies on 2026-12-18

The previous technical candidate was `ed389463`. The
[dev001 rebuild](DEV001_OPERATIONS_LOG.md#2026-12-18-alpine-busybox-r35)
uses BusyBox 1.37.0-r35 after r34 became unavailable. Only the three
packages built from BusyBox changed in each runtime inventory.
All 4,231 dev001 tests and all five [technical PR checks](https://github.com/kirchherr/collabio/actions/runs/50254541560)
passed on this candidate.
The [system dependency review](WEBP_AND_FONT_EVIDENCE_2026-12-18.md)
confirmed that removing Alpine WebP breaks both the document renderer
and PDF rasterizer. Preserve the existing package and separate Pillow
reduction. Raster comparisons matched for all 168 tested Mono cases.
Alpine file-level terms and the scope of TeX Gyre distribution still
need confirmation before customer delivery. Hosted acceptance remains open.

## Office codec reduction on 2026-12-17

The preceding technical candidate was `fa330b7f`. The
[new image comparison](PILLOW_AND_FONTS_2026-12-17.md) confirms the
removal of seven Pillow files per Office image, including libavif and
its embedded codecs. All five preview rasters match the baseline.
The installed fonts remain unchanged. The source-based Mono trial
resolves the width discrepancy in memory. Keep the remaining outline,
license and distribution questions separate from the site acceptance
criteria. No production rollout or customer distribution occurred.

## Embedded materials on 2026-12-17

The preceding technical candidate was `b00c68b9`. The
[offline comparison](EMBEDDED_MATERIALS_2026-12-17.md) supplements the same
product images with file-level evidence for five Alpine source packages,
41 native files, 38 preview fonts and 36 PSCat fonts. All PSCat references
matched. The four Liberation Mono rebuilds differ in character advances.
Keep the installed fonts. The AVIF binary retains embedded codec markers.
Source candidates, matching files and notices do not establish full build
provenance or delivery rights. Hosted acceptance and later customer
distribution remain separate decisions.

## Native client review on 2026-12-17

The previous technical candidate was `59fbc068`, including the BusyBox and
SQLite package refresh in `f8db3621` and the corrected source selection
for reused caches. The [wheel comparison](NATIVE_WHEEL_REVIEW_2026-12-17.md)
shows why the PostgreSQL client now uses Alpine libpq 18.7. The previous
binary wheel loaded a second OpenSSL version. The replacement removes twelve
private libraries and two extensions each from runtime and preview. Preserve
the [local change and its source](SUPPLY_CHAIN.md#postgresql-client-on-alpine).

On dev001 all 300 synthetic requests succeeded at concurrency four.
The [development measurements](DEV001_OPERATIONS_LOG.md#2026-12-17-native-wheels-and-system-libpq)
include both slower median times and a lower RAG p99 than the earlier sample.
Retest database throughput with representative workloads on the target topology.
The three package scans show 127 HIGH, 54 UNKNOWN and zero CRITICAL license
matches. No HIGH or CRITICAL vulnerability appeared in these scans. Private
wheel analysis complements the package scans. It cannot certify coverage of
all embedded code or the rights for a specific delivery.

## Hosted deployment and delivery preparation on 2026-12-16

The technical candidate is `9cf7317b`. The operator selected hosted operation
first. Review the [deployment-specific checklist](DISTRIBUTION_READINESS.md)
and [distribution evidence](DISTRIBUTION_REVIEW_2026-12-16.md) alongside the
twelve criteria below. Browser notices, exported documents and the actual
hosted stack are in scope now. A future customer installation requires its
own delivery inventory, source and notice checks and a tested rebuild.
The private archive carries no release authorization.

## Image licensing and release controls on 2026-12-15

The preceding candidate was `cc84c359`. Read the [license review](IMAGE_LICENSE_REVIEW_2026-12-15.md)
and [development evidence](DEV001_OPERATIONS_LOG.md#2026-12-15-headless-office-and-font-review).
The static preview now uses the [headless LibreOffice package](SUPPLY_CHAIN.md#headless-libreoffice-package).
Its CycloneDX inventory fell from 361 to 213 components. The media dependency chains
are absent. Keep Liberation Sans Narrow pending owner review. Removing it changed
line wrapping in the DOCX comparison. The decoder uses one hash-locked Python stack
with CairoSVG 2.9.1. The three images have 129 HIGH and 54 UNKNOWN package license findings, including 22 HIGH
and 14 UNKNOWN in the decoder. No CRITICAL package license finding or HIGH or
CRITICAL vulnerability remains in these scans. Owner review of distribution,
source and notice materials remains open.

The tag workflow checks the saved archives and installed package inventory before
publication. The promotion workflow checks live reviewer and branch protections
twice and validates the staging tag before production. No release or promotion
was executed. Both protected environments are missing. The environment and site
exercises in the [acceptance criteria](#acceptance-criteria) still require operators.

## Earlier decoder and host readiness on 2026-12-15

Candidate `6072d0c6` replaces Ghostscript with PSCat for single-page EPS. The isolated
dev001 decoder scan found no CRITICAL license matches. The prior findings below refer
to older images. The 46 HIGH and 23 UNKNOWN license findings and the new font notices
require review before distribution. The tagged release workflow covers runtime and
preview only. No site or release approval follows from a successful development run.

The dev001 host has exhausted UID 0 inotify instances. The new startup preflight
detects that condition. Host capacity and an isolated udev readiness rehearsal are
still required. The model endpoint, independent site evidence and deployment approvals
remain pending. [Review](GO_LIVE_REVIEW_2026-12-15.md) · [Verification](DEV001_OPERATIONS_LOG.md#2026-12-15-eps-and-inotify)

## Candidate 32c6adc6 on dev001

The original packaged image failed to load its continuity policy without development mounts.
The corrected runtime passes the packaged-policy check. Its dependency scan went from 26 HIGH package
findings to 23 after refreshing the base digest, then to zero after pinning the six remaining affected Alpine
packages. The final image scan reported zero CRITICAL, zero HIGH, six MEDIUM and one LOW vulnerability.
The MEDIUM secret-detector match in `roadmap_dashboard.py` is the public guardrail identifier
`live_api_health_and_openapi_contract_required`. CI and tagged-release scans have no VEX override for
the retired cryptography version.

| Runtime evidence on dev001 | SHA-256 |
| --- | --- |
| Build-input manifest, 455 files (`tmp/v1-patched-inputs.sha256`) | `e6167f6126bcce8cf37aba613e5198f501a051b1463693a5dcf74567e28364b5` |
| Scanned local OCI index | `5ebe1a2f5884028fe990b6845d7790a81cf46dd676044172ad7c037dad636067` |
| Image config in scan | `50c4cbb222fba9a5b63596c46a9894f07a00da3b1214a5e3cf41d6e6fa2fa39a` |
| CycloneDX (`tmp/v1-patched-scan-output/runtime.cdx.json`) | `d43ac5b6277a1bac209aeb20870f8df976a472d01e95c19e00595b2762d75316` |
| Trivy report (`tmp/v1-patched-scan-output/runtime-scan.json`) | `048d06191fe7a3c37d5684b65b09c73a8b7c531efd0227662d5b5dc7c95d5bb1` |
| Full quality log (`tmp/v1-patched-quality.log`) | `2cb699c2d83fbae68e835169c197eee66e7d02d1ce2ec8f6b722a14508cd27e9` |
| Focused suite (`tmp/v1-patched-focused.log`) | `19642142596394093de7bc37349f05e5b4c17822c4e8e9ceccd140e8abef8bfe` |

Ruff passed, 984 files met the format check, Mypy passed over 688 sources, and all 4,113 tests
passed. The focused run passed 60 cases. The temporary PostgreSQL test service was removed and
both development API health endpoints returned `ok`. The runtime CycloneDX lists 74 components.

The separately built Office decoder preserved PNG samples at alpha 0, 127 and 255 and rendered
an EPS with transparent background and opaque paint. Ghostscript reported version 10.08.0.
The LibreOffice runner and Word collector built successfully. The offline preview self-test
converted synthetic RTF to a one-page PDF and passed qpdf, pdfinfo and pixel reconstruction.
These are development checks. Production Office execution and Word fidelity have their own gates.

| Additional dev001 evidence | SHA-256 |
| --- | --- |
| Worker build (`tmp/v1-patched-worker-build.log`) | `2f6a28aa7b9d418685cc6514a292656813089dbdc807604374ac784bf26841b4` |
| Preview self-test (`tmp/v1-patched-preview-smoke.log`) | `bd9aba3fea5db092e066d64f53afe15c1cd0af58ccbf92a63eb2f5c95e786b31` |
| Decoder pixel check (`tmp/v1-patched-alpha.log`) | `0a3b54ce350cd362d0b1b4b54a6d923a9f7ea4701a20a802515cda6639576610` |
| Repository HIGH/CRITICAL scan (`tmp/v1-final-source-scan-output/repository-scan.json`) | `84fdeceef768d54c99bfc32cddbf17c5eafd4921ef32def00b7bb668a48de937` |
| Runtime license and configuration scan (`tmp/v1-patched-scan-output/license-config.json`) | `0eb250fe6be904338ce552bf7f683ed089c97b253b1cda234ee01cc620fd8a59` |
| Preview license and configuration scan (`tmp/v1-preview-scan-output/license-config.json`) | `08f0820bb06221e75c5d09299f1d2a3595381e3bb9f85020b9027819b3d639f4` |

Neither image reported a HIGH or CRITICAL configuration failure or a CRITICAL license match.
The scan listed 21 HIGH license matches in the runtime and 174 in the renderer. The tagged
workflow gates licenses at CRITICAL. Distribution obligations still require release review.

## Office dependency update 42d9ca80

The first preview renderer scan, with the offline Java index populated, found five CRITICAL
and 24 HIGH vulnerabilities. All 29 identified the isolated Pillow 12.3.0 dependency and
13.0.0 as its fixed version. The report is `tmp/v1-preview-scan-output/runtime-scan.json`
(SHA-256 `69b4089f0f3c7e2c73845d00b772af528bf0174c374e726a1755ad92e8e11c68`).
The patched candidate uses the published [Pillow 13.0.0](https://pypi.org/project/pillow/13.0.0/)
with a universal SHA-256 lock generated on dev001. The lock digest is
`9c18a37baa7b3e7d0c2fbe4eaca6adb4a6fabb97cd14b16a98a5f7755e770c93`.
The isolated checkout `tmp/v1-candidate-20261207-04` was built from a Git archive of
`32c6adc6` and the three files changed in `42d9ca80`. The API runtime does not install Pillow.

The patched preview renderer and decoder each contained six MEDIUM and one LOW vulnerability
with zero HIGH or CRITICAL findings. The renderer retained the same MEDIUM guardrail-string
secret match as the API. The decoder had zero secret findings. Both image configuration scans
had zero reported failures. The rebuilt renderer passed the one-page LibreOffice, qpdf, pdfinfo
and pixel test with Pillow 13.0.0 (`tmp/v1-p13-preview-smoke.log`,
SHA-256 `344fc34048001e46d9733af5cfa4be2c1b61e3f380cb12679589e44925eef410`).

| Patched image | OCI image config | Trivy JSON SHA-256 | CycloneDX SHA-256 |
| --- | --- | --- | --- |
| API runtime, 74 components | `321913f9a96317849d17f8d01f7efd2aa731783cbb62b1ebc4e90ee9400d9dca` | `7658ba1fb3e4adb9e0f0663ea7d33d4dfcd6f6aeb2070ec4155bd18967b3ccc1` | `a1ca9a1ae9c09b951b1b0ce8f2f4be416c07f22a1e90ce4977bcfb217beffe71` |
| Preview, 361 components | `403a8a22de6fa7dbd31361ad0b829bcfa32f8d7cc6594cda5ad6a890f783bc23` | `9a6fe7a0a398e6844db7c7b21dc910fc3d14d5603463309e687bfd10651eb61d` | `932271579180b165fcc784f7c8d4ba137206091c0b7d51d5748632b13a4469e4` |
| Decoder, 165 components | `5e947600cb4a018b90c6de142b12d81c56e3f32114c24b5dd158329654ccdc4d` | `7f9b90c29bff319d79337c1e91bc9f93b3de495721f9d0a3ec446e619ef2bf8e` | `2edcd76def159a33211c5b986d0fed01664d43540cfbab7fab165708fd669a4e` |

Reports are `json.json` and `cyclonedx.json` in the corresponding `tmp/v1-p13-{runtime,preview,decoder}-scan-output/`
directories on dev001. The rebuilt API again had zero HIGH or CRITICAL vulnerabilities, six MEDIUM
and one LOW. The decoder scan identified two CRITICAL license
matches, `ghostscript` and `jbig2dec` (AGPL-3.0-or-later), both classified as forbidden.
The tagged workflow builds the API and preview images. Distribution of the Office decoder
requires an approved licensing solution or replacement of the affected dependencies and fresh
pixel, SBOM and license evidence. The preview scan listed 174 HIGH license matches and zero CRITICAL.

On `42d9ca80` the full quality run passed 4,113 tests, Ruff, formatting on 983 files and
Mypy on 688 sources. The focused run passed 56 tests. Both API health checks returned `ok`
after removing the temporary PostgreSQL service. The real decoder preserved all RGB and
alpha samples at 0, 127 and 255 and rendered the expected transparent background and red
center for both EPS and SVG.

| Functional check | dev001 log | SHA-256 |
| --- | --- | --- |
| Full quality | `tmp/v1-p13-quality.log` | `e80436379e6ee445352e58c9e3f8c00f0822fd85c8447a9d41246c0cf36c2da9` |
| Focused suite | `tmp/v1-p13-focused.log` | `13a496ccecd3749a381d95cce7b172a9894d7a32373fa22fceb81b8dd08243b3` |
| PNG, EPS and SVG decoder samples | `tmp/v1-p13-alpha.log` | `272b2a6f537bba86f56f09673fa64090c35efe7063aaeda494bab7a45a705627` |
| Desktop/mobile Chromium, 2/2 without retries | `tmp/v1-p13-browser/results.json` | `887a68ebc256566f7026b4203b332ff450f557f5865280b68518c8c188e2c848` |

Both browsers imported the synthetic stored source `work-e2e-stored-docx-images/stored-docx-images-v1`
through the real API, parser, decoder, object store and database. They verified alpha 0/128/255,
source and version binding, confidential classification, explicit save, asset access denial,
idempotent replay and reopening. The source scan on this candidate again reported HIGH DS-0002
on the k3d development node (`tmp/v1-p13-source-scan-output/repository-scan.json`,
SHA-256 `5af2208eed31fb7e6aadfd6ec1af98216eca10e2e2363dd076282b4aa5d3a7f7`).

## Development candidate 97e63d40

The one-shot indexer creates vectors from an authorized saved document with the local gateway.
The dev001 regression starts with an empty index for its synthetic tenant. The first successful
index and a retry through the packaged Python entry point each produced two chunks. Revoking the
group grant during embedding left the index empty. Rolling back a replacement preserved the
old committed chunks. After a new document version was saved, `top_k=1` returned its exact
chunk. The focused run passed 31 cases and the full run passed 4,115 cases.
[Worker invocation and authorization](../RAG_SECURITY_MODEL.md#index-a-saved-document)

The loopback rehearsal used one tenant, one readable document, two chunks and four concurrent
callers on a shared dev001 host with eight logical CPUs and about 63 GiB RAM. Each operation ran
once before sampling. The database, audit, versioned object store and HTTP application were real.
A deterministic local HTTP model supplied embeddings and answers.

To repeat the measurement on dev001, use the isolated candidate Compose configuration and
its test-only `rag-test-minio` service. Hold the host coordination locks and start the test
database and MinIO before running the quality service. The test creates a fresh tenant and
checks the returned citation on every timed query.

```sh
docker compose -p collabio -f "$candidate/docker-compose.yml" -f "$test_override" \
  run --rm --no-deps -T -e SUITE_RAG_TEST_MINIO=1 -e SUITE_RAG_TEST_WORKLOAD=1 \
  quality pytest -qs -o addopts= tests/test_persistent_rag_api.py
```

| Operation | Samples | Errors | p50 ms | p95 ms | p99 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Signed HTTP module discovery | 100 | 0 | 53.84 | 67.99 | 72.30 |
| Authorized search through exact chunk read | 100 | 0 | 217.55 | 295.25 | 309.97 |
| Signed RAG HTTP through citation return | 100 | 0 | 428.21 | 593.09 | 646.96 |

Audit verification covered 416 events for the synthetic tenant in 38.24 ms. Phase 9 acceptance
still requires representative corpus size, user concurrency, model hardware, a daily audit
partition and measurement over the target network. WebSocket broadcast requires an admitted
transport. Mail submission and indexing require the mail service in scope. Measure browser
document open separately from server-side object reads.

## Protected record recovery

The first PostgreSQL point-in-time recovery reached the named restore point and recovered the
expected document bytes. The exact MinIO version had Legal Hold enabled but its HEAD response
lacked Object Lock mode. The former restore check accepted any nonempty deadline, and the
business-record bucket default of 2,555 days fell short of the configured 3,650-day policy.

Commit `77f9d27d` sends the bucket's retention mode and concrete expiry on the protected PUT
alongside Legal Hold. The source write checks the exact provider version, mode, expiry and hold
before committing metadata. Restore requires a deadline at least as late as the manifest.
Bootstrap provisions the 3,650-day business-record default and preserves longer configured
periods. Previously stored versions require a provider inventory and an owner decision for
any shortfall. [Recovery runbook](BACKUP_FAILOVER.md#scope)

The combined candidate repeated the four workloads above. Module discovery, authorized search
and complete synthetic RAG had p95 values of 65.55, 263.67 and 490.84 ms respectively, with
100 calls per workload, concurrency four and zero errors. Verifying 416 audit events took
39.74 ms. The focused run passed 56 tests with PostgreSQL and MinIO. The full run passed
Ruff, formatting for 990 files, Mypy for 692 files and all 4,116 tests.

On dev001, `pg_verifybackup` verified a PostgreSQL 18 base backup taken before the document
write. WAL replay paused at the named restore point between v1 and v2. The exact-version
restore copied the referenced v1 object to a second MinIO instance. Reading the recovered
database against that target returned all 5,242,880 bytes of v1 and no v2 metadata. The
target reported Legal Hold ON and COMPLIANCE through 2036-12-05, covering the manifest's
2036-06-09 deadline. The target database became ready in 3.992 s. Database recovery plus
the verified object copy took 8.013 s, starting from the prepared backup and archived WAL.
The entire measured drill from base backup through final read verification took 23.958 s.
Of 100 exact-version reads at concurrency four, all succeeded (p50 127.18, p95 179.09,
p99 201.34 ms). This measures server-side content access. The production exercise still
requires offsite backup retrieval, independent KMS/decryption, promotion and site signatures.

The verified development bundle is `tmp/v1-readiness-1d498f29/final/development-audit-pack.tar.gz`
on dev001, SHA-256 `0e1418f9c4e1606320a1592525b4240995b7ff785857599f855e6aea83114de8`.
All 1,442 tracked blobs matched the candidate. The offline packaged-runtime smoke and worker
CLI smoke passed. The local image config is `sha256:343aa7044a68a671f82a59a1aa7de7f340025e99f0a0c02daa6ba06074c9ac90`.
The CycloneDX SBOM lists 74 components. With the vulnerability database dated 2026-12-07,
Trivy reported six MEDIUM and one LOW runtime vulnerability, zero HIGH or CRITICAL runtime
vulnerabilities, one MEDIUM secret-detector match and 23 HIGH license matches. The source
scan reported HIGH DS-0002. The following assessment uses refreshed vulnerability databases.
[Checksums and operations record](DEV001_OPERATIONS_LOG.md#2026-12-08-rag-indexing-and-protected-record-recovery)

## Endpoint-independent verification on 2026-12-09

The pinned Trivy updater exhausted its 256 MiB temporary filesystem while downloading the
vulnerability database. The updater now stages downloads on its writable cache volume. The
separate offline scanner used the vulnerability and Java indexes dated 2026-12-09 and embedded
configuration checks. Rescanning the prior runtime, preview renderer and decoder found HIGH
CVE-2026-119373, CVE-2026-119374 and CVE-2026-119379 in Alpine `sqlite-libs` 3.53.4-r0.
The rebuilt images include 3.54.1-r0. Each scan reported six MEDIUM, one LOW and zero HIGH or
CRITICAL vulnerabilities. The decoder still has two CRITICAL license classifications for
Ghostscript and jbig2dec (AGPL-3.0-or-later). Distribution review remains open.
The CycloneDX reports list 74 runtime, 361 preview and 165 decoder components. The scans
also classify 21, 174 and 58 license matches respectively as HIGH. The MEDIUM secret-detector
match in source, runtime and preview points to the previously reviewed public guardrail
identifier in `roadmap_dashboard.py`.

The read-only inventory at `b49563f0` checks every registered version in one tenant's PostgreSQL
snapshot. A dev001 rehearsal wrote a synthetic v1 with the earlier `97e63d40` application and
v2 with the corrected application. Both used the same PostgreSQL and MinIO services. The CLI
reported the v1 lock/deadline mismatch and verified v2. A second tenant's protected version
passed. The empty tenant returned `no_protected_versions`. When the provider was unreachable,
the affected version required review. A repeat with working access passed.
[Inventory procedure](BACKUP_FAILOVER.md#historical-record-protection)

The packaged CLI verified two exact versions before and after restoring them on a separate
MinIO instance. Both inventory reports had the same manifest-set digest. The final candidate
passed 4,122 tests and all four unmocked DOCX browser cases on desktop and mobile. The private
development evidence archive contains 55 verified entries.
[Archive digest, image references and cleanup](DEV001_OPERATIONS_LOG.md#2026-12-09-go-live-checks-without-a-model-endpoint)

The shared dev001 API's `tenant-demo` had two registered manifests and zero candidates requiring
provider protection. This count applies only to that development tenant. Collect the inventory
from each authorized production tenant and retain the results with the deployment reference.

The effective GitHub rules protect `main` and require both GitHub Actions checks. The public
response did not disclose bypass actors, and the repository listed zero deployment environments.
The preceding PR run passed quality and failed at the repository scan before reaching the
image scan. The source scan still reports DS-0002 on the k3d development storage node.
[Repository governance](../REPOSITORY_GOVERNANCE.md) · [PR run](https://github.com/kirchherr/collabio/actions/runs/48130482076)

The PR check at `6fe9d4df` failed during lockfile regeneration. Reproduction on dev001
identified the transitive uvloop update from 0.23.0 to 0.24.0. Commit `e1ecc234` explicitly
binds the tested 0.23.0 version on the platforms supported by Uvicorn. All three generated
locks were byte-identical across two runs. Comparison with the earlier candidate confirmed
identical package versions and hashes. The rebuilt images passed the packaged smoke checks
and repeated scans. The 23 focused inventory and policy tests passed.
[Dev001 verification](DEV001_OPERATIONS_LOG.md#dependency-lock-verification) · [Lockfile CI run](https://github.com/kirchherr/collabio/actions/runs/48367053486)

## Follow-up on 2026-12-15

Technical candidate `c5023966` separates the development storage exporter from K3s,
applies tenant admission limits and enforces three independent image checks. The production
decision remains blocked. The storage exporter has no DS-0002 exception. A fresh node rehearsal
on dev001 needs available inotify capacity. No existing cluster was restarted or migrated.
The image workflow now includes the decoder license decision in the required check. The
tagged publication scope remains runtime and preview. Endpoint sizing, site evidence,
protected deployment environments and independent approvals remain outstanding.
[Follow-up review](GO_LIVE_REVIEW_2026-12-15.md#nachweise-zu-den-drei-folgeaufträgen)

## Review on 2026-12-15

Candidate `153420e4` updates the Alpine Kerberos pin for clean builds. It includes the
`2010609e` changes that isolate the model routes, bound provider replies and apply digest
verification to ordinary Ollama generation. The PR workflow continues evidence collection
after findings. The release workflow checks the repository and verifies each image by digest.
Both change the evidence required before release. On 15 December, the GitHub API still returned
five effective rules on `main` and zero deployment environments.
[Prioritized findings and acceptance conditions](GO_LIVE_REVIEW_2026-12-15.md)

## Acceptance criteria

The 2026-12-08 read-only check of the main dev001 API and database found no configured RAG
model selectors, no gateway-approved local Ollama RAG model and no approved local Ollama
embedding version in PostgreSQL. The operator named `activeblueai` as a possible endpoint.
Commissioning needs the reachable URL, serving protocol, TLS trust and access arrangements
from the application network, the two approved model tags and digests, model-serving hardware,
and the authorized tenant, principal, object and version references. Provide secrets through
deployment Secret references. Run the signed query, access-revocation check and model-service
restart on that deployment before recording site acceptance.

| v1 criterion | Available evidence | Required for acceptance |
| --- | --- | --- |
| Operating documentation | [Backup and failover](BACKUP_FAILOVER.md), [provider operations](SELF_HOSTED_PROVIDER_DEVELOPMENT.md), [promotion](SUPPLY_CHAIN.md) | Exercise install, upgrade, rollback and incident procedures for the chosen site. Record responsible operators and handover. |
| Helm charts | The [Suite API chart and dev001 rehearsal](SUITE_HELM.md) cover digest-pinned install, upgrade, rollback, PVC continuity, external Secret references and two-way network isolation. The [provider stack](../../infra/self-hosted/README.md) supplies separate Rook and OpenBao settings. | Repeat with the approved site image, real OIDC, database roles, object storage and network allowances. Verify authenticated workflows, audit and data recovery across a site upgrade. |
| Backup and restore | [Restore runbook](BACKUP_FAILOVER.md) and [logical and physical recovery](HOSTED_RECOVERY_2026-12-30.md) | Verify production backup, complete WAL coverage and a timed isolated point-in-time restore. Check versions, decryption, retention and legal holds after recovery. |
| Disaster recovery | [Continuity gate](PRODUCTION_CONTINUITY_DEPLOYMENT_GATE.md) and [signing procedure](PRODUCTION_CONTINUITY_SIGNING_CEREMONY.md) | Bind a real offsite restore, fenced promotion and cross-site PostgreSQL, object-store and KMS recovery to one deployment. Change, security and operations independently sign the bundle. |
| Penetration-test fixes | [Threat model](../../THREAT_MODEL.md), regression tests and [supply-chain controls](SUPPLY_CHAIN.md) | Obtain the independent report, scope and release reference. Close critical findings and record fixes or signed risk decisions for high findings. Attach retest references. |
| Audit pack | [Audit/WORM verification](AUDIT_WORM_SNAPSHOTS.md), [release provenance](SUPPLY_CHAIN.md) | Assemble the signed release, SBOM, control results, exceptions and decision for the candidate digest. Independently verify the archive and signatures. |
| Performance | [HTTP, search and recovery load](HOSTED_RECOVERY_2026-12-30.md), [earlier workloads](#development-candidate-97e63d40), [vector fixtures](../../tests/test_vector_benchmark_fixtures.py) and [live pgvector tests](../../tests/test_pgvector_integration.py) | Measure the workloads and thresholds in [Phase 9](../ROADMAP.md#phase-9-security-hardening-performance-und-audit-readiness). Record load, data sizes, percentile sample counts, error rates and topology. |
| GoBD procedures | [Office procedure, technical draft](VERFAHRENSDOKUMENTATION_OFFICE.md), [retention](../../RETENTION_POLICIES.yaml) and [legal holds](../../LEGAL_HOLD_MODEL.md) | Process owners specify the actual systems, roles, periods and audit access for in-scope records, trace a sample through the deployed process, and approve the applicable version. |
| BSI / ISO / OWASP / NIST mapping | The [v1 control mapping](../../COMPLIANCE_MATRIX.md#production-v1-evidence-mapping) binds access, audit, recovery and vulnerability management to references, implementation evidence and residual checks. | Establish site applicability, complete coverage of the scoped frameworks and bind the controls to operating evidence and owner review. |
| Local LLM operations | [Local gateway](../../app/suite/llm_gateway/gateway.py) and Ollama/vLLM adapters | Identify the approved model, checksum, hardware and serving profile. Verify gateway-only inference, denied-policy behavior, restart and capacity on the intended profile. |
| RAG with persistent vector store | The [worker and query profile](../RAG_SECURITY_MODEL.md#persistent-query-endpoint) and [signed API test](../../tests/test_persistent_rag_api.py) cover initial indexing, a CLI retry, exact citations, access revocation, version changes and deletion against PostgreSQL and MinIO. The model service in this rehearsal is synthetic. | Index an approved site corpus with the approved embedding model. Repeat the query, revocation and recovery checks on the target deployment with both real model digests, the site identity provider and workload thresholds. |
| AI governance and human oversight | [AI governance](../AI_GOVERNANCE.md), [real-user admission](PRODUCTIVITY_PILOT_REAL_USER_ADMISSION.md) and [readiness](PRODUCTIVITY_PILOT_REAL_USER_READINESS.md) | Supply accountable purpose, real-user scope, model approval and privacy/workforce decisions. Exercise and review approval, denial, audit and revocation for the target tenant. |

Keep private bundles, raw findings, credentials, personal identifiers and signing material in their designated stores.
Record references, digests and verification results in the release record. [Continuity evidence contract](PRODUCTION_CONTINUITY_EVIDENCE_READ_MODEL.md)

## Reproduce the packaged-policy check on dev001

From `/home/extern/collabio`, use the verified candidate's Compose file and smoke script.
For `42d9ca80` set `candidate=tmp/v1-candidate-20261207-04`. The original runtime evidence
for `32c6adc6` is retained alongside it in `tmp/v1-candidate-20261207-03`.
Read the host coordination rules, inspect projects, containers and listening ports, and acquire
`build.lock` before `docker.lock`. The existing `audit-worm-verify` service builds the same
`runtime` Dockerfile target as CI. It runs offline with a read-only root filesystem and writable tmpfs.

```bash
docker compose -p collabio -f "$candidate/docker-compose.yml" --profile audit-worm-verify build audit-worm-verify
docker compose -p collabio -f "$candidate/docker-compose.yml" --profile audit-worm-verify \
  run --rm --no-deps -T --entrypoint python -e SUITE_DATA_DIR=/tmp/collabio-smoke \
  audit-worm-verify -W error - < "$candidate/tools/runtime_image_smoke.py"
```

Exit zero confirms that the image can load the packaged policies as UID 10001 and reports missing
continuity evidence with runtime and pilot traffic disabled. For a production decision, the signed
evidence bundle and independent signer policy enter the [continuity gate](PRODUCTION_CONTINUITY_DEPLOYMENT_GATE.md) separately.

## Release controls requiring an operator

On 2026-12-07 the dev001 main API had no mounted continuity report or signer policy at its configured paths.
Its productivity pilot switch was off. The check returned only these three booleans. Production-site evidence
must come from the accountable operators for that site.

- Active default-branch rules and the two required GitHub Actions checks were verified on 2026-12-30.
  The environments API returned zero environments. Administrator verification of bypass actors and
  setup of protected staging and production environments remain open. [Repository governance](../REPOSITORY_GOVERNANCE.md)
- The separate non-root storage exporter resolved the former HIGH DS-0002 without
  an exception. Verify [host capacity and udev readiness](SELF_HOSTED_PROVIDER_DEVELOPMENT.md#inotify-capacity-before-starting-nodes)
  before commissioning new development nodes.
- Obtain the target deployment reference, allowed model and data scope, independent penetration-test report reference and signed continuity evidence from the accountable owners. Verify the three signatures against the independently managed trust policy before a production decision.
