# Backup And Failover

This is the practical operating culture for Collabio backups and failover.

The rule is simple: a backup does not count until it has a checksum, a restore check, an owner, and a recurring drill.

The second rule is just as important: every new durable component must update this continuity model before it can be treated as production-ready.

## Scope

### Historical record protection

For versioned S3 business records, compare the exact provider version's Object Lock mode,
retain-until instant and Legal Hold with the source storage manifest. The supplied
`rp-gobd-10y` policy requires 3,650 days. A prior development bucket defaulted to 2,555 days.
The write path now checks protection before publishing source metadata. Recovery checks the
target version against the manifest deadline even when a Legal Hold is active.

When upgrading an existing deployment, inventory previously stored protected versions and
compare their provider controls with their manifests. A bucket-default change applies to
future writes. Record short or missing protection for reconciliation by the retention owner.
If a protected PUT succeeds but control verification fails, the provider version remains
available for reconciliation and the repository does not publish a successful write receipt.

Run the read-only historical inventory once per authorized tenant using the candidate runtime,
the PostgreSQL application role and S3 credentials scoped to version metadata for that tenant.
Use the existing PostgreSQL workspace-source and S3-compatible content-store settings. For a
restored store, use its configured restore-reference resolution mode. The database supplies a
consistent snapshot of registered manifest versions. The scanner compares provider metadata,
exact version, lock mode, minimum deadline and Legal Hold without requesting document bytes.

```sh
python -m suite.operations.record_protection_inventory --tenant "$tenant"
```

Keep the JSON Lines report with the site and image references. Findings identify versions by
manifest digest and report the first failing check for each version. The final row gives counts
and a digest of the manifest set. Exit 0 requires at least one verified protected version and
zero findings. Exit 2 distinguishes `review_required` and `no_protected_versions` in the
summary. Exit 1 or a missing final summary indicates an incomplete run. Reconcile unregistered
objects separately through the source-content recovery inventory.

### Native Office recovery

Native Office documents, reviews and suggestions (migrations 0083/0084/0085) belong to both PostgreSQL and object-storage recovery. Preserve
`office.documents`, append-only `office.document_versions`, `office.review_threads`, append-only `office.review_events`,
append-only `office.text_suggestions` and `office.text_suggestion_decisions`,
current ACLs, module features, source metadata and write
receipts together with the exact canonical JSON object versions. Restore validation pins forced RLS, column-level head
update grants and the complete creator-ACL/source-binding/head-guard functions to the migration, so matching drift on both
systems still blocks recovery. The Office ACL inventory includes every direct grantee, MAINTAIN, legitimate owner
rights and effective column grants; unknown grantees and runtime grant options are rejected. The nine review state,
event-chain, anchor and payload CHECK constraints are bound to their canonical definitions. Review checks also pin exact saved-version anchors, thread head transitions and
COMMENT source/receipt bindings; quotations and discussion bodies require their exact S3 versions. The nonempty proof
must restore creation, reply, resolve and reopen events as well as documents. The foundation gate requires the Office
schema/control result explicitly; the separate nonempty product proof is also required before rollout. See
`docs/modules/OFFICE_NATIVE_DOCUMENTS.md` and the guarded nonempty proof in `docs/operations/WORK_E2E.md`.

Suggestion recovery also pins all canonical proposal/decision constraints, grants and complete source-binding
functions, including the deferred trigger requiring a decision for every internal acceptance version. The nonempty
proof must include accepted and rejected proposals, exact original and replacement bytes, source receipts and accepted
result content/hash/predecessor. Current ACL denial and read-only restored services remain mandatory. Identical drift
in source and restore must fail these controls; the prior review-only proof does not cover migration 0085.

Roadmap 262 adds optional paragraph/heading alignment and spacing to native JSON. These attributes belong to the
existing exact-version document/source-object domain; no new SQL table or migration is needed. Never normalize old
canonical payloads during recovery. A fresh nonempty proof must compare an unchanged legacy version and historically
different formatting profiles through exact bytes, source hashes and receipts. Document and version inventories must
follow every page, using existing active principals with current parent ACLs and no synthetic grants. Prior recovery
snapshots and reports remain retained. Rollback editors must understand these attributes before edits are admitted.

Roadmap 263 adds optional native textStyle marks for strict font sizes and named colors. These use the same exact-version
document/source domain. The fresh proof must retain old canonical bytes and two distinct saved character profiles,
in addition to the existing paragraph, review and suggestion proofs. Its fixed target is collabio_work_e2e_263_restore;
retain the earlier 257 and 262 targets, dumps and receipts. No new SQL migration or continuity domain is introduced.
The 2026-09-22 development drill passed with 460 documents, 935 versions and 1,045 source objects, including one
unchanged legacy character version and two saved size/color profiles. Complete ACL/receipt/review/suggestion evidence
and retained earlier targets are recorded in `docs/CURRENT_HANDOFF.md`; this is synthetic development evidence.

Roadmap 268 document-owned images and Roadmap 269 crop geometry share this existing continuity domain. Retain every
normalized ATTACHMENT rendition, parent ownership, source manifest and write receipt, including unattached uploads;
document versions contain the exact asset/version/hash binding and optional source-pixel crop. Never regenerate
renditions or discard cropped-away pixels during recovery. The fresh 269 proof uses its own checked dump, receipt and
`collabio_work_e2e_269_restore`, preserving all earlier synthetic targets. It compares all retained image bytes and
every saved binding, and requires a reset version immediately following a cropped version of the same document-owned
asset and rendition. Complete document/style/format/review/suggestion and current ACL evidence remains mandatory.
Use compatible readers after rollback; a pre-crop reader rejects the new attributes. The exact proof and both release
gates must pass before API rollout. This is synthetic development recovery, not production continuity admission.

Roadmap 270 adds optional image wrap side/gap to the same immutable JSON domain. Its fresh proof uses
`collabio_work_e2e_270_restore` and a separate checked dump/catalog/receipt, retaining all six older synthetic targets.
Require consecutive left, right and block-reset versions of the same document-owned rendition with unchanged crop,
plus the prior crop/reset, complete document/asset/receipt and authoritative ACL checks. Layout is never reconstructed
from browser pixels during restore. A pre-wrap reader is incompatible; retain compatible historical reads on rollback.

Roadmap 271 adds the root-only `pageBreak` leaf to the same exact-version JSON domain.
Use the separate `collabio_work_e2e_271_restore`, checked dump/catalog/receipt and
`office-native-page-break-recovery-proof.json`; retain all seven earlier synthetic targets.
Require the designated three-version legacy/insert/remove chain, exact boundary positions,
canonical hashes and predecessor links, alongside all existing document/image/crop/wrap,
review, suggestion, receipt and current-ACL checks. An empty fixture or a matching count
alone is insufficient. Compatible readers are required after rollback. No new SQL migration,
source domain or production continuity admission is introduced.

This model covers the whole suite trajectory:

- PostgreSQL metadata, policies, audit events, vector worker audit events, embedding model approval audit events, migration history, vector metadata, and embedding model version approvals.
- File-backed development policy and registry data.
- Source object metadata, object manifests, object storage, WORM records, office documents, collaborative state, mail messages, attachments, parser artifacts, export packages, and audit snapshots.
- KMS references, secret-manager state, key rotation evidence, and destruction evidence.
- Search indexes, vector indexes, indexing checkpoints, benchmark reports, and rebuild cursors.
- AI control-plane registries, model artifacts, prompt/tool policy, and approval policy.
- Voice transcripts, e-discovery exports, observability evidence, release artifacts, background jobs, and outbox state.

It is intentionally lightweight. The repository implements development backup commands, a machine-readable policy and
a fail-closed production continuity deployment gate. Actual production topology, PITR repositories, object-store
replication and current drill evidence remain deployment-owned infrastructure work and must not be inferred from code.

## Culture

- Backup and restore are part of feature delivery, not an operations afterthought.
- No new persistent component ships without a continuity domain, backup target, restore drill, and failover mode.
- Restore drills are more important than backup counts.
- RPO and RTO are explicit per target.
- Failover starts manual and documented; automation is added only after the manual path is rehearsed.
- Backups containing tenant data are classified data.
- Production backups must be encrypted, off-host, access-controlled, and covered by retention and legal hold rules.
- Audit and backup evidence must be hashable and exportable.
- PostgreSQL audit event rows, legacy checkpoints/exports, v2 asymmetric KMS checkpoint signatures, and exact-version WORM receipts must be restored together before an audit chain is trusted.
- A v2 audit snapshot restore must re-read the recorded object version, reproduce the bundle and manifest hashes, verify the detached signature against the recorded provider key, and re-check Compliance retention, Legal Hold and SSE-KMS controls before audit service resumes.
- Vector worker audit events must remain in the deployment audit chain and survive restore verification before recovered vector indexes are trusted.
- Embedding model approval and retirement audit events must be restored with the registry state before source indexing resumes.
- Source object restores must prove metadata and content still match their canonical manifest and content hashes.
- Storage object restores must prove storage manifest hash, object version ID, bucket profile, KMS reference, object-lock configuration, and legal-hold evidence.
- KMS restores must prove adapter policy, key-reference evidence hashes, rotation evidence, cryptoshred manifests, destruction evidence, and no plaintext key export.

Migration `0075` adds `collabio.audit_snapshot_checkpoints_v2` and `collabio.audit_worm_snapshot_receipts_v2`. Both are part of the critical `audit_evidence` PostgreSQL continuity domain; signed bundles and their exact protected object versions are part of `object_storage_records`. The one-shot workflow and real-provider acceptance boundary are defined in `docs/operations/AUDIT_WORM_SNAPSHOTS.md`. A storage write without a PostgreSQL receipt is retained as reconciliation evidence, never silently removed.
- Encrypted object restores must prove envelope manifest hash, ciphertext hash, AAD hash, wrapped data key hash, rewrap evidence hash where present, and KMS evidence hash before decrypting.
- Cryptoshredded object restore evidence must prove source manifest hash, retention manifest hash, cryptoshred manifest hash, KMS destruction evidence hash, and the no-plaintext-key-export claim.
- Restore drills must produce a restore drill report hash that can be recomputed from the report payload.
- Content hash verification must use the shared verifier so write, read, restore, parser, and export checks produce comparable evidence.
- Retention manifest restores must prove retain-until, policy snapshot hash, WORM requirement, Object Lock mode, and Legal Hold state.
- Legal Hold restores must prove hold decisions, release decisions, matter references, source versions, and retention re-evaluation evidence.
- Object-store failover must preserve bucket profile evidence, version IDs, Object Lock posture, retention configuration, and legal-hold state.
- Rebuildable indexes still require checkpoint, rebuild order, freshness, and integrity checks.
- Vector index rebuilds must verify metadata schema, embedding model version approvals, embedding dimensions, ACL hashes, ACL versions, lifecycle state, source checkpoints, and benchmark report hashes before ANN candidates are trusted.
- Secrets and key material are recovered through KMS/secret-manager mechanisms, never through plaintext dumps.

