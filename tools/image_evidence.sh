#!/usr/bin/env bash
# Called only by the hosted PR and tag jobs, after saving the image by immutable ID.
set -euo pipefail

target=$1
image=$2
archive=$3
[[ "$target" =~ ^(runtime|preview-renderer|office-image-decoder)$ ]]
[[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]]
mkdir -p artifacts
printf '%s\n' "$image" > "artifacts/$target.image-id"
config=$(tar -xOf "$archive" manifest.json | jq -er 'select(length == 1) | .[0].Config')
[[ "$config" =~ ^(blobs/sha256/[0-9a-f]{64}|[0-9a-f]{64}\.json)$ ]]
tar -xOf "$archive" "$config" | sha256sum | awk '{print "sha256:" $1}' > "artifacts/$target.config-id"
docker run --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --memory 128m --pids-limit 8 --rm -i --entrypoint python "$image" -I -B - \
  < tools/image_license_inventory.py > "$RUNNER_TEMP/$target-inventory.json"
docker run --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --memory 192m --pids-limit 8 --rm -i --entrypoint python "$image" -I -B - "$target" \
  < tools/image_notices.py > "$RUNNER_TEMP/$target-notices.json"
