#!/usr/bin/env bash
set -euo pipefail

TAG="${1:-v0.3.1}"
REPO="scarlel96-design/heretic-studio"

if ! command -v gh >/dev/null 2>&1; then
  echo "Error: GitHub CLI (gh) is required. Install from https://cli.github.com/"
  exit 1
fi

echo "Publishing ${TAG} to ${REPO}..."
gh release create "${TAG}" \
  --repo "${REPO}" \
  --title "Heretic Studio ${TAG}" \
  --notes-file RELEASE_NOTES.md \
  SHA256SUMS.txt

echo "Done: https://github.com/${REPO}/releases/tag/${TAG}"
