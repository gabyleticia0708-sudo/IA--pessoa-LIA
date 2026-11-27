#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
.venv/bin/pip install -r requirements.txt -r requirements-voice.txt
voice_data="${LIA_DATA:-$PWD/.data}"
mkdir -p "$voice_data/voice"
voice_python="$PWD/.venv/bin/python"
(cd "$voice_data/voice" && "$voice_python" -m piper.download_voices pt_BR-faber-medium)
test -s "$voice_data/voice/pt_BR-faber-medium.onnx"
test -s "$voice_data/voice/pt_BR-faber-medium.onnx.json"
.venv/bin/python -c 'import os; from pathlib import Path; from faster_whisper import WhisperModel; WhisperModel(os.getenv("LIA_WHISPER","tiny"),device="cpu",compute_type="int8",download_root=str(Path(os.getenv("LIA_DATA",".data"))/"whisper"))'
echo 'Voz instalada. Reinicie a LIA. A voz padrão deste pacote pode não ser feminina; configure outra voz pt_BR Piper se desejar.'
