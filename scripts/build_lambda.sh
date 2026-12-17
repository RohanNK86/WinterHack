#!/usr/bin/env bash
# Builds backend/build/lambda for Lambda (Python 3.12, arm64). No Docker needed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/backend/build/lambda"
rm -rf "$OUT" && mkdir -p "$OUT"
python3 -m pip install -q -r "$ROOT/backend/requirements.txt" -t "$OUT" \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.12 --only-binary=:all: --upgrade
rm -rf "$OUT"/boto3 "$OUT"/botocore   # the Lambda runtime provides these
cp -R "$ROOT/backend/raasta" "$OUT/raasta"
mkdir -p "$OUT/contracts" && cp -R "$ROOT/policies" "$OUT/policies" && cp -R "$ROOT/contracts/mocks" "$OUT/contracts/mocks"
echo "built $OUT ($(du -sh "$OUT" | cut -f1))"
