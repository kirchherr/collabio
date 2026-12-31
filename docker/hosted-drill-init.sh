#!/bin/sh
# Used only by the synthetic primary on the internal rehearsal network.
mkdir -m 700 /var/lib/postgresql/wal
printf '%s\n' 'host replication collabio_owner all scram-sha-256' >> "$PGDATA/pg_hba.conf"