## Continuity Domains

The machine-readable policy in `docs/operations/backup_failover_policy.json` tracks continuity domains across the roadmap:

- tenant IAM and authorization
- PostgreSQL metadata
- audit evidence
- source object metadata, source-object storage manifests, source-object write receipts, and object storage records
- KMS metadata and secrets configuration
- office documents and collaboration state
- mail messages, threads, attachments, and security evidence
- parser worker artifacts
- search and vector indexes
- AI control plane and model artifacts
- voice transcripts
- e-discovery exports
- observability evidence
- repository and release configuration
- background jobs and outbox state
- module registry state and tenant module lifecycle
- CRM/ERP business records, GoBD-relevant records, and SQL Server migration evidence
- knowledge-base article versions, source-object write receipt hashes, source attachments, and publication approvals
- LMS courses, enrollments, completion evidence, and certificates
- tasks, activities, assignments, workflow state, and due dates
- incident reports, tickets, immutable event chains, SLA state, explicit approval records, communications, and escalation evidence
- time entries, corrections, approvals, and export metadata

The CRM runtime bootstrap is an explicit predecessor of the API. Backup depends only on healthy PostgreSQL and
preserves the existing state without running migrations or seeders. Account, contact, activity and note tables must
enter the same checksum, catalog, row-count, RLS and independent-restore proof as the rest of the backend; any required
bootstrap is a separate explicit operation before the corresponding post-change proof.
The Tasks & Activities runtime follows the same rule. Migrations `0059`, `0077`, `0079`, and `0081` place
task, activity, authoritative ACL, creation-receipt, append-only lifecycle-transition, and versioned
assignment/due-date amendment state inside the PostgreSQL backup domain. The isolated restore drill
verifies exact rows, Forced RLS, append-only policies, both chain triggers, the shared tenant/task
mutation-serialization trigger, assignment ACL handover, authz-admin insert-only writes, and
application read-only grants before `restore_ready` can be true. Every future task mutation must use
the same serialization domain or add an explicitly restore-verified equivalent.
The Time Tracking runtime is part of that release gate from its first productive change. Migrations
`0060`, `0078`, and `0080` add entries, linked approval state, append-only approval decisions,
versioned corrections, exact correction-request/resubmission bindings, authoritative ACLs, and
metadata-only creation receipts to the `time_tracking_records` continuity domain. Source and
isolated target must both prove exact rows, Forced RLS, append-only policies, both chain triggers,
authz-admin `SELECT`/`INSERT` only, and application read-only grants. Any missing trigger or unsafe
application write grant blocks `restore_ready`.


When a future feature introduces a new stateful subsystem, one of these domains must be updated or a new domain must be added in the same change.

### Office edit future-state contract

The `office_edit_adapter.v1` GenOffice evaluation is metadata-only. It adds no editor database, draft store, session
store, source import, candidate object, or worker artifact. Its application output is an event in the existing append-
only audit domain. ADR-0062 additionally creates a tenant-free supply-chain report for the exact source archive,
selected-source manifest, dependency manifest, and remaining admission gates. Therefore this evaluation does not claim
an editor backup or failover proof.

The exact source archive and its admission report are retained in the immutable supply-chain artifact store together
with vendored registry metadata and exact package archives, byte-provenance reports, pre-build and runtime-image SBOMs,
schema receipts, scanner/DB metadata, vulnerability decisions, build digests, and signed provenance. They are rebuild
and release-recovery inputs, not tenant backup payloads. The retained supply-chain set now includes raw npm
signature/Sigstore bundles, the exact Node/npm/image receipt, the Fulcio certificate and Rekor inclusion material, and
the hash-bound no-network admission report. It also includes the 21 exact lock-integrity-verified runtime package
archives, their collection manifest, the offline LICENSE/NOTICE/trademark/enterprise-scope dossier, the human legal
decision JSON Schema, the npm-gitHead-bound supplemental source license where a package omitted its full text, and any
future detached-signature-verified legal record. ADR-0066 additionally retains the deterministic
`GENOFFICE_THIRD_PARTY_NOTICES.txt`, its report, the internal OSS decision and signer-policy schemas, any installed public
signer policy, the policy-bound non-effective signing request, its exact canonical signature-message bytes, both public
structured external signature responses, the assembled two-person decision envelope, and its development-only
admission report. The request validity window, signer assignments, request/message hashes and write-once output modes
are part of restore verification. ADR-0068 adds the solo-founder public policy and schemas, maximum-30-day request,
exact message, one structured response and final exception report as a distinct evidence set. Restore verification
must confirm that `two_person_control_verified=false`, every runtime flag is false and the exception is still active;
an expired report remains audit evidence but cannot authorize a rebuild. Signing keys are KMS/secret-manager state and
never Collabio backup payloads. After authorization, ADR-0067 additionally retains the
normalized development build-context TAR, its embedded manifest and its external report. A restore must verify every
evidence digest, request/message binding, signer-policy hash in the signed payload, decision or exception signature,
authorization mode, usage-profile boundary, context TAR and embedded manifest before an Office worker can be rebuilt.
Registry or license metadata
presence without the retained cryptographic bytes, dossier and exact notice remains insufficient.

ADR-0070 adds a separate synthetic runtime-proof generation. Back up its deterministic fixture bytes and manifest,
canonical `runsc-kvm` sandbox profile, raw Docker HostConfig inspection, hash-preserving access receipt, host-runtime
verification, final container state, sandbox probe report, public two-person signer policy, request/message, detached
public responses, envelope and authorization report. Private keys, proof scratch and generated document content are
prohibited backup artifacts. A restore must verify access scope and modes, container ID/hostname and image-digest
binding, image-bound probe code, the exact two read-only mounts, absent host devices, empty in-process capability sets,
both distinct signers and every worker/corpus/sandbox hash. A zero-byte host-verifier receipt fails restore validation.
Keep the restored authorization non-executable: its historical validity window is evidence, never permission for a new
run.

ADR-0071 adds the engine-independent DOCX Quick-Edit preflight bundle. Back up the exact policy and schemas, all 19
synthetic fixture bytes and their manifest, metadata-only fixture/evaluation reports, the source-blind revalidation
report and the hard-closed harness-admission report. Restore verification must reproduce every byte and report hash,
the `3/16` allow/reject decision split, signed-original retention state, `invalidated_by_edit` derivation rule and the
absence of content in reports. It must also prove that no archive was extracted, no engine/network/persistent document
write occurred and the harness remains denied unless separately valid runtime and executable-image admissions exist.
The comparison matrix and future engine output are new evidence generations, never inferred from this bundle.

ADR-0072 adds the engine-independent Fidelity Study control plane. Back up its canonical policy and ten schemas, exact
three-engine-by-three-fixture plan, three metadata-only structural baselines and hard-closed readiness report. When real
runners become authorized, also retain public signer policies, signed result envelopes, exact engine/environment/font
identities, output/preflight/structure/Open-XML/CDR/comparison/receipt evidence, threshold-calibration records and human
review records. Restore must verify all hashes and detached signatures, the exact assignment order, distinct signer key
per engine, source-blind attestations and every referenced evidence byte. A signed matrix alone remains insufficient:
missing artifact verification, calibrated thresholds or human review keeps compatibility and spike completion false.
Private runner keys, credentials, Office profiles, decrypted scratch, tokens and transient raw RGB are prohibited backup
artifacts. Historical runtime authorization never permits a new engine execution after restore.

ADR-0073 adds the independent source-blind evidence-verification generation for each signed runner result. Retain the
execution receipt, candidate DOCX, output preflight and structural fingerprint, strict Open XML and font reports,
reference/candidate study CDR manifests, visual comparison manifest, signed envelope and verification report. Restore
must rebuild the receipt file inventory from exact bytes, reject links or unexpected files, rerun DOCX preflight and
structure analysis, verify every retained CDR page hash and reproduce every retained RGB measurement. Raw RGB is
transient and may expire only after required hash and review evidence is retained; its absence means visual evidence
cannot be independently reverified. A successful restored evidence report still leaves thresholds, human review,
compatibility and Quick Edit completion false. Private keys, credentials, runner profiles, tokens and scratch remain
prohibited.

The versioned `security/apparmor/usr.bin.runsc` host profile and its installer/verifier are part of host-rebuild state.
Restore them from Git, install only after byte review, and verify that the primary global Ubuntu AppArmor userns
restriction remains enabled. Record the separate unprivileged-unconfined setting and change it only after a shared-host
impact review. Never back up or restore a host-wide override that disables the primary restriction.
Preserve the versioned additive `runsc-kvm` installer/verifier and the root-only pre-change Docker daemon configuration
on the host. Rebuild verification must prove bare metal, the KVM device/modules, exact AppArmor bytes, the primary
restriction, the recorded additional setting, exact `--platform=kvm` runtime arguments and preservation of every
container across Docker reload.

The first content-capable Office edit change must update this policy and its restore drill in the same commit. The
`office_documents` domain already reserves these future durable artifacts:

- draft journals and explicit draft checkpoints;
- immutable source versions and saved candidate versions;
- collaboration manifests without reusable session credentials;
- append-only edit receipts bound to tenant, source version, candidate version, ACL version, policy hash, engine source
  commit, worker image digest, and content hashes;
- signed-original preservation and derived-version signature state;
- Office edit policy/engine manifests and non-empty recovery drill reports.

Worker scratch, decrypted copies, browser session tokens, WOPI access tokens, and transient locks are prohibited backup
artifacts. After failover, editing remains closed until SourceObject metadata and exact content versions reconcile,
retention/Legal Hold/KMS bindings pass, draft-to-candidate lineage and receipts verify, stale sessions are abandoned,
and a fresh Office edit admission gate succeeds. Recovered drafts never become saved versions, business records, or WORM
records implicitly.

A future WOPI adapter must additionally define lock expiry, callback replay, unsaved-change recovery, proof-key
rotation, and split-brain behavior. These controls remain separate from Quick Edit and canonical PDF preview.

## Current Dev Commands

Create a PostgreSQL logical backup:

```bash
docker compose run --rm backup
```

The backup service depends only on a healthy PostgreSQL service. It must not start migrations, seeders, runtime
bootstraps, workers, or application services. Run any desired bootstrap explicitly before the backup. This preserves
the current schema as a real pre-migration recovery point.

Verify the newest local backup checksum and pg_restore catalog:

```bash
docker compose run --rm backup-verify
```

