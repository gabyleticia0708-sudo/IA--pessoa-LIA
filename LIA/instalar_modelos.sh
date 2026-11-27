#!/usr/bin/env bash
set -euo pipefail
case "${1:-leve}" in
 leve) models=(llama3.2:1b qwen3:1.7b qwen2.5-coder:3b deepseek-r1:1.5b);;
 visao) models=(gemma3:4b);;
 completo) models=(llama3.2:1b qwen3:1.7b qwen2.5-coder:3b deepseek-r1:1.5b gemma3:4b phi4-mini mistral:7b);;
 *) echo 'Use leve, visao ou completo'; exit 2;;
esac
for model in "${models[@]}"; do ollama pull "$model"; done
