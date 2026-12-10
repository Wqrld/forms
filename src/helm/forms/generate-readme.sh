#!/usr/bin/env bash
# Regenerate README.md from the "## @param" comments of values.yaml with
# bitnami's readme-generator-for-helm. Uses npx when Node.js is available
# (as in CI), otherwise a locally built docker image (as Drive and Docs do).
set -eu

cd "$(dirname -- "${BASH_SOURCE[0]}")"

READMEGEN_VERSION="${READMEGEN_VERSION:-2.7.2}"

if command -v npx >/dev/null 2>&1; then
  npx --yes "@bitnami/readme-generator-for-helm@${READMEGEN_VERSION}" -v values.yaml -r README.md
  exit 0
fi

if ! docker image inspect readme-generator-for-helm:latest >/dev/null 2>&1; then
  tmp_dir="$(mktemp -d)"
  git clone --depth 1 https://github.com/bitnami/readme-generator-for-helm.git "${tmp_dir}"
  docker build -t readme-generator-for-helm:latest "${tmp_dir}"
  rm -rf "${tmp_dir}"
fi
docker run --rm -v "$(pwd)":/source -w /source readme-generator-for-helm:latest \
  readme-generator -v values.yaml -r README.md