Verification consumes the newest existing dump and must not create another backup or run migrations implicitly.

Restore the newest dump into the isolated PostgreSQL target and compare source and target state:

```bash
docker compose run --rm postgres-restore-drill
```

The command emits metadata-only `postgres_restore_drill_report.v1`. It binds the dump SHA-256 to the successful loader receipt and verifies the current migration catalog, schemas, relations, exact table row counts, RLS policies, constraints, indexes, triggers, extensions, service roles, and grants. It never emits row values. The target is recreated from scratch and is addressed independently from the source database.

Run the complete backend release proof:

```bash
docker compose run --rm backend-foundation-completion-gate
```

The command emits `backend_foundation_completion_gate.v1`. It is green only when Tenant/IAM, append-only Audit, Module Registry, productivity pilot preflight, admission, traffic-scope, and start-authorization controls, the migration catalog, isolated PostgreSQL restore, persistent SourceObjects, tenant scope, and independent exact-version MinIO restore all pass with metadata-only evidence. Production PITR, encrypted off-host backups, HA promotion, and cross-site failover remain a separate deployment gate with independently supplied evidence.

Prepare the three external signatures through the private-key-free no-network workflow in
`docs/operations/PRODUCTION_CONTINUITY_SIGNING_CEREMONY.md`.

Evaluate production continuity evidence without executing a deployment or failover:

```bash
docker compose --profile production-continuity run --rm \
  -v /secure/operator-evidence/production-continuity.json:/evidence/production-continuity.json:ro \
  -v /secure/operator-evidence/production-continuity.dsse.json:/evidence/production-continuity.dsse.json:ro \
  -v /secure/operator-trust/production-continuity-signers.json:/trust/production-continuity-signers.json:ro \
  production-continuity-deployment-gate
```

The command emits `production_continuity_deployment_gate.v2`. It validates fresh hash-only evidence for PostgreSQL WAL
continuity and isolated PITR, encrypted immutable offsite restore, HA fencing and manual promotion, cross-site
PostgreSQL/Object Storage/KMS recovery, tenant isolation, Object Lock/retention/legal hold, RPO/RTO and three distinct
approvals. The evidence digest, deployment and backup policy must also be bound into one canonical in-toto Statement in
a DSSE envelope signed by separate change, security and operations Ed25519 keys. The trust policy contains public keys
only and is mounted independently; private keys remain in the accountable operator, HSM or KMS boundary. The service
has no network and cannot deploy, promote, switch traffic or write business data. See
`docs/operations/PRODUCTION_CONTINUITY_DEPLOYMENT_GATE.md`.

The productivity-pilot runtime switch fails closed unless its configured report path contains a hash-valid ready gate
and `SUITE_PRODUCTION_CONTINUITY_SIGNER_POLICY_PATH` resolves to the same valid, non-revoked trust policy.

Bind the restored foundation to the productive CRM, Tasks, and Time Tracking API package:

```bash
docker compose --profile restore-drill run --rm business-backend-release-gate
```

The command emits metadata-only `business_backend_release_gate.v1`. It verifies the persisted foundation hash, live API health and OpenAPI operations, installed module packages, required migration versions, PostgreSQL backend selection, and restored write controls. It performs no tenant activation and no business write. See `docs/operations/BUSINESS_BACKEND_RELEASE_GATE.md`.

Prepare an explicitly selected tenant for a controlled productivity pilot without starting it:

```bash
SUITE_PRODUCTIVITY_PILOT_TENANT_IDS=tenant-demo \
  docker compose --profile restore-drill run --rm productivity-pilot-preflight-gate
```

The metadata-only `productivity_pilot_preflight_gate.v1` binds the business release hash to selected tenant module states, required/forbidden feature flags, the seven-operation route contract, five monitoring controls and four non-destructive rollback controls. Ready reports are persisted for tenant-scoped admission. The append-only `productivity_pilot_traffic_scope_enforcement.v1` and time-bounded four-eyes `productivity_pilot_start_authorization.v1` are created by migrations 0062 and 0063. Migration 0064 adds `productivity_pilot_runtime_window.v1` and `productivity_pilot_runtime_observation.v1`; migration 0065 adds the metadata-only `productivity_pilot_closure_report.v1`. Migrations 0061 through 0065 plus the PostgreSQL restore drill verify preflight, admission, traffic-scope, start-authorization, runtime-window, runtime-observation, and closure-report tables, forced RLS, exact role grants, append-only policies, mutation-rejecting triggers, and exact row recovery. Traffic remains default-deny until an active authorization and designated-user runtime window exist and `SUITE_PRODUCTIVITY_PILOT_RUNTIME_ENABLED=1`; the deployment switch defaults closed, can stop managed traffic immediately, and restored start or closure records never open traffic by themselves. See `docs/operations/PRODUCTIVITY_PILOT_PREFLIGHT.md`, `docs/operations/PRODUCTIVITY_PILOT_ADMISSION.md`, `docs/operations/PRODUCTIVITY_PILOT_TRAFFIC_SCOPE.md`, `docs/operations/PRODUCTIVITY_PILOT_START_AUTHORIZATION.md`, `docs/operations/PRODUCTIVITY_PILOT_RUNTIME_WINDOW.md`, and `docs/operations/PRODUCTIVITY_PILOT_CLOSURE_REPORT.md`.

Migration 0066 extends the mandatory continuity contract with append-only
`productivity_pilot_real_user_nomination.v1` and `productivity_pilot_real_user_admission.v1`
records. The restore drill verifies both tenant-RLS tables, no-update/no-delete policies,
mutation-rejecting triggers, exact `collabio_authz_admin` grants, and exact row recovery. These
records contain participant hashes and evidence manifests only; restoring them never activates
runtime or traffic. See `docs/operations/PRODUCTIVITY_PILOT_REAL_USER_ADMISSION.md`.

Migrations 0067, 0068, and 0071 extend and harden the same mandatory continuity contract with hash-only
`productivity_pilot_real_user_runtime_window.v1` and
`productivity_pilot_real_user_runtime_observation.v1` records. The restore drill verifies both
tables, forced tenant RLS, append-only policies and triggers, exact grants, and exact row recovery.
Restored records contain tenant-bound principal hashes only and never reopen the deployment
kill-switch. See `docs/operations/PRODUCTIVITY_PILOT_REAL_USER_RUNTIME_WINDOW.md`.

Migrations 0069 and 0070 add and harden the mandatory hash-only `productivity_pilot_real_user_closure_report.v1` state.
The restore drill verifies its exact rows, forced tenant RLS, short stable no-update/no-delete policy
names, append-only trigger, and `collabio_authz_admin` grants. A restored closure contains no raw
principal IDs and never opens traffic. See
`docs/operations/PRODUCTIVITY_PILOT_REAL_USER_CLOSURE_REPORT.md`.

`productivity_pilot_real_user_readiness.v1` adds no durable state. It is rebuilt after restart,
restore, or failover from the authoritative real-user nomination, admission, start, runtime,
observation, and closure ledgers. Every read revalidates hashes and current-cycle bindings; stale
prior-cycle evidence is not promoted and invalid evidence fails closed. See
`docs/operations/PRODUCTIVITY_PILOT_REAL_USER_READINESS.md`.

Migration 0076 adds the tenant-scoped append-only `collabio.mvp_pilot_decision_records` ledger. Restore
verification covers forced RLS, no-update/no-delete policies, the append-only trigger, least-privilege
grants, exact row recovery, decision/context hashes, and absence of reason or confirmation plaintext.
A restored `go` record is evidence only and never reopens admission, module activation, traffic, or pilot
start. See `docs/operations/MVP_PILOT_DECISION_CAPTURE.md`.

The 2026-07-31 technical proof restored 63 migrations and 70 tables, including exactly one metadata-only start authorization row with evidence hash `sha256:9306b1e1d2e0706d1236c99792f9a6531747cd73f4acdc3fc399e70fcef32fd7` on both source and isolated target. PostgreSQL restore report `sha256:0cec6b8bfea24eae57708ef3242b77f1866abb86666bdf67f25f45c1b3dc789f` and backend completion gate `sha256:633fcd6cd938ce355964a721b74c363d983041a32f90a93e8eb7a1a9ca93202c` were green. The deployment switch was closed after the request proof.

Knowledge Base migration `0082` binds creator article grants and inherited version ACLs to the metadata transaction.
Restore `collabio.object_acl_entries` with the article/version records; verify the
`knowledge_base_articles_bind_acl` and `knowledge_base_article_versions_bind_acls` triggers, active-only inheritance,
audit references and tenant isolation. PostgreSQL snapshots include trigger enablement, full function definitions,
ownership, security mode, search path and execution privileges. The IAM gate requires the KB functions' bodies to
match the authored migration and denies PUBLIC/runtime execution. Missing, disabled or drifted controls close the
gate even when source and restored target agree; restoration never recreates access from owner fields or browser claims.

Knowledge Base writes serialize tenant mutations and revalidate the approved version/restore state before source
storage and receipt insertion. Source/restore evidence is checked within the committing transaction and returned from
that snapshot. Backup coverage includes the approval lineage, source receipt and manifest, article/version metadata,
ACLs and evidence together; source bytes remain subject to exact-version object recovery and orphan reconciliation.
The authoring routes require an enabled module and write feature after recovery. Compliance evidence access while
disabled does not permit article writes, tenant activation or indexing.

Run the Knowledge Base runtime reconciliation worker after a restore drill or before a production-write activation:

```bash
docker compose run --rm kb-runtime-reconciler
```

The worker emits metadata-only `knowledge_base_runtime_reconciliation_run_report.v1` evidence with selected and skipped tenants, retry attempts, alert severity, runtime reconciliation evidence hashes, and bound restore drill report hashes.

Run the module registry operations drill after migrations, before module API smoke checks, and after restore drills:

```bash
docker compose run --rm module-registry-drill
```

The drill emits metadata-only `module_registry_operations_report.v1` evidence for seed/backfill/repair readiness, required migration versions, worker discovery, lifecycle audit event expectations, and module-registry backup artifacts.

Before LMS package installation approval, call `GET /v1/platform/modules/families/lms/restore-drill-evidence`. The endpoint emits metadata-only `lms_restore_drill_evidence.v1` with an evidence hash for `lms_training_records`, verifies the `0045`/`0046` migration boundary, RLS/tenant isolation, retention, Legal Hold, KMS/audit references, and confirms that no LMS package installation, tenant module state, runtime, worker, or content payload is created.

