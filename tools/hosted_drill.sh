#!/usr/bin/env bash
# Synthetic development proof only. No cluster credentials or host data mounts.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd -P)
[[ $(hostname -s) == dev001 && $root == /home/extern/collabio/tmp/*/src ]]
cd "$root"
[[ ${DRILL_IMAGE:-} =~ ^sha256:[0-9a-f]{64}$ ]]
out=$(mktemp -d "$root/../proof.XXXXXXXX")
echo "Private evidence $out"
exec 3>&1
exec > "$out/rehearsal.log" 2>&1
exec </dev/null
export DRILL_ID=${out##*/} COMPOSE_IGNORE_ORPHANS=true
compose=(docker compose -p collabio -f "$root/docker/hosted-drill.compose.yml")
services=(dr-primary dr-standby dr-return dr-pitr dr-logical dr-objects dr-recovered dr-client)
network=collabio_rehearsal
exec 8>/home/extern/.codex-coordination/build.lock
flock -w 600 8
exec 9>/home/extern/.codex-coordination/docker.lock
flock -w 600 9
inventory() {
    { docker compose -p collabio ls; docker ps --format '{{.Names}} {{.Ports}}'; ss -ltn; } >> "$out/preflight.log"
}
dc() { "${compose[@]}" "$@"; }
inside() { dc exec -T "$@"; }
sql() { inside "$1" psql -X -Atq -v ON_ERROR_STOP=1 -U collabio_owner -d drill -c "$2"; }
probe() { inside dr-client python tests/hosted_recovery.py "$1"; }
now() { date +%s%3N; }
elapsed() { echo "$1_ms=$(( $(now) - $2 ))"; }
owner() {
    local service=$1
    [[ $(docker inspect -f '{{index .Config.Labels "org.collabio.rehearsal"}} {{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}}' "collabio-$service-1") == "$DRILL_ID collabio $service" ]]
}
cleanup() {
    local code=$? s
    trap - EXIT
    inventory
    for s in "${services[@]}"; do
        if docker inspect "collabio-$s-1" >/dev/null 2>&1; then
            owner "$s" || { echo "Foreign service, refusing cleanup" >&2; exit 1; }
        fi
    done
    if ((code != 0)); then
        dc logs --tail=20 dr-primary dr-objects dr-recovered > "$out/diagnostics.log" 2>&1 || true
        for s in dr-standby dr-return dr-pitr; do
            inside "$s" bash -c 'tail -20 /tmp/*.log' >> "$out/diagnostics.log" 2>&1 || true
        done
    fi
    dc rm -s -f "${services[@]}" >> "$out/cleanup.log" 2>&1
    if [[ $(docker network inspect -f '{{index .Labels "org.collabio.rehearsal"}} {{.Internal}} {{len .Containers}}' "$network") == "$DRILL_ID true 0" ]]; then
        docker network rm "$network" >> "$out/cleanup.log"
    else
        echo "Rehearsal network ownership or occupancy changed" >&2
        exit 1
    fi
    curl -fsS --max-time 5 http://127.0.0.1:8000/health > "$out/health.json"
    exec >&3 2>&1
    (cd "$out" && sha256sum ./*.log health.json > SHA256SUMS && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS)
    exit "$code"
}
stop_test_service() {
    inventory
    owner "$1"
    dc stop -t 25 "$1"
    [[ $(docker inspect -f '{{.State.Status}} {{.State.ExitCode}}' "collabio-$1-1") == "exited 0" ]]
}
wait_for_sql() {
    local n
    for n in {1..60}; do
        if [[ $(sql "$1" "$2") == t ]]; then return 0; fi
        sleep 0.5
    done
    return 1
}

inventory
docker image inspect "$DRILL_IMAGE" -f '{{.Id}}' > "$out/images.log"
dc config --format json | jq -e --arg root "$root/" --arg run "$DRILL_ID" '
    .name == "collabio" and .networks.rehearsal.internal and
    (.services | length == 8) and
    all(.services[];
        .labels["org.collabio.rehearsal"] == $run and
        (.networks | keys == ["rehearsal"]) and
        (.ports // [] | length == 0) and (.privileged != true) and
        all(.volumes[]?; .type == "bind" and .read_only and (.source | startswith($root)))
    )' >/dev/null
[[ -z $(docker network ls --format '{{.Name}}' --filter "name=^$network$") ]]
for service in "${services[@]}"; do
    [[ -z $(docker ps -aq --filter label=com.docker.compose.project=collabio --filter "label=com.docker.compose.service=$service") ]]
    [[ -z $(docker ps -aq --filter "name=^/collabio-$service-1$") ]]
done
trap cleanup EXIT
dc up --pull never --no-build --no-recreate -d --wait --wait-timeout 120 "${services[@]}"
[[ $(docker network inspect -f '{{.Internal}} {{len .Containers}}' "$network") == "true 8" ]]
for service in "${services[@]}"; do
    owner "$service"
    docker inspect -f '{{.Name}} {{.Config.Image}} {{.Image}}' "collabio-$service-1" >> "$out/images.log"
done

# This fixture migrates the empty database, provisions the test buckets and runs a loopback model.
inside dr-client pytest -p no:cacheprovider -o addopts="" -qs tests/test_persistent_rag_api.py > "$out/load.log" 2>&1
grep 'RAG_WORKLOAD' "$out/load.log"
[[ $(grep -c 'RAG_WORKLOAD' "$out/load.log") == 4 ]]
sql dr-primary 'SHOW server_version'
inventory
inside dr-standby bash -ec '
    pg_basebackup -h dr-primary -U collabio_owner -D "$PGDATA" -X stream -R -c fast
    pg_ctl -D "$PGDATA" -l /tmp/standby.log -w start
'
wait_for_sql dr-primary "SELECT count(*)=1 FROM pg_stat_replication WHERE state='streaming'"
[[ $(sql dr-standby 'SELECT pg_is_in_recovery()') == t ]]

begin=$(now)
inside dr-pitr bash -ec '
    pg_basebackup -h dr-primary -U collabio_owner -D /var/lib/postgresql/base -X stream -c fast
    pg_verifybackup /var/lib/postgresql/base
'
elapsed verified_backup "$begin"
probe v1
point=$(sql dr-primary "SELECT pg_create_restore_point('held_before_v2')")
probe v2
logical=$(now)
inventory
inside dr-logical bash -ec '
    mkdir -m 700 /var/lib/postgresql/dump
    cd /var/lib/postgresql/dump
    pg_dump -h dr-primary -U collabio_owner -Fc -f drill.dump drill
    sha256sum drill.dump > drill.dump.sha256
    sha256sum -c drill.dump.sha256
    pg_restore -U collabio_owner -d drill --exit-on-error --single-transaction drill.dump
    echo "sha256:$(sha256sum drill.dump | cut -c1-64)" > receipt
'
inside dr-logical tar -C /var/lib/postgresql -cf - dump | inside dr-client tar -C /tmp -xf -
probe logical
elapsed logical_restore "$logical"
flush=$(sql dr-primary 'SELECT pg_current_wal_flush_lsn()')
[[ $point =~ ^[0-9A-F]+/[0-9A-F]+$ && $flush =~ ^[0-9A-F]+/[0-9A-F]+$ ]]
[[ $(sql dr-primary "SELECT '$flush'::pg_lsn > '$point'::pg_lsn") == t ]]
wal=$(sql dr-primary "SELECT pg_walfile_name('$flush'::pg_lsn)")
[[ $wal =~ ^[0-9A-F]{24}$ ]]
sql dr-primary 'SELECT pg_switch_wal()' >/dev/null
inside dr-primary timeout 60 bash -ec 'until test -s "/var/lib/postgresql/wal/$1"; do sleep 0.2; done' bash "$wal"
inside dr-primary tar -C /var/lib/postgresql -cf - --exclude='*.tmp' wal |
    inside dr-pitr tar -C /var/lib/postgresql -xf -
inside dr-primary bash -ec 'cd /var/lib/postgresql && sha256sum wal/????????????????????????' > "$out/wal.log"
inside dr-pitr bash -ec 'cd /var/lib/postgresql && sha256sum -c -' < "$out/wal.log"
wait_for_sql dr-standby "SELECT pg_last_wal_replay_lsn() >= '$flush'::pg_lsn"
echo "verified_replay_through=$flush restore_point=$point"
# Fail closed on a changed copy, keeping the actual backup pristine.
inside dr-pitr bash -ec '
    cd /var/lib/postgresql
    cp -a base changed
    printf "invalid" >> changed/PG_VERSION
    if pg_verifybackup changed > /tmp/negative.log 2>&1; then exit 1; fi
    grep -q PG_VERSION /tmp/negative.log
    pg_verifybackup base
'
echo "changed_backup_rejected=true"
failover=$(now)
stop_test_service dr-primary
# Require the old primary to be offline, not just lagging.
inside dr-standby bash -ec 'status=0; pg_isready -t 3 -h dr-primary -U collabio_owner -d drill || status=$?; test "$status" = 2'
inventory
owner dr-standby
inside dr-standby bash -ec 'pg_ctl -D "$PGDATA" -w promote'
[[ $(sql dr-standby 'SELECT NOT pg_is_in_recovery()') == t ]]
elapsed promoted "$failover"
probe promoted
elapsed promoted_read_write "$failover"

# Rebuild a fresh return node. Never restart the old primary on its stale timeline.
inventory
rebuild=$(now)
inside dr-return bash -ec '
    pg_basebackup -h dr-standby -U collabio_owner -D "$PGDATA" -X stream -R -c fast
    pg_ctl -D "$PGDATA" -l /tmp/return.log -w start
'
wait_for_sql dr-standby "SELECT count(*)=1 FROM pg_stat_replication WHERE state='streaming'"
elapsed return_streaming "$rebuild"
sql dr-return "SELECT pg_wal_replay_pause()"
wait_for_sql dr-return "SELECT pg_get_wal_replay_pause_state()='paused'"
probe v4
required=$(sql dr-standby 'SELECT pg_current_wal_flush_lsn()')
[[ $required =~ ^[0-9A-F]+/[0-9A-F]+$ ]]
wait_for_sql dr-return "SELECT pg_last_wal_receive_lsn() >= '$required'::pg_lsn"
caught_up="SELECT pg_is_in_recovery() AND pg_last_wal_replay_lsn() >= '$required'::pg_lsn"
[[ $(sql dr-return "$caught_up") == f ]]
probe lagging
echo "received_but_stale=true required_replay=$required"
resume=$(now)
sql dr-return "SELECT pg_wal_replay_resume()"
wait_for_sql dr-return "$caught_up"
elapsed replay_caught_up "$resume"
probe caught_up
inventory
owner dr-standby
owner dr-return
[[ $(sql dr-return "$caught_up") == t ]]
switch=$(now)
inside dr-standby bash -ec 'pg_ctl -D "$PGDATA" -m fast -w stop'
inside dr-return bash -ec 'status=0; pg_isready -t 3 -h dr-standby -U collabio_owner -d drill || status=$?; test "$status" = 2'
[[ $(sql dr-return "$caught_up") == t ]]
inventory
inside dr-return bash -ec 'pg_ctl -D "$PGDATA" -w promote'
[[ $(sql dr-return 'SELECT NOT pg_is_in_recovery()') == t ]]
elapsed return_promoted "$switch"
probe returned
elapsed return_read_write "$switch"

inventory
restore=$(now)
inside dr-pitr bash -ec '
    mkdir -p "$(dirname "$PGDATA")"
    cp -a /var/lib/postgresql/base "$PGDATA"
    touch "$PGDATA/recovery.signal"
    echo "$1" >> "$PGDATA/postgresql.auto.conf"
    pg_ctl -D "$PGDATA" -l /tmp/restore.log -w start -o "-c archive_mode=off -c recovery_target_name=held_before_v2 -c recovery_target_action=pause"
' bash "restore_command = 'cp /var/lib/postgresql/wal/%f %p'"
wait_for_sql dr-pitr "SELECT pg_is_in_recovery() AND pg_get_wal_replay_pause_state()='paused'"
elapsed paused_recovery "$restore"
probe copy
elapsed object_copy_and_controls "$restore"
stop_test_service dr-objects
probe verify
elapsed recovery_verified_without_original "$restore"
offline=$(now)
probe offline
elapsed original_read_rejection "$offline"
echo "unavailable_original_rejected=true"
probe load
elapsed recovery_including_load "$restore"
elapsed drill_including_load "$begin"
echo "synthetic_rehearsal_complete=true"
