#!/usr/bin/env bash
# Upload the Doodlify backend to a Hugging Face Space (Docker).
#
#   deploy/huggingface/push.sh YOUR-HF-NAME/doodlify-api
#
# Only the backend files are sent: Dockerfile, requirements, engine/ and backend/.
# New files must be added to git (git add) to be included.
# When git asks for a password, paste a Hugging Face access token with "Write" permission.
set -euo pipefail

SPACE="${1:-}"
if [[ ! "$SPACE" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]; then
  echo "Usage: deploy/huggingface/push.sh YOUR-HF-NAME/SPACE-NAME"
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BASE="${HF_GIT_BASE:-https://huggingface.co/spaces}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Downloading the Space $SPACE ..."
git clone --quiet "$BASE/$SPACE" "$TMP/space"
cd "$TMP/space"

# Replace everything in the Space with the backend files that git tracks
# (so local extras such as .venv or __pycache__ folders are never uploaded).
find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
(cd "$ROOT" && git ls-files -z engine backend Dockerfile requirements.txt .dockerignore) |
  (cd "$ROOT" && xargs -0 cp --parents -t "$TMP/space")
cp "$ROOT/deploy/huggingface/README.md" README.md

git add -A
if git diff --cached --quiet; then
  echo "Nothing changed since the last upload."
  exit 0
fi
git commit --quiet -m "Deploy Doodlify backend"
echo "Uploading ..."
git push --quiet
echo
echo "Done. Hugging Face is now building the Space (about 10 minutes):"
echo "  https://huggingface.co/spaces/$SPACE"
echo "When it is running, your backend address is:"
echo "  https://$(echo "${SPACE/\//-}" | tr '[:upper:]_.' '[:lower:]--').hf.space"