Before a Tickets & Incidents pilot, call `GET /v1/platform/modules/families/tickets-incidents/storage-migration-evidence` and `GET /v1/platform/modules/families/tickets-incidents/restore-drill-evidence`. The restore evidence covers module migrations `0051` through `0054` plus `0074`, `tickets.ticket_items`, immutable `tickets.ticket_events`, append-only `tickets.tenant_admin_activation_approval_records`, append-only `tickets.activation_dry_run_execution_approval_records`, and append-only `tickets.controlled_pilot_receipts`, including RLS, tenant isolation, event ordering/foreign keys, uniqueness, retention, Legal Hold, KMS, audit references, SLA state, scoped catalog installation, and no-content-payload checks.

The explicit human execution approval is recorded through `POST /v1/platform/modules/families/tickets-incidents/activation-dry-run-execution-approval-records` as hashes and references only. The record does not install, provision, dispatch, execute, or activate anything. After a restore, all `/v1/tickets*` routes must remain closed until the module package, tenant lifecycle state, migration manifest, feature flags, and controlled-pilot receipt chain have been restored and validated. Admission uses `POST /v1/platform/modules/families/tickets-incidents/controlled-pilot/admission` and must leave the tenant `disabled`. A separate exact human confirmation at `POST /v1/platform/modules/families/tickets-incidents/controlled-pilot/enablement` records authorization before opening exactly four item/event read/write features. Restore evidence must include ticket/event/approval/pilot-receipt row counts, the append-only event and pilot receipt chains, approval uniqueness, active Legal Hold behavior, and the approval, admission, authorization, and completion evidence hashes before the controlled pilot can resume.

Operators must read `GET /v1/platform/modules/families/tickets-incidents/controlled-pilot/status` before each pilot transition and continue only with its reported next stage. The status read model adds no durable state. Tenant activation-readiness approvals are stored tenant-scoped and append-only in PostgreSQL by migration `0074`; raw confirmation text is excluded. The status recomputes the execution-approval boundary from tenant ID plus the durable tenant-admin approval, restore, and feature-manifest hashes, validates the persisted receipt chain and module state, and fails closed at `evidence_invalid`. A restore must reproduce the same trusted boundary and receipt-chain status before business API access resumes.
The following control-chain evidence names remain part of backup and audit compatibility until the controlled pilot replaces them with operational receipts:

- `activation-dry-run-execution-gate`: Tickets & Incidents activation dry-run execution gate hash
- `activation-dry-run-execution-request-boundary`: Tickets & Incidents activation dry-run execution request boundary hash
- `activation-dry-run-executor-runtime-boundary`: Tickets & Incidents activation dry-run executor runtime boundary hash
- `activation-dry-run-execution-preflight`: Tickets & Incidents activation dry-run execution preflight hash
- `activation-dry-run-execution-receipt-boundary`: Tickets & Incidents activation dry-run execution receipt boundary hash
- `activation-dry-run-result-persistence-boundary`: Tickets & Incidents activation dry-run result persistence boundary hash
- `activation-dry-run-execution-activation-boundary`: Tickets & Incidents activation dry-run execution activation boundary hash
- `activation-dry-run-execution-start-boundary`: Tickets & Incidents activation dry-run execution start boundary hash
- `activation-dry-run-execution-dispatch-boundary`: Tickets & Incidents activation dry-run execution dispatch boundary hash
- `activation-dry-run-execution-worker-boundary`: Tickets & Incidents activation dry-run execution worker boundary hash
- `activation-dry-run-execution-final-readiness-gate`: Tickets & Incidents activation dry-run execution final readiness gate hash
- `activation-dry-run-execution-approval-boundary`: Tickets & Incidents activation dry-run execution approval boundary hash
- `activation-dry-run-execution-approval-records`: Tickets & Incidents activation dry-run execution approval record hash
Run the Legacy SQL discovery intake drill before any real SQL metadata worker command is scheduled:

```bash
docker compose run --rm legacy-sql-discovery-intake
```

The drill emits metadata-only `legacy_sql_discovery_intake_operations_report.v1` evidence. It verifies that a
tenant-scoped discovery request, approval reference, connector policy hash, and approved host profile can produce a
redacted metadata-worker command view. The report includes the intake evidence hash and redacted command hash, but no
Secret reference, DSN, real connection execution, import dry-run, import write, raw data import, or destructive action.

Persist Legacy SQL evidence hashes in the tenant-scoped ledger before any real Legacy SQL connection is approved.
`collabio.legacy_sql_evidence_ledger` stores metadata-only `legacy_sql_evidence_ledger_entry.v1` records with RLS,
append-only policies, restore-evidence hashes, evidence type, source-system reference, related evidence hashes, and
status. It must not store report payloads, table data, DSNs, Secret references, sample values, raw rows, or import write
payloads.

The intake and readiness drills can append their report hashes to this ledger by setting
`SUITE_LEGACY_SQL_EVIDENCE_LEDGER_WRITE=true` and providing `SUITE_LEGACY_SQL_EVIDENCE_LEDGER_RESTORE_HASH`. The write path
keeps stdout reports unchanged and persists only hashes plus metadata-only status fields, so restore drills can bind
ledger entries back to the exact report hash chain without storing legacy data.

Run the Legacy SQL evidence ledger backend drill before real Legacy SQL host profiles are approved:

```bash
docker compose run --rm legacy-sql-evidence-ledger-drill
```

The drill emits metadata-only `legacy_sql_evidence_ledger_operations_report.v1` evidence. It writes intake and readiness
report hashes through the JSONL and PostgreSQL ledger backends, reloads entries by tenant, checks restore-evidence hash
binding, rejects duplicate appends, verifies tenant isolation, and keeps real connections, import dry-runs, import writes,
raw SQL rows, and destructive actions outside the path. Its report hash is the release/restore precondition for enabling
real Legacy SQL host profiles later. The Legacy SQL evidence ledger operations report hash must be retained with restore
evidence.

Run the Legacy SQL host-profile release-gate smoke before wiring any real Legacy SQL host profile adapter:

```bash
docker compose run --rm legacy-sql-host-profile-release-gate-smoke
```

The smoke emits metadata-only `legacy_sql_host_profile_release_gate_smoke_report.v1` evidence. It first runs the evidence
ledger operations drill, then persists one ready and one blocked `legacy_sql_host_profile_release_gate.v1` record in the
PostgreSQL/RLS-backed release-gate store. The ready path must pass the wiring guard; the blocked path must be rejected.
The report and stored gate evidence contain no DSN, raw SQL rows, table data, Secret reference, import payload, or
destructive action payload. A real host-profile adapter may only be prepared after this smoke is green.

Run the Legacy SQL host-profile adapter smoke before a metadata worker queue or real host-network profile is connected:

```bash
docker compose run --rm legacy-sql-host-profile-adapter-smoke
```

The smoke emits metadata-only `legacy_sql_host_profile_adapter_smoke_report.v1` evidence. It loads persisted ready
release-gate evidence tenant-scoped, binds the approved egress reference and hashed Secret reference to a redacted
metadata-worker command view, proves the blocked gate cannot be scheduled, and keeps the default Compose path from
opening any Legacy SQL network connection. The schedule evidence is `legacy_sql_host_profile_adapter_schedule.v1`.

Run the Legacy SQL metadata worker queue drill before a real metadata worker lease consumer is connected:

```bash
docker compose run --rm legacy-sql-metadata-worker-queue-drill
```

The drill emits metadata-only `legacy_sql_metadata_worker_queue_operations_report.v1` evidence. It persists
`legacy_sql_host_profile_adapter_schedule.v1` as a tenant-scoped, idempotent
`legacy_sql_metadata_worker_queue_job.v1`, proves duplicate enqueue idempotency, leases the job once, records retry
evidence with restore-hash binding, verifies tenant isolation, and keeps the default Compose path from opening any
Legacy SQL network connection. The persistent table is `collabio.legacy_sql_metadata_worker_queue`.

Run the Legacy SQL metadata worker lease-consumer smoke before any real connector sandbox profile is enabled:

```bash
docker compose run --rm legacy-sql-metadata-worker-lease-consumer-smoke
```

The smoke emits metadata-only `legacy_sql_metadata_worker_lease_consumer_smoke_report.v1` evidence. It acquires a
tenant-scoped queue lease, validates `legacy_sql_metadata_worker_lease_consumer_activation.v1` evidence, rejects queued
or expired jobs, verifies egress/Secret/Fingerprint handles as handles only, and keeps Secret material resolution,
Legacy SQL network connections, raw data reads, import dry-runs, import writes, and destructive actions disabled.

Run the Legacy SQL connector sandbox profile smoke before any real connector network or secret resolver is wired:

```bash
docker compose run --rm legacy-sql-connector-sandbox-profile-smoke
```

The smoke emits metadata-only `legacy_sql_connector_sandbox_profile_smoke_report.v1` evidence. It proves that
`legacy_sql_connector_sandbox_profile.v1` is visible only behind release-gate evidence, queue lease, and lease-consumer
activation, while the profile itself remains default-off. Network profile, Secret resolver profile, and audit profile
are retained as handles only; direct enablement is rejected.

Run the Legacy SQL connector sandbox enablement gate smoke before any real connector connection attempt is prepared:

```bash
docker compose run --rm legacy-sql-connector-sandbox-enablement-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_sandbox_enablement_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_sandbox_provider_attestation.v1`, `legacy_sql_connector_sandbox_enablement_gate.v1`, explicit
human confirmation, provider-attestation hash, restore-evidence hash, and sandbox-profile hash before a later real
connection-attempt gate can exist. The gate may only allow control-plane preparation; Secret materialization, network
materialization, raw data access, import dry-run, import write, and destructive actions remain disabled.

Run the Legacy SQL connector provider-attestation adapter smoke before any real provider handle is used:

```bash
docker compose run --rm legacy-sql-connector-provider-attestation-adapter-smoke
```

The smoke emits metadata-only `legacy_sql_connector_provider_attestation_adapter_smoke_report.v1` evidence. It validates
`legacy_sql_connector_provider_network_profile.v1`, `legacy_sql_connector_provider_secret_resolver_profile.v1`, and
`legacy_sql_connector_provider_audit_profile.v1` against the default-off sandbox profile, emits
`legacy_sql_connector_provider_attestation_adapter.v1`, and proves that the resulting provider attestation is accepted
by the enablement gate. The adapter does not resolve Secret material, does not open a network connection, does not read
raw data, and does not allow import dry-run or import write.

Run the Legacy SQL connector connection preflight gate smoke before any future real connection executor is implemented:

```bash
docker compose run --rm legacy-sql-connector-connection-preflight-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_connection_attempt_preflight_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_operator_context.v1`, `legacy_sql_connector_connection_attempt_preflight_gate.v1`, the
enablement-gate hash, provider-attestation-adapter hash, restore-evidence hash, operator authorization, MFA state,
change request, maintenance window, and approval reference. It is a final no-secret/no-socket proof: no Secret material
is resolved, no network socket is opened, no raw data is read, and no import dry-run or import write is allowed.

