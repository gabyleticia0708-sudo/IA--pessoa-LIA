#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
if ! cmp -s requirements.txt .venv/lia-requirements.txt; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/lia-requirements.txt
fi
if ! command -v ollama >/dev/null 2>&1; then
  echo 'Ollama não encontrado. Instale com o script oficial: curl -fsSL https://ollama.com/install.sh | sh'
  exit 1
fi
mkdir -p .data
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 nohup ollama serve >.data/ollama.log 2>&1 &
  for i in $(seq 1 30); do curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break; sleep 1; done
fi
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null
model="${1:-llama3.2:1b}"
if ! ollama show "$model" >/dev/null 2>&1; then ollama pull "$model"; fi
HOST=127.0.0.1
if [[ -n "${CODESPACES:-}" ]]; then export LIA_HTTPS=1; HOST=0.0.0.0; fi
if [[ -n "${CODESPACES:-}" ]]; then
  echo "Abra a porta ${PORT:-8000} como privada no Codespaces."
else
  echo "Abra http://localhost:${PORT:-8000} no Chrome."
fi
exec .venv/bin/python -m uvicorn app:app --host "$HOST" --port "${PORT:-8000}"
