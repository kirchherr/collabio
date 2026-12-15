# Self-Hosted Provider Development on dev001

## Purpose and boundary

The `collabio-provider` k3d cluster is Collabio's complete local integration target for Ceph RGW and OpenBao. It runs on the shared Docker daemon without changing the Tricert or Webcut projects. The existing Collabio PostgreSQL, API, MinIO and scanner services remain in Compose project `collabio`.

Three K3s server containers provide Kubernetes and embedded etcd quorum behavior. They represent three simulated zones, but they are not three physical failure domains. Evidence from this cluster must use `environment=development-single-physical-host` and `production_ha_claim=false`.

## Safety properties

- Kubernetes API binds only to `127.0.0.1:26443`.
- k3d, kubectl and Helm are project-local, checksum-verified tools; no package is installed globally.
- K3s, Rook, Ceph and OpenBao images are multi-architecture digest pins.
- Kubernetes Secret encryption uses `secretbox`; API auditing records metadata, never request or response bodies.
- OpenBao uses TLS, three Raft voters, two file audit devices and independent local-path PVCs.
- Ceph uses three retained local block PVs with exact node affinity. Each PV resolves through a real `/dev/collabio-provider-osd` block-device alias inside its assigned k3d node to an 8 GiB sparse file below `.provider-runtime/self-hosted/nodes`; `useAllDevices` and `useAllNodes` remain false.
- RGW uses TLS and OpenBao Transit SSE-KMS. The storage master key is non-exportable and distinct from the asymmetric audit-signing key.
- Runtime credentials, TLS private keys and OpenBao custody material are mode `0600` below the ignored runtime directory.
- The lifecycle script acquires `build.lock` before `docker.lock`, prints the shared Docker inventory before starts, and has no delete or destroy command.
- The Ceph toolbox has a read-only root filesystem, RuntimeDefault seccomp, explicit non-root pod/container identities and only bounded `emptyDir` write paths.
- New servers run the digest-pinned upstream K3s image. The Alpine exporter runs as 65532:65532
  with no network, capabilities or writable root. Its only output is a storage archive.
  The launcher checks the pinned SHA-256 before staging it under a fingerprint of K3s, the
  archive digest and the hook. [k3d mounts](https://k3d.io/stable/usage/configfile/) expose
  both files read-only. The startup hook checks the digest again before extraction.
  K3s, udev and block-device administration remain privileged development operations.
  The DS-0002 exception has been removed. Keep the runtime directory private.
- Only the three existing dev001 containers may retain the legacy layout. Before start,
  all three must match the pinned image reference, image ID, stack and fingerprint.
  No legacy image is built or selected for a new cluster. A mismatch requires investigation.
  For new nodes, verify the upstream image ID and the two read-only mounts as well.
- During an update, build the exporter twice without cache on dev001, compare archive
  hashes and inspect the changed contents before updating the approved pin. Rehearse
  the hook on the pinned base before provisioning. Verify the udev control socket and
  a successful bounded rules reload. Exhausted inotify capacity requires host coordination
  before any restart. Never recreate the existing cluster as part of this test.
- The application protocol probe is an ephemeral Restricted-PSS Job with an unmounted service-account token, a read-only root filesystem and exact DNS, RGW and OpenBao egress only. It cannot write objects, sign, delete or emit bucket names.

## Inotify capacity before starting nodes

On dev001 all three existing servers run udevd as UID 0 in the host user namespace.
On 2026-12-15 a capability-free, networkless probe under that UID received `EMFILE`
on the first `inotify_init1`. Opening an ordinary file still succeeded with a soft
descriptor limit of 1,048,576. The same image under UID 65532 held three instances
and three watches simultaneously. The per-UID instance limit was 128 and the watch
limit 65,536. This distinguishes the two [EMFILE causes](https://man7.org/linux/man-pages/man2/inotify_init.2.html).
The failure occurred before a watch could be added. Raising the watch limit or the
process file limit would leave this cause in place.

With the current checkout installed in the project root, run
`tools/self-hosted/provider-dev-stack.sh inotify-check` as `extern`. The command acquires
both locks and releases every test descriptor on exit. Creation checks three slots,
and starting a stopped cluster checks one per stopped server. The result is a momentary
lower bound. It reserves no resources and does not prove that udev or Kubernetes is ready.
Do not use the older shared launcher for this check. For the isolated candidate, use
the [recorded verification procedure](DEV001_OPERATIONS_LOG.md#2026-12-15-eps-and-inotify).

1. If the result is `uid_instance_limit`, pause new node starts. Ask the host administrator
   to check UID 0 consumers and coordinate with the other projects. A runaway consumer
   needs investigation. Do not stop services to free slots during a rehearsal.
2. Record the current kernel setting and the existing persistent configuration. If needed,
   the administrator can trial a coordinated increase from 128 to 512 with
   `sudo sysctl -w fs.inotify.max_user_instances=512`. This value is a trial for this host.
   Never reduce an existing higher setting. Check `sysctl -n fs.inotify.max_user_instances`
   and repeat the probe under UID 0. Require `ready` and `available_at_least=3`.
3. Repeat the isolated storage hook on the pinned base. Require the udev control socket
   and a successful bounded rules reload. Check the original three nodes remain Ready.
   Keep the running cluster intact. A restart or migration needs its own change window.
4. After measuring headroom and kernel memory use, the administrator can persist the
   agreed setting in the host-managed sysctl configuration. For rollback, restore only
   that setting and its previous persistence after verifying usage fits the old budget.
   Recheck both the effective value and probe. A failed check blocks provisioning.

## Lifecycle

```sh
cd /home/extern/collabio
tools/self-hosted/provider-dev-stack.sh bootstrap
tools/self-hosted/provider-dev-stack.sh status
tools/self-hosted/provider-dev-stack.sh stop
tools/self-hosted/provider-dev-stack.sh start
tools/self-hosted/provider-dev-stack.sh reconcile
tools/self-hosted/provider-dev-stack.sh protocol-probe I_APPROVE_READ_ONLY_PROVIDER_PROTOCOL_PROBE
```

`bootstrap` is convergent. `start` starts only the exact `collabio-provider` cluster. `reconcile` is the normal recovery command after a host restart because Linux loop devices and Shamir unseal state do not survive that restart by themselves.

`protocol-probe` is a separately confirmed, non-tenant integration check. It builds and imports the current Collabio runtime image, creates one at-most-ten-minute and single-use OpenBao token with exact signing-key metadata-read permission, and runs authenticated TLS reads against RGW and OpenBao. The temporary Job, Secret, ConfigMap and token are removed after success or failure. The metadata-only report is written to `.provider-runtime/self-hosted/evidence/provider-protocol-probe-report.json`; it is development evidence and always states `production_evidence_admissible=false` and `production_ha_claim=false`.

The development profile deliberately has no automated destruction path. Removal requires a reviewed backup, verification that the exact target remains under `/home/extern/collabio`, and explicit operator authorization.

## Access

No RGW or OpenBao service is permanently published. Run an on-demand loopback-only port-forward after checking `ss -ltn` and the active Compose profiles:

```sh
export KUBECONFIG=/home/extern/collabio/.provider-runtime/self-hosted/state/kubeconfig.yaml
.provider-runtime/self-hosted/bin/kubectl -n openbao port-forward service/openbao-active 29101:8200
.provider-runtime/self-hosted/bin/kubectl -n rook-ceph port-forward service/rook-ceph-rgw-collabio-objects 29100:443
```

Ports `29100` and `29101` are already reserved to Collabio but are also used by the optional MinIO restore profile. A port collision is a stop condition; never run both access paths at once.

## Recovery order

1. Restore or start the Kubernetes control plane and verify all three etcd members.
2. Reattach the exact sparse OSD backing files.
3. Restore OpenBao PVCs if needed, unseal all voters and verify Raft quorum.
4. Verify the non-exportable storage and signing keys.
5. Recover Ceph monitors and OSDs, then require `HEALTH_OK`.
6. Start RGW and verify TLS, KMS, versioning, Object Lock and exact-version reads.
7. Run the read-only Collabio protocol probe before preparing any provider mutation.
8. Run the separately authorized synthetic WORM acceptance and isolated restore before enabling development writes against RGW.

OpenBao must remain recoverable independently of Ceph. A same-cluster snapshot is useful development evidence but never substitutes for the production isolated-restore and cross-site requirements.