Run the Legacy SQL real-connection executor contract smoke before any socket or Secret materialization is designed:

```bash
docker compose run --rm legacy-sql-connector-real-connection-executor-smoke
```

The smoke emits metadata-only `legacy_sql_connector_real_connection_executor_smoke_report.v1` evidence. It binds
`legacy_sql_connector_real_connection_timeout_retry_policy.v1`,
`legacy_sql_connector_real_connection_audit_plan.v1`,
`legacy_sql_connector_real_connection_kill_switch_policy.v1`, and
`legacy_sql_connector_real_connection_executor_contract.v1` to the preflight hash and restore evidence. The contract
defines timeout/retry limits, audit event coverage, redaction, manual abort, tenant and global kill-switch refs. It is
still non-executing: no Secret material is resolved, no socket is opened, no raw data is read, and no import dry-run or
import write is allowed.

Run the Legacy SQL real-connection executor policy-store smoke before any executor contract is trusted across restarts:

```bash
docker compose run --rm legacy-sql-connector-real-connection-executor-policy-store-smoke
```

The smoke emits metadata-only `legacy_sql_connector_real_connection_executor_policy_store_smoke_report.v1` evidence. It
persists `legacy_sql_connector_real_connection_executor_policy_bundle.v1` in the tenant-scoped policy store, roundtrips
the bundle, proves duplicate appends are idempotent, and checks tenant isolation. The persisted bundle contains only
`legacy_sql_connector_real_connection_timeout_retry_policy.v1`,
`legacy_sql_connector_real_connection_audit_plan.v1`,
`legacy_sql_connector_real_connection_kill_switch_policy.v1`, and the non-executing executor contract. It still does
not resolve Secret material, open sockets, read raw data, or allow import dry-run/write.

Run the Legacy SQL execution-readiness review gate smoke before any Socket or Secret materialization is even planned:

```bash
docker compose run --rm legacy-sql-connector-execution-readiness-review-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_execution_readiness_review_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_execution_readiness_human_review.v1`,
`legacy_sql_connector_execution_readiness_change_control.v1`,
`legacy_sql_connector_execution_readiness_restore_drill.v1`, and
`legacy_sql_connector_execution_readiness_review_gate.v1` to the stored executor policy bundle. It proves missing human
review, incomplete change control, disabled kill switches, and materialization-planning requests are blocked. It still
does not resolve Secret material, open sockets, read raw data, or allow import dry-run/write.

Run the Legacy SQL materialization plan gate smoke before any Socket or Secret materialization implementation is designed:

```bash
docker compose run --rm legacy-sql-connector-materialization-plan-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_materialization_plan_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_materialization_provider_profile_snapshot.v1`,
`legacy_sql_connector_materialization_operator_mfa_snapshot.v1`,
`legacy_sql_connector_materialization_kill_switch_snapshot.v1`, and
`legacy_sql_connector_materialization_plan_gate.v1` to the review gate and stored executor policy bundle. It proves a
missing review gate, missing operator MFA, disabled kill switches, and direct Socket/Secret/execution requests are
blocked. It still does not resolve Secret material, open sockets, read raw data, or allow import dry-run/write.

Run the Legacy SQL socket/secret implementation ADR gate smoke before any executable connector implementation PR is
started:

```bash
docker compose run --rm legacy-sql-connector-socket-secret-implementation-adr-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_socket_secret_implementation_adr_gate_smoke_report.v1` evidence. It
binds `legacy_sql_connector_socket_secret_provider_limits_snapshot.v1`,
`legacy_sql_connector_socket_secret_network_route_snapshot.v1`,
`legacy_sql_connector_socket_secret_secret_manager_snapshot.v1`,
`legacy_sql_connector_socket_secret_rollback_runbook_snapshot.v1`,
`legacy_sql_connector_socket_secret_kill_switch_runbook_snapshot.v1`, and
`legacy_sql_connector_socket_secret_implementation_adr_gate.v1` to the materialization plan gate and stored executor
policy bundle. It proves missing materialization-plan evidence, missing provider limits, missing network-route approval,
missing Secret-manager readiness, missing rollback runbook evidence, missing kill-switch runbook evidence, and direct
runtime implementation requests are blocked. It still does not resolve Secret material, open sockets, read raw data,
generate executor code, or allow import dry-run/write.

Run the Legacy SQL runtime PR gate smoke before any executable Socket or Secret runtime code is merged:

```bash
docker compose run --rm legacy-sql-connector-runtime-pr-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_runtime_pr_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_runtime_pr_code_review_snapshot.v1`,
`legacy_sql_connector_runtime_pr_test_container_snapshot.v1`,
`legacy_sql_connector_runtime_pr_secret_binding_snapshot.v1`,
`legacy_sql_connector_runtime_pr_network_binding_snapshot.v1`,
`legacy_sql_connector_runtime_pr_rollback_probe_snapshot.v1`,
`legacy_sql_connector_runtime_pr_kill_switch_probe_snapshot.v1`, and
`legacy_sql_connector_runtime_pr_gate.v1` to the socket/secret implementation ADR gate. It proves missing ADR evidence,
missing code review, missing hardened test container evidence, missing Secret-manager binding, missing network-route
binding, missing rollback probe, missing kill-switch probe, and direct merge/runtime requests are blocked. It still does
not merge runtime code, resolve Secret material, open sockets, read raw data, or allow import dry-run/write.

Run the Legacy SQL runtime merge gate smoke before executable Socket or Secret code becomes activatable runtime:

```bash
docker compose run --rm legacy-sql-connector-runtime-merge-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_runtime_merge_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_runtime_merge_branch_protection_snapshot.v1`,
`legacy_sql_connector_runtime_merge_security_scan_snapshot.v1`,
`legacy_sql_connector_runtime_merge_container_provenance_snapshot.v1`,
`legacy_sql_connector_runtime_merge_secret_rotation_plan_snapshot.v1`,
`legacy_sql_connector_runtime_merge_kill_switch_drill_snapshot.v1`, and
`legacy_sql_connector_runtime_merge_gate.v1` to the runtime PR gate. It proves missing PR-gate evidence, missing branch
protection, missing security scan, missing container provenance, missing Secret-rotation plan, missing kill-switch drill,
and direct activation/runtime requests are blocked. It still does not merge runtime code, activate runtime, resolve
Secret material, open sockets, read raw data, or allow import dry-run/write.

Run the Legacy SQL runtime activation gate smoke before real connection probes can be prepared:

```bash
docker compose run --rm legacy-sql-connector-runtime-activation-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_runtime_activation_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_runtime_activation_tenant_approval_snapshot.v1`,
`legacy_sql_connector_runtime_activation_feature_flag_snapshot.v1`,
`legacy_sql_connector_runtime_activation_secret_rotation_confirmation_snapshot.v1`,
`legacy_sql_connector_runtime_activation_network_authorization_snapshot.v1`,
`legacy_sql_connector_runtime_activation_rollback_freeze_snapshot.v1`,
`legacy_sql_connector_runtime_activation_kill_switch_arming_snapshot.v1`, and
`legacy_sql_connector_runtime_activation_gate.v1` to the runtime merge gate. It proves missing merge-gate evidence,
missing tenant approval, missing feature-flag profile, missing Secret-rotation confirmation, missing network
authorization, missing rollback freeze, missing kill-switch arming, and direct connection/runtime requests are blocked.
It still does not activate runtime, enable runtime feature flags, resolve Secret material, open sockets, read raw data,
or allow import dry-run/write.

Run the Legacy SQL live connection gate smoke before the first real metadata-only connection probe can be implemented:

```bash
docker compose run --rm legacy-sql-connector-live-connection-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_live_connection_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_live_connection_secret_broker_binding_snapshot.v1`,
`legacy_sql_connector_live_connection_network_egress_policy_snapshot.v1`,
`legacy_sql_connector_live_connection_least_privilege_db_role_snapshot.v1`,
`legacy_sql_connector_live_connection_timeout_circuit_breaker_snapshot.v1`,
`legacy_sql_connector_live_connection_audit_sink_snapshot.v1`,
`legacy_sql_connector_live_connection_emergency_disable_snapshot.v1`, and
`legacy_sql_connector_live_connection_gate.v1` to the runtime activation gate. It proves missing activation-gate
evidence, missing Secret-broker binding, missing network egress policy, missing least-privilege database role, missing
timeout/circuit-breaker rules, missing audit sink, missing emergency disable, and direct probe/runtime requests are
blocked. It still does not execute a metadata-only probe, resolve Secret material, open sockets, read raw data, or allow
import dry-run/write.

Run the Legacy SQL metadata connection probe gate smoke before the first real metadata-only probe implementation starts:

```bash
docker compose run --rm legacy-sql-connector-metadata-connection-probe-gate-smoke
```

The smoke emits metadata-only `legacy_sql_connector_metadata_connection_probe_gate_smoke_report.v1` evidence. It binds
`legacy_sql_connector_metadata_connection_probe_provider_driver_snapshot.v1`,
`legacy_sql_connector_metadata_connection_probe_secret_broker_read_path_snapshot.v1`,
`legacy_sql_connector_metadata_connection_probe_query_allowlist_snapshot.v1`,
`legacy_sql_connector_metadata_connection_probe_timeout_circuit_breaker_execution_snapshot.v1`,
`legacy_sql_connector_metadata_connection_probe_audit_sink_execution_snapshot.v1`,
`legacy_sql_connector_metadata_connection_probe_emergency_disable_execution_snapshot.v1`, and
`legacy_sql_connector_metadata_connection_probe_gate.v1` to the live connection gate. It proves missing live-gate
evidence, missing provider-driver readiness, missing Secret-broker read path, missing metadata-query allowlist, missing
timeout/circuit-breaker execution, missing audit sink, missing emergency disable, and direct provider/Secret/query/socket
or raw-data requests are blocked. It still does not load a provider driver, read a Secret broker, execute metadata
queries, open sockets, resolve Secret material, read raw data, or allow import dry-run/write.

Run the Legacy SQL metadata connection probe skeleton smoke before a live provider adapter is enabled:

```bash
docker compose run --rm legacy-sql-connector-metadata-connection-probe-skeleton-smoke
```

The smoke emits metadata-only `legacy_sql_connector_metadata_connection_probe_skeleton_smoke_report.v1` evidence. It
binds `legacy_sql_connector_metadata_connection_probe_skeleton_command.v1`,
`legacy_sql_connector_metadata_connection_probe_execution_plan.v1`, and
`legacy_sql_connector_metadata_connection_probe_execution_evidence.v1` to the metadata-connection-probe gate. It proves
Default-Off, tenant kill switch, raw-data request blocking, and an explicitly enabled offline fixture path. The fixture
path may invoke the provider-adapter contract and Secret-handle metadata read, but it does not open an external socket,
load a real provider driver, materialize Secret values, expose table or column names, read raw rows, or allow import
work.

