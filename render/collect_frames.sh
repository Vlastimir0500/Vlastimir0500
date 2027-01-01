#!/usr/bin/env bash
# Gathers every frame artifact of this branch into frames/SCENE, cached frames first. Unreadable files are dropped.
mkdir -p frames/neuro frames/land
ids="$(gh run list -R "$GITHUB_REPOSITORY" --workflow render-frames.yml --branch research-terminal --limit 50 --json databaseId --jq '.[].databaseId')
$(gh run list -R "$GITHUB_REPOSITORY" --workflow finish.yml --branch research-terminal --limit 50 --json databaseId --jq '.[].databaseId') $GITHUB_RUN_ID"
ids=$(echo $ids | tr ' ' '\n' | sort -u)
for id in $ids; do
  for a in $(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$id/artifacts?per_page=100" --jq '.artifacts[]|select(.expired|not)|select(.name|test("^(frames|repaired)-"))|.name'); do
    for try in 1 2 3; do rm -rf "dl/$id/$a"; gh run download "$id" -R "$GITHUB_REPOSITORY" -n "$a" -D "dl/$id/$a" && break; sleep 10; done
  done
done
for s in neuro land; do
  cp -n render/cache/$s/*.png frames/$s/ 2>/dev/null
  find dl -path "*/$s/*.png" -exec cp -n {} frames/$s/ \; 2>/dev/null
done
python3 - <<'P'
from pathlib import Path
from PIL import Image
for p in Path("frames").glob("*/*.png"):
    try:
        with Image.open(p) as i: i.load()
    except Exception: print("dropped", p); p.unlink()
P
for s in neuro land; do echo "$s: $(ls frames/$s | wc -l) frames"; done
