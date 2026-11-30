#!/bin/bash
# reink.sh <source-image> <prompt-file> <out.png> [KEY=VALUE ...]
# Fills {KEY} placeholders in the prompt and runs Codex's built-in image_gen on the source.
set -euo pipefail
SRC=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); PROMPT=$(cat "$2"); OUT=$3; shift 3
for kv in "$@"; do k=${kv%%=*}; v=${kv#*=}; PROMPT=${PROMPT//\{$k\}/$v}; done
if grep -q '{[A-Z_]*}' <<<"$PROMPT"; then echo "unfilled placeholder: $(grep -o '{[A-Z_]*}' <<<"$PROMPT" | sort -u | tr '\n' ' ')" >&2; exit 2; fi
DIR=$(cd "$(dirname "$OUT")" && pwd); NAME=$(basename "$OUT")
printf '%s' "Use your built-in image generation tool (image_gen) to edit the attached image per the following brief, then save the resulting PNG as $NAME in the current directory and report its pixel size. Brief: $PROMPT" \
  | codex exec -m "${CODEX_IMAGE_MODEL:-gpt-5.6-luna}" --skip-git-repo-check -s workspace-write -C "$DIR" -i "$SRC" - > "$DIR/${NAME%.png}.log" 2>&1
test -s "$OUT" && echo "$OUT" || { echo "no image produced; see ${NAME%.png}.log" >&2; exit 1; }