Run the Legacy SQL metadata connection probe live adapter smoke before legacy SQL probing is considered available:

```bash
docker compose run --rm legacy-sql-connector-metadata-connection-probe-live-adapter-smoke
```

The smoke emits metadata-only `legacy_sql_connector_metadata_connection_probe_live_adapter_smoke_report.v1` evidence. It
binds `legacy_sql_connector_metadata_connection_probe_live_adapter_command.v1` and
`legacy_sql_connector_metadata_connection_probe_live_adapter_evidence.v1` to the skeleton evidence boundary. It proves
Default-Off, missing Secret materialization, missing network route, and emergency stop block before touching the provider.
The enabled Postgres path opens only the approved internal metadata route, enforces a read-only transaction, returns only
metadata counts and hashes, keeps Secret material inside the worker, and still forbids raw rows, sample values, import
dry-run/write, and destructive actions.

Run the Legacy SQL readiness smoke before real SQL connections, import dry-runs, or CRM/ERP migration readiness claims:

```bash
docker compose run --rm legacy-sql-readiness-smoke
docker compose run --rm legacy-sql-import-dry-run-worker
docker compose run --rm legacy-sql-import-write-approval-gate-smoke
```

The smoke emits metadata-only `legacy_sql_readiness_smoke_report.v1` evidence. It runs the SQL Server metadata worker
against an internal metadata fixture, verifies the discovery/import/mapping/readiness hash chain, proves quarantined
`legacy.row` fallbacks block dry-run, proves approved mapping overrides only unlock metadata-only dry-run, and keeps real
connections, import writes, raw data import, and destructive actions disabled.

Legacy SQL staging metadata profiles are persisted as `crm_erp_legacy_staging_metadata_profile.v1` rows in
`crm_erp_legacy.staging_metadata_profiles`. They bind `persistent_object_metadata.v1` required fields to approved
metadata-only sources before any row materialization exists. Restore evidence must retain the Legacy SQL staging metadata
profile hash; the profile table still forbids raw rows, sample values, DSNs, Secret references, import writes, and
destructive actions.

Legacy SQL import dry-run plans are persisted as `crm_erp_legacy_import_dry_run_plan.v1` rows in
`crm_erp_legacy.import_dry_run_plans`. They bind readiness evidence and staging metadata profile hashes to required
row-count checks, checksum manifest strategy, and audit event types. Restore evidence must retain the Legacy SQL import
dry-run plan hash when applicable; the plan table remains metadata-only and forbids import writes, raw data imports,
and destructive actions.

Legacy SQL import dry-run results are persisted as `legacy_sql_import_dry_run_result.v1` rows in
`crm_erp_legacy.import_dry_run_results`. The metadata-only worker records row-count observations, checksum manifest
hashes, audit event types, plan/result hashes, and block reasons without raw SQL rows or import writes. Restore evidence
must retain the Legacy SQL import dry-run result hash and worker report hash when applicable.

Legacy SQL import write approval gate evidence is persisted as `legacy_sql_import_write_approval_gate.v1` rows in
`crm_erp_legacy.import_write_approval_gates`. The gate binds a completed dry-run result, worker report, human review,
change-control, rollback plan, and restore-drill hashes. It may allow only a future human approval record; import write
execution, raw data access, import payloads, destructive actions, and external side effects stay false. Restore evidence
must retain the Legacy SQL import write approval gate hash and smoke report hash when applicable.

The Legacy SQL import write approval request boundary API is not a persistence domain. It reads stored approval gate
evidence, returns metadata-only request-boundary evidence, and remains recoverable through the audit log plus the
retained approval gate evidence hash. Dedicated approval-record state is handled separately by migration `0043`.

The Legacy SQL import write approval record persistence plan is evidence-only. Migration `0043` adds the future
approval-record store as a new PostgreSQL state domain for `legacy_sql_import_write_approval_record.v1` with RLS,
append-only policies, idempotency-key uniqueness, restore-evidence hashes, audit references, and DB checks that keep
import write execution, raw data access, payloads,
destructive actions, and external side effects forbidden. Restore evidence must retain the Legacy SQL import write
approval record hash when applicable.

Migration `0044` adds the future Legacy SQL migration run registry and metadata-only report skeleton as PostgreSQL
state domains for `legacy_sql_migration_run_registry_entry.v1` and `legacy_sql_migration_report_metadata.v1`. Both
stores are tenant-scoped, append-only, idempotent and RLS-protected. They retain only metadata, hashes, counts, restore
evidence and audit references; run creation, report retrieval, import write execution, raw data access, payloads,
destructive actions and external side effects stay disabled. Restore evidence must retain the migration run registry
hash and metadata-only report hash when applicable.

Run the preview renderer recovery drill after preview decision or renderer evidence changes and after restore drills:

```bash
docker compose run --rm preview-renderer-drill
```

The drill emits metadata-only `source_object_preview_renderer_recovery_drill_report.v1` evidence for preview decision recovery, renderer evidence recovery, worker queue binding replay, idempotency hash replay, tenant isolation smoke checks, and content-boundary checks.

Run the preview renderer API smoke fixture before preview-renderer production-readiness claims:

```bash
docker compose run --rm preview-renderer-smoke
```

The smoke fixture creates preview renderer and preview decision evidence through the API, runs the recovery drill against
the PostgreSQL-backed stores, creates a release gate from both hashes, persists that gate in the configured gate evidence
store, and emits a metadata-only `source_object_preview_renderer_release_gate_smoke_report.v1` report. In Compose this
uses the PostgreSQL/RLS-backed `collabio.source_object_preview_renderer_release_gate_evidence` table. Use
`python -m suite.platform.source_object_preview_renderer_smoke --api-only` only when diagnosing the lower-level API smoke
report.

Before any production renderer, viewer, or content release workflow is connected, create
`source_object_preview_renderer_release_gate.v1` evidence from a fresh API smoke report and its bound recovery drill
report. A blocked release gate keeps renderer, viewer, and content-release wiring disabled even if lower-level evidence
exists.

### Preview malware scanner recovery

The ClamAV signature volume is a rebuildable security derivative, not an authoritative business backup. Restoring an
old signature database and trusting it would create a stale-security failure. After service loss, host failover, image
change, or signature-volume recreation, keep preview staging and conversion dispatch blocked while the pinned ClamAV
signature updater refreshes the database on its isolated egress-only network, the no-egress scanner restarts, and the
real Clean/EICAR smoke succeeds again.

```bash
docker compose -p collabio --profile preview-malware pull preview-malware-scanner
docker compose -p collabio --profile preview-malware run --rm preview-malware-scanner-smoke
```

Retain the hash of `backups/preview-malware-scanner-smoke.json` with preview proof and release evidence. The report is
metadata-only and expires after 30 minutes for proof-stage admission. Source bytes, EICAR bytes, raw scanner replies,
and threat names are never backup evidence. Preview SourceObject metadata, scan-evidence hashes, execution gates,
commands, job evidence, and derived lineage remain covered by the normal PostgreSQL and object-storage recovery path.

The non-empty development proof now depends on the scanner smoke and then scans its exact staged source bytes before
the trusted database write. A scanner outage, stale report, hash mismatch, unknown response, or malware verdict stops
the stage. The offline `runsc` conversion worker remains isolated from ClamAV and receives no network route.

Production recovery additionally requires independently signed signature-database identity/freshness, service
deployment and HA evidence, EICAR evidence from the recovered environment, and the separate CDR recovery test. This
development smoke cannot satisfy those controls and never enables conversion dispatch or preview serving.

### Derived preview conversion recovery

Migrations `0072` and `0073` add the append-only, forced-RLS execution-gate, derived-preview lineage receipt, and
metadata-only conversion-job evidence tables. Command, source-preflight, worker-result, SourceObject write-receipt,
lineage-receipt, and execution-gate hashes therefore remain independently re-verifiable after recovery. Their backup
and restore are mandatory whenever preview conversion state exists. The generated canonical PDF is not worker
scratch data: it is a normal versioned SourceObject in object storage and inherits classification, ACL version, KMS
reference, retention policy, Legal Hold, lifecycle, and parent-source binding.

Raw RGB CDR pages, their transient manifest, intermediate PDFs, and process workspaces are never backup or replication
inputs. They must be empty after success or failure. Durable `source_object_preview_conversion_result.v3` evidence
retains only the CDR profile, manifest hash, page count and fail-closed boundary flags. Recovery verifies those bindings
through conversion-job evidence and lineage; it never restores or reuses a prior CDR bundle.

After recovery, keep production conversion and preview serving closed until all of the following are true: execution
gate hashes validate; source and derived SourceObject versions are readable under the same tenant; storage-manifest and
content hashes match; lineage receipt hashes bind the exact command, preflight, worker result, image digest, and source
version; RLS and append-only checks pass; and retention, Legal Hold, and ACL inheritance match the source. A missing
derived PDF may be rebuilt only from the exact retained source version under a fresh execution gate and must receive a
new derived version and lineage receipt.

Run the cross-store reconciliation only against the isolated PostgreSQL and object-storage restore targets:

```bash
docker compose --profile restore-drill run --rm derived-preview-recovery-drill
```

The service consumes the hash-verified `backend_foundation_completion_gate.v1`, reads restored state through the
tenant-scoped application role, and writes `source_object_derived_preview_recovery_drill_report.v1` to the backup
evidence directory. Each report contains only tenant IDs, hashes, counts, booleans, and blocking reasons. It never
contains source IDs, titles, source bytes, PDF bytes, reasons, stdout, stderr, or credentials.

A verified empty state is recoverable but does not satisfy production admission. Only a successful non-empty report
can satisfy the derived-preview recovery prerequisite, and even that report keeps conversion dispatch and preview
serving disabled until the separate current runtime, malware/CDR, image-provenance, and viewer-origin gates pass.

`docker compose run --rm preview-conversion-engine-smoke` verifies the pinned conversion engine without tenant content,
credentials, or network access. It is an engine check, not a substitute for the production restore drill.

#### Controlled non-empty development proof

Run this proof only on a development host whose Docker daemon registers `runsc`. Verify the daemon first:

```bash
docker info --format '{{json .Runtimes}}'
```

The output must contain `runsc`. Do not substitute `runc`, inject a hand-written runtime evidence hash, or start the
stager separately. Build the exact proof image, bind its local immutable image ID, and run the dependency chain:

