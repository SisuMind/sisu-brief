#!/usr/bin/env bash
set -euo pipefail
docker run -d --name ollama -p 127.0.0.1:11434:11434 ollama/ollama:0.12.6
curl --retry 25 --retry-all-errors --retry-delay 2 -fsS http://127.0.0.1:11434/api/version
docker exec ollama ollama pull qwen3:4b-instruct > /tmp/pull.log 2>&1 || {
  tail -c 300 /tmp/pull.log
  exit 1
}
