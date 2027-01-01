#!/usr/bin/env bash
# Waits until no frame-rendering run is active. A failed run is not fatal here: the repair jobs render whatever is missing.
for i in $(seq 1 640); do
  s=$(gh run list -R "$GITHUB_REPOSITORY" --workflow render-frames.yml --branch research-terminal --limit 50 --json databaseId,status 2>/dev/null) || { sleep 30; continue; }
  busy=$(jq '[.[]|select(.status!="completed")]|length' <<< "$s"); echo "$(date +%T) active render runs: $busy"
  [ "$busy" = 0 ] && exit 0; sleep 30
done
echo "::warning::Still rendering after the waiting limit; repairing what is missing."