```bash
docker compose --profile preview-proof build \
  preview-conversion-proof-runtime-preflight \
  preview-conversion-proof-stager \
  preview-conversion-proof-cdr-renderer \
  preview-conversion-proof-worker \
  preview-conversion-proof-importer \
  preview-conversion-proof-cleanup
export SUITE_PREVIEW_CONVERTER_IMAGE_REF="collabio/preview-renderer@$(docker image inspect --format '{{.Id}}' collabio/preview-renderer:dev)"
export SUITE_PREVIEW_PROOF_RUN_ID="preview-proof-$(date -u +%Y%m%d-%H%M%S)"
docker compose --profile preview-proof run --rm preview-conversion-proof-importer
```

The runtime preflight executes before the trusted stager and has no database, object-store, or network access. The
CDR renderer and rebuilder have the same credential-less/no-egress boundary, while only the renderer has a source
mount. On any interrupted run, clear the input, control, CDR and output volumes:

```bash
docker compose --profile preview-proof run --rm preview-conversion-proof-cleanup
```

After a successful import, create a new backup, restore PostgreSQL into the isolated target, restore exact object
versions into the independent object-store target, and reconcile the non-empty lineage:

```bash
export SUITE_SOURCE_OBJECT_RUNTIME_TENANT_IDS="tenant-demo,tenant-other,tenant-preview-proof"
docker compose run --rm backup
docker compose --profile restore-drill run --rm postgres-backup-restore-loader
docker compose --profile restore-drill run --rm backend-foundation-completion-gate
docker compose --profile restore-drill run --rm derived-preview-recovery-drill
```

Retain and hash-verify `backups/preview-conversion-non-empty-stage.json`,
`backups/preview-conversion-non-empty-proof.json`, `backups/backend-foundation-completion-gate.json`, and
`backups/derived-preview-recovery-drill.json`. The final recovery report must have
`non_empty_recovery_verified=true`, positive receipt/job/reconciliation counts, `recovery_ready=true`, and
`production_admission_evidence_ready=false`. Dispatch and serving must remain false. This proves development recovery;
it does not replace production malware/CDR HA and failover evidence, signed image provenance/SBOM, viewer-origin CSP,
or production continuity evidence.

The separated CDR proof on 2026-08-10 produced manifest
`sha256:5e70931345ebc3b7d003f568bbd351e2986d7f8036f8659404159df44a2ba7dd`, proof report
`sha256:e4df54a791145737fb4ea3fc72ab8f6948aed03faa6a5a0ce2a461094a44fe71`, and recovery report
`sha256:e4d725bf14596cb49884ad97abe03bdd46df4bd0609bc3a1653a8059a4e5cfae` with `4/4/4` reconciliation.

Migrations `0055` and `0056` add append-only, tenant-scoped receipt storage plus the non-empty released-representation
invariant for `collabio.source_object_preview_content_release_receipts`. This supports the guarded plain-text preview
release. The receipt contains
only IDs, hashes, ACL version, evidence bindings, byte length, requester, timestamp, and audit reference. Source text,
human confirmation text, reason text, mail bodies, attachment bytes, and raw payloads are excluded. After restore,
content release remains closed until tenant policy, source objects, decision evidence, renderer evidence, release-gate
evidence, audit events, and release receipts are restored and their RLS, append-only rules, hashes, source binding, and
gate freshness are verified. Rich formats and mail remain closed regardless of receipt recovery.

## Persistent SourceObject Runtime

The default API runtime uses PostgreSQL for source metadata and exact-version S3-compatible storage for content bytes.
`minio`, `object-storage-profile-check`, migrations, and `source-object-runtime-bootstrap` are ordered startup
dependencies. The API does not start when bucket capabilities, restart reads, or source-content reconciliation fail.

The [optional interactive workspace read profile](WORKSPACE_S3_READS_2026-12-31.md)
limits caller wait to five seconds per content read, including restored-version lookup.
Its separate client allows one retry for eligible SDK requests. The default is `sdk`.
Monitor blocked reads and process capacity during recovery. Test large files and
long version histories before enabling the profile. A read timeout alone does
not justify switching storage or promoting a replica.

Run the metadata-only runtime proof after storage, retention, SourceObject, backup, or restore changes:

```bash
docker compose run --rm source-object-runtime-bootstrap
```

The command emits `persistent_source_object_runtime_report.v1`. Retain its report hash with release and restore
evidence. A valid report proves the provider profile, exact object versions, reads through a fresh repository instance,
and tenant-scoped `source_object_content_recovery_evidence.v1`; it never contains source bodies or content bytes.

`SUITE_SOURCE_OBJECT_RUNTIME_SEED_DEMO=1` is a development-only convenience and is rejected when `SUITE_ENV` is
`prod` or `production`. Production runs must use existing governed records and a real restore-drill report hash.

Tests and Quality use the isolated `postgres-test` service and `postgres18_test_data` volume. Runtime state stays in
`postgres` and `postgres18_data`. A blocked reconciliation must not be bypassed by deleting manifests or narrowing the
inventory scope. Recover missing exact object versions from backup, reconcile orphaned versions, or restore into an
isolated environment. PostgreSQL metadata and object storage are one recovery unit even though their backups are
implemented by different systems.

## Exact-Version Object-Storage Restore Drill

Run the integrated storage gate after object-storage, retention, SourceObject, backup, failover, or provider changes:

```bash
docker compose run --rm backend-storage-foundation-gate
```

The targeted service activates the opt-in `restore-drill` profile and starts `minio-restore` as an independently
addressed target. For every manifest in `SUITE_SOURCE_OBJECT_RESTORE_DRILL_TENANT_IDS`, it reads the exact source
version, writes to the target, reads the exact returned target version, and verifies the storage/source/retention
manifest chain, content hash and byte length, target metadata, versioning, Object Lock and Legal Hold controls. The
resulting `exact_version_restore_drill_report.v1` contains hashes, counts and status only.

The same command immediately recomputes `persistent_source_object_runtime_report.v1` with the current restore-report
hash and emits `backend_storage_foundation_gate.v1`. A stale runtime/restore binding, empty drill, shared source/target
endpoint, tenant mismatch, missing version, metadata drift, content drift, or control mismatch keeps
`api_start_allowed=false`. The local target proves the restore mechanism; it does not replace production replication,
off-site durability, provider credentials, approved endpoint switching, or a PostgreSQL point-in-time recovery design.

Local dumps are written to `./backups/`, which is gitignored.

## LibreOffice Fidelity Evidence Recovery

The ADR-0074 synthetic runner adds recoverable Office evidence, but no new live service or database state. Preserve the
public runner schemas and source/build lock inputs in Git. Preserve each completed private assignment, output DOCX,
metadata-only report, CDR manifest/page bytes, execution receipt, unsigned result payload and canonical signature
message on the `object_storage_records` target. Exclude LibreOffice profiles, temporary PDFs, credentials, private
keys, container scratch and transient in-memory RGB buffers.

A recovery check must rebuild every receipt inventory and hash, validate the canonical run request and image digest,
confirm synthetic-only and no-tenant flags, verify the OpenXML/package/font/CDR/visual cross-bindings, and retain
`result_signed=false`, `evidence_independently_verified=false` and `compatibility_claim_allowed=false` until the later
external-signature and ADR-0073 verifier steps really pass. Restoration never re-executes an Office engine implicitly.
The operator command sequence and first retained baseline hashes are in
`docs/operations/GENOFFICE_DOCX_LIBREOFFICE_RUNNER.md`.

ADR-0075 adds no live state. Preserve the public three-engine signer policy and public keys, bounded request,
canonical message, detached response, signed envelope and independent ADR-0073 report with the matching immutable
evidence generation. Exclude every private key representation, including DPAPI ciphertext, HSM session material, KMS
credentials and provider tokens. On restore, recompute policy, request, message, envelope and receipt hashes, verify the
Ed25519 signature, then run ADR-0073 against the restored evidence bytes. Never infer a human separation-of-duties
claim from the three engine keys and never infer compatibility from a valid signature or successful byte check. See
`docs/operations/GENOFFICE_DOCX_FIDELITY_SIGNING_CEREMONY.md`.

## Microsoft Word Fidelity Evidence Recovery

ADR-0076 adds no live service and no tenant state. Preserve the metadata-only host-bootstrap report, public
host-readiness report, exact assignment, four-file interactive handoff, collector image digest, collector evidence
tree, unsigned payload, canonical signature message, detached public signature response, signed envelope and
independent ADR-0073 verification report on the `object_storage_records` target. The Word account profile,
Office/OneAuth/AAD caches, credentials, `%TEMP%`, temporary Word files, DPAPI ciphertext, private keys and transient
raster buffers are never backup or transfer artifacts.

Recovery must verify the bootstrap script, workspace ACL and signing-custody deny hashes; the exact assignment and
handoff inventories; request lifetime and hashes; runner script and Word binary hashes; dedicated account SID hash;
firewall-rule hash; Windows/font identity; all three DOCX/PDF hashes; collector image digest; execution receipt
inventory; and every OpenXML/CDR/visual cross-binding. Restoration never launches Word or recreates an account from a
receipt. A new run requires a fresh interactive host preflight and assignment. A restored unsigned or merely collected
result remains `result_signed=false`, `evidence_independently_verified=false` and
`compatibility_claim_allowed=false`; see `docs/operations/GENOFFICE_DOCX_WORD_RUNNER.md`.

## Minimum Restore Drill

Monthly for active development and before every production-readiness milestone:

