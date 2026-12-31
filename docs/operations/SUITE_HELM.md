# Commission the Suite API with Helm

The [Collabio chart](../../infra/helm/collabio/Chart.yaml) installs one API Deployment, an internal
ClusterIP Service and a NetworkPolicy that isolates the selected pods for ingress and egress.
The single replica uses a Recreate strategy because the runtime writes file-backed registries.
Expect downtime during replacement. The image runs as UID/GID 10001 with a read-only root
filesystem and a bounded temporary volume. The pilot switch stays disabled.

## Prepare the namespace

Use the approved cluster context, release namespace and a CNI enforcing NetworkPolicy. Review
existing namespace policies for additive allowances. Reserve the release name for this chart.
Supply a previously admitted image reference including its registry, repository and manifest
digest. Private registries need node-level pull credentials or an image pull secret on the
namespace's default ServiceAccount. The pod disables service account token mounting.

Provision an external PVC writable by group 10001 for `/workspace/data`. Use a backed-up volume
for an operating site. Provision an existing Kubernetes Secret in the same namespace through the
site's secret manager. The chart references its individual keys. Keep secret values out of the
Helm values file and release history.

| Secret key | Value supplied by the site |
| --- | --- |
| `SUITE_DATABASE_DSN` | PostgreSQL application role for the migrated Suite database |
| `SUITE_AUDIT_DATABASE_DSN` | Separate audit-writer role |
| `SUITE_AUTHZ_ADMIN_DATABASE_DSN` | Dedicated authorization backend role |
| `SUITE_OIDC_ISSUER`, `SUITE_OIDC_AUDIENCE`, `SUITE_OIDC_JWKS_JSON` | Approved issuer, audience and its RS256 public verification keys |
| `SUITE_S3_ENDPOINT_URL`, `SUITE_S3_ACCESS_KEY_ID`, `SUITE_S3_SECRET_ACCESS_KEY` | TLS endpoint and scoped object-store credentials |

Chart 0.3.0 adds `workspaceS3ReadProfile`. Keep the default `sdk` until the
[interactive read limits](WORKSPACE_S3_READS_2026-12-31.md) are tested against
the approved storage service. Set `workspaceS3ReadProfile: interactive` to
exercise the five-second content read budget. Return to `sdk` to restore the
original timeouts and retry settings. The chart passes this setting to the
API only. A compatible runtime image must implement the profile.

Chart 0.2.0 introduced the optional boolean `persistentRag` (default `false`). To commission this
profile, supply `OLLAMA_BASE_URL`, `SUITE_RAG_EMBEDDING_MODEL_ID`, `SUITE_RAG_EMBEDDING_MODEL_VERSION`
and `SUITE_RAG_ANSWER_MODEL_ID` in the same external Secret. Provision the approved gateway and
PostgreSQL model records, the tenant policy and scoped egress to the local Ollama service before
enabling the value. The chart keeps its default network isolation in both modes.
See the [persistent query profile](../RAG_SECURITY_MODEL.md#persistent-query-endpoint).

Use transport security and the trust roots required by the site. Keep migration-owner credentials
with the separate migration procedure. A Secret update takes effect when the pod is replaced.
For key rotation, prepare a versioned Secret, change `runtimeSecret` and verify authentication
before retiring the old version.

## Install, upgrade and roll back

Create a site values file containing `image`, `runtimeSecret` and `dataClaim`. The latter two
are names of existing resources. The chart validates these inputs and requires an image digest.
Supply the intended namespace, release, context and values-file path in the variables below.
On dev001 use the project-owned Helm client through Compose project `collabio`, with the host
coordination locks and an isolated rehearsal namespace.

```bash
chart=infra/helm/collabio
helm lint --strict "$chart" -f "$values"
helm install "$release" "$chart" --kube-context "$context" -n "$ns" -f "$values" --wait
kubectl --context "$context" -n "$ns" rollout status "deployment/$release"
helm upgrade "$release" "$chart" --kube-context "$context" -n "$ns" -f "$updated_values" --wait
helm history "$release" --kube-context "$context" -n "$ns"
helm rollback "$release" "$known_good_revision" --kube-context "$context" -n "$ns" --wait
```

Verify the expected image and resource limits, a fresh pod UID, the same PVC and an application
read on each revision. The Service is named `collabio-<release>` and listens on port 8000.
The probes check HTTP `/health`. Helm rollback restores the workload definition.
Persistent data and external database schemas require their own backup and recovery procedure.

## Offline profile checks, 2026-12-31

Helm 3.21.4 linted chart 0.3.0 in strict mode. With persistent RAG
both enabled and disabled, the omitted setting rendered as `sdk` and
both explicit values rendered as selected. The schema rejected a boolean
and an unknown name. See the [dev001 evidence](DEV001_OPERATIONS_LOG.md#2026-12-31-workspace-s3-read-limits).
No cluster upgrade was performed.

## Development evidence, 2026-12-08

On dev001, Helm 3.21.4 installed the chart from commit `2131b567` into a fresh restricted namespace on the three-node
`k3d-collabio-provider` cluster. Kubernetes admitted the manifests in a server-side dry run with
a numeric release name. Helm rejected a mutable tag and a missing Secret name. The rehearsal
imported the existing linux/amd64 image via its manifest
`sha256:b5782c944473bd65c99e1c034198ea79803e74277a4bdf70e9c9b0ed8f86e3f8`.
Its config matches the scanned API runtime in the [v1 assessment](PRODUCTION_V1.md).

Install, upgrade and rollback started three different pods with memory limits of 512, 640 and
512 MiB. All three returned a healthy response, ran as UID 10001 without a mounted Kubernetes
token and returned HTTP 401 on a protected KB route supplied with development headers. All
read the same synthetic marker from the same claim. A peer pod checked the Service and the
reverse TCP path. Both directions were denied, succeeded with a temporary peer-specific
allowance, and were denied again when the allowance was removed.

| Evidence under `/home/extern/collabio/tmp/helm-v1-20261208/` | SHA-256 |
| --- | --- |
| `final-revisions.log` | `ba49be22bcbb41a411e140b0ae32036dd5adc4e23c5b9fdfb610588e96f5509e` |
| `network-final.log` | `ce754cc4d749585ddd60e5cf09df79dc319843f94951372c2c08db52a6d364fe` |
| `install-values.yaml` | `66752a842af89bb69e7e7fd12164e8113929c488ddf83fc90a67b8ee71906dc6` |
| `quality.log`, 4,113 tests, Ruff, format and Mypy | `cbae0f3ec8f81256adb89e1147812d018179819e12bcf46d41ff13a41a029cf2` |

The rehearsal used synthetic credentials and unreachable database, S3 and OIDC issuer names.
Site acceptance requires a signed image and real provider configuration, reviewed network
allowances, a successful OIDC login and revocation, role-specific database and audit operations,
and an authorized object write/read over TLS. Include backup, restore and compatibility of the
previous release with the site schema before admitting tenant traffic. The Office decoder,
production RAG path and external continuity approvals retain their separate release decisions.

The Helm manual describes revision selection. The Kubernetes specification explains how
allowances from multiple policies apply to a pod. [Helm rollback](https://helm.sh/docs/helm/helm_rollback/)
and [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
