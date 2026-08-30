#!/usr/bin/env bash
# Re-sync server/ and frontend/ from the monorepo working copy.
#
#   MONO=/path/to/Info_Prop_Framework_Project/Info_Prop_Framework_Project ./scripts/sync.sh
#
# One-way: monorepo -> this repo. Only git-tracked files are copied (so node_modules,
# dist, temp_uploads etc. never come along). This repo's own files are preserved:
# server/Project.toml, the root README, .gitignore, scripts/, everything under data/.
set -euo pipefail

MONO="${MONO:?set MONO to the monorepo inner dir (…/Info_Prop_Framework_Project/Info_Prop_Framework_Project)}"
APP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="$(cd "$MONO/.." && pwd)"

SRV_REL="Info_Prop_Framework_Project/InfoPropFrmwrk/src/Server"
FE_REL="Info_Prop_Framework_Project/InfoPropFrmwrk/src/FrontEnd"

# files this repo owns that must survive a sync
declare -a KEEP=( "server/Project.toml" )

sync_dir() {
    local rel="$1" dst="$2"
    local tmp; tmp="$(mktemp -d)"
    for k in "${KEEP[@]}"; do
        [[ "$k" == "$dst/"* && -f "$APP/$k" ]] && { mkdir -p "$tmp/$(dirname "${k#"$dst"/}")"; cp "$APP/$k" "$tmp/${k#"$dst"/}"; }
    done
    rm -rf "${APP:?}/$dst"; mkdir -p "$APP/$dst"
    ( cd "$REPO_ROOT" && git ls-files "$rel" ) | sed "s|$rel/||" | while read -r f; do
        mkdir -p "$APP/$dst/$(dirname "$f")"
        cp "$REPO_ROOT/$rel/$f" "$APP/$dst/$f"
    done
    ( cd "$tmp" && find . -type f ) | sed 's|^\./||' | while read -r f; do
        mkdir -p "$APP/$dst/$(dirname "$f")"; cp "$tmp/$f" "$APP/$dst/$f"
    done
    rm -rf "$tmp"
}

sync_dir "$SRV_REL" server
sync_dir "$FE_REL"  frontend

echo "synced: server ($(find "$APP/server" -type f | wc -l) files), frontend ($(find "$APP/frontend" -type f | wc -l) files)"
echo "review: git -C \"$APP\" status"