1. Run `docker compose run --rm backup`.
2. Run `docker compose run --rm backup-verify`.
3. Run `docker compose run --rm module-registry-drill`.
4. Before CRM/ERP Legacy SQL metadata worker scheduling, run `docker compose run --rm legacy-sql-discovery-intake`.
5. Before CRM/ERP Legacy SQL migration readiness claims, run `docker compose run --rm legacy-sql-readiness-smoke`.
6. Before CRM/ERP Legacy SQL host-profile adapters are prepared, run `docker compose run --rm legacy-sql-host-profile-release-gate-smoke`.
7. Before CRM/ERP Legacy SQL metadata-worker scheduling is wired, run `docker compose run --rm legacy-sql-host-profile-adapter-smoke`.
8. Before CRM/ERP Legacy SQL metadata-worker leases are consumed, run `docker compose run --rm legacy-sql-metadata-worker-queue-drill`.
9. Before CRM/ERP Legacy SQL connector sandbox profiles are enabled, run `docker compose run --rm legacy-sql-metadata-worker-lease-consumer-smoke`.
10. Before CRM/ERP Legacy SQL connector network or secret resolver profiles are wired, run `docker compose run --rm legacy-sql-connector-sandbox-profile-smoke`.
11. Before CRM/ERP Legacy SQL connector connection attempts are prepared, run `docker compose run --rm legacy-sql-connector-sandbox-enablement-gate-smoke`.
12. Before CRM/ERP Legacy SQL provider handles are trusted, run `docker compose run --rm legacy-sql-connector-provider-attestation-adapter-smoke`.
13. Before CRM/ERP Legacy SQL real connection executor contracts are trusted, run `docker compose run --rm legacy-sql-connector-connection-preflight-gate-smoke`.
14. Before CRM/ERP Legacy SQL socket or Secret materialization is designed, run `docker compose run --rm legacy-sql-connector-real-connection-executor-smoke`.
15. Before CRM/ERP Legacy SQL executor contracts are trusted across restarts, run `docker compose run --rm legacy-sql-connector-real-connection-executor-policy-store-smoke`.
16. Before CRM/ERP Legacy SQL Socket or Secret materialization is planned, run `docker compose run --rm legacy-sql-connector-execution-readiness-review-gate-smoke`.
17. Before CRM/ERP Legacy SQL Socket or Secret implementation is designed, run `docker compose run --rm legacy-sql-connector-materialization-plan-gate-smoke`.
18. Before CRM/ERP Legacy SQL executable connector implementation PRs are started, run `docker compose run --rm legacy-sql-connector-socket-secret-implementation-adr-gate-smoke`.
19. Before CRM/ERP Legacy SQL Socket or Secret runtime code is merged, run `docker compose run --rm legacy-sql-connector-runtime-pr-gate-smoke`.
20. Before CRM/ERP Legacy SQL Socket or Secret runtime becomes activatable, run `docker compose run --rm legacy-sql-connector-runtime-merge-gate-smoke`.
21. Before CRM/ERP Legacy SQL first connection probes can be prepared, run `docker compose run --rm legacy-sql-connector-runtime-activation-gate-smoke`.
22. Before CRM/ERP Legacy SQL metadata-only connection probes are planned, run `docker compose run --rm legacy-sql-connector-live-connection-gate-smoke`.
23. Before CRM/ERP Legacy SQL first metadata-only connection probe is implemented, run `docker compose run --rm legacy-sql-connector-metadata-connection-probe-gate-smoke`.
24. Before CRM/ERP Legacy SQL live provider adapter work starts, run `docker compose run --rm legacy-sql-connector-metadata-connection-probe-skeleton-smoke`.
25. Before CRM/ERP Legacy SQL metadata-only live provider probes are trusted, run `docker compose run --rm legacy-sql-connector-metadata-connection-probe-live-adapter-smoke`.
26. Before CRM/ERP Legacy SQL import write approval records are trusted, run `docker compose run --rm legacy-sql-import-write-approval-gate-smoke`.
27. For preview-renderer release gates, run `docker compose run --rm preview-renderer-smoke`.
28. For tenants with preview decision or renderer evidence, run `docker compose run --rm preview-renderer-drill`.
29. For tenants with content release receipts, verify receipt RLS, append-only enforcement, evidence hashes, source bindings, and absence of content payloads.
30. For tenants with active Knowledge Base production runtime evidence, run `docker compose run --rm kb-runtime-reconciler`.
    For CRM account onboarding state, verify all four business rows, four ACL grants, one immutable receipt, matching audit-chain references, Forced RLS, minimal role grants, and exact restored row counts.
    For Tasks & Activities creation state, verify the task, linked initial activity, creator/assignee ACL grants, immutable metadata receipt, shared audit-chain reference, Forced RLS, minimal role grants, and exact restored row counts.
31. Record backup filename, SHA-256 checksum, migration versions, operator, date, result, restore drill report hash, module registry operations report hash, Legacy SQL evidence ledger hash, Legacy SQL discovery intake operations report hash, Legacy SQL readiness smoke report hash, Legacy SQL staging metadata profile hash, Legacy SQL import dry-run plan hash, Legacy SQL import dry-run result hash, Legacy SQL import dry-run worker report hash, Legacy SQL import write approval gate hash, Legacy SQL import write approval gate smoke report hash, Legacy SQL import write approval record hash, Legacy SQL migration run registry hash, Legacy SQL migration metadata-only report hash, Legacy SQL host profile release gate evidence hash, Legacy SQL metadata worker queue operations report hash, Legacy SQL metadata worker lease consumer smoke report hash, Legacy SQL connector sandbox profile smoke report hash, Legacy SQL connector sandbox enablement gate smoke report hash, Legacy SQL connector provider attestation adapter smoke report hash, Legacy SQL connector connection preflight gate smoke report hash, Legacy SQL connector real connection executor smoke report hash, Legacy SQL connector real connection executor policy store smoke report hash, Legacy SQL connector execution readiness review gate smoke report hash, Legacy SQL connector materialization plan gate smoke report hash, Legacy SQL connector socket-secret implementation ADR gate smoke report hash, Legacy SQL connector runtime PR gate smoke report hash, Legacy SQL connector runtime merge gate smoke report hash, Legacy SQL connector runtime activation gate smoke report hash, Legacy SQL connector live connection gate smoke report hash, Legacy SQL connector metadata connection probe gate smoke report hash, Legacy SQL connector metadata connection probe skeleton smoke report hash, Legacy SQL connector metadata connection probe live adapter smoke report hash, preview renderer API smoke report hash, preview renderer recovery drill report hash, preview renderer release gate evidence hash, source preview content release receipt hashes, and Knowledge Base runtime reconciliation run report hash when applicable.
32. For production, restore into an isolated environment and run the domain-specific checks from the policy.
33. Update the policy and this runbook when the restore path changes.

Object-storage restore evidence must include the verifier context, expected content hash, actual content hash, byte length, source object version, storage manifest hash, envelope manifest hash, retention manifest hash, cryptoshred manifest hash when present, restore drill report hash, object version ID, bucket profile, object-lock state, legal-hold state, KMS evidence hash, rotation evidence hash when present, and source manifest hash result before data is served to office, mail, parser, search, RAG, or e-discovery flows.

Search and vector restore evidence must include the source checkpoint, ACL checkpoint, benchmark report hash, metadata schema result, and recall baseline result before rebuilt indexes or ANN candidates are trusted.

## Failover Stance

The [December 30 development rehearsal](HOSTED_RECOVERY_2026-12-30.md)
exercises a logical restore, streaming standby promotion after stopping
the synthetic primary, promotion of a rebuilt replica after a forced
replay delay, physical recovery to a named WAL point and loss
of the original test object store. The procedure is confined to a fresh
dev001 test network. Keep the existing site approval and fencing gates.

Current development:

- no automatic failover
- the long-lived `postgres`, `minio`, and `api` services use `restart: unless-stopped` and recover after a Docker host reboot
- one-shot migrations, backup jobs, restore drills, gates, and maintenance workers never restart automatically
- after a host reboot, verify `docker compose ps`, PostgreSQL health, the MinIO ready endpoint, and API `/health`
- manual restart/recreate remains the recovery path when a service was explicitly stopped or fails readiness
- logical dumps for recovery rehearsal
- production continuity gate remains blocked without externally supplied current production evidence

Production target:

- PostgreSQL PITR with WAL archiving
- object storage versioning and object lock for record/evidence classes
- KMS/secret-manager recovery path with no plaintext key export
- KMS adapter policy and key-usage evidence verification before encrypted object restore is trusted
- search/vector degraded mode and rebuild plan
- mail journal consistency checks
- office record/WORM integrity checks
- documented manual promotion first
- deployment manifests reference only an admitted immutable runtime OCI digest
- release provenance, SBOM and signed staging/production promotion evidence are verified before deployment admission
- automated failover only after restore and promotion drills are passing
- failback is a separate runbook step, never an implicit side effect
- a green gate is admission evidence only and never authorizes or performs deployment, promotion, traffic switch, or failback
- registry image promotion is supply-chain admission only and never replaces the independently signed production
  continuity gate, deployment approval, traffic switch, fencing decision, or failover runbook

## Pull-Forward Rule

Any PR or roadmap step that adds persistent state must answer:

- Which continuity domain owns the state?
- Which target backs it up or rebuilds it?
- What is the RPO/RTO?
- What integrity check proves the restored state is trustworthy?
- What is the degraded or failover mode?
- Does retention, legal hold, KMS, audit, tenant isolation, or e-discovery change?
- Does module enablement, disablement, suspension, or decommissioning change?
- Does the module registry drill still pass for seed, backfill, repair, worker discovery, audit, and backup evidence?

If the answer changes, the policy and runbook move in the same PR.

## Incident Triggers

Start backup/failover procedure when one of these is true:

- primary database corruption is suspected
- migration checksum mismatch appears
- tenant data was accidentally modified or deleted
- audit chain verification fails
- object storage integrity verification fails
- KMS or secret-manager recovery is at risk
- mail journal consistency is at risk
- office record or WORM evidence integrity is at risk
- search or vector indexes cannot be rebuilt within RTO
- RPO/RTO threshold is at risk

## Evidence

Every drill or incident must leave enough evidence to answer:

- What was backed up?
- Which checksum proves it?
- Where was it restored or verified?
- Which migration and audit checks passed?
- Who approved failover or restore?
- What tenant/data scope was affected?
- Which module registry operations report hash was produced?
- Which Legacy SQL host profile release gate evidence hash allowed or blocked host-profile wiring?
- Which Legacy SQL connector sandbox enablement gate evidence hash allowed or blocked connection-attempt preparation?
- Which Legacy SQL connector provider attestation adapter evidence hash validated the deployment handles?
- Which Legacy SQL connector connection preflight gate evidence hash proved the no-secret/no-socket boundary?
- Which Legacy SQL connector socket-secret implementation ADR gate evidence hash allowed or blocked runtime PR preparation?
- Which Legacy SQL connector runtime PR gate evidence hash allowed or blocked executable runtime merge preparation?
- Which Legacy SQL connector runtime merge gate evidence hash allowed or blocked activatable runtime preparation?
- Which Legacy SQL connector runtime activation gate evidence hash allowed or blocked first connection-probe preparation?
- Which Legacy SQL connector live connection gate evidence hash allowed or blocked first metadata-only connection-probe preparation?
- Which Legacy SQL connector metadata connection probe gate evidence hash allowed or blocked first metadata-only probe implementation?
- Which Legacy SQL connector metadata connection probe skeleton evidence hash allowed or blocked live provider adapter preparation?
- Which Legacy SQL connector metadata connection probe live adapter evidence hash proved the metadata-only provider route?
- Which preview renderer API smoke report hash was produced?
- Which preview renderer recovery drill report hash was produced?
- Which preview renderer release gate evidence hash allowed or blocked wiring?
- Which Knowledge Base runtime activations and reconciliation run reports were checked?
- Which CRM account onboarding receipt hashes and atomic write control result were checked?
- Which Tasks & Activities creation receipt hashes and write-control result were checked?
