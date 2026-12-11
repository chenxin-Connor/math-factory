#!/usr/bin/env bash
set -euo pipefail

# Keep every Python package in the project Conda environment. This prevents
# user-site packages from silently being mixed into the runtime.
export PYTHONNOUSERSITE=1

if ! python -c 'import torch' >/dev/null 2>&1; then
  # RTX 3080 is supported by the CUDA 12.8 wheels. Pin this before
  # accelerate so pip does not select a newer CUDA 13 build.
  python -m pip install --index-url https://download.pytorch.org/whl/cu128 'torch==2.9.1+cu128'
fi

if ! python -c 'import torchaudio' >/dev/null 2>&1; then
  python -m pip install --index-url https://download.pytorch.org/whl/cu128 'torchaudio==2.9.1+cu128'
fi

# Qwen3-ASR pins Transformers 4.57.6 while Qwen3-TTS currently declares 4.57.3.
# Install the shared runtime first, then install both model wrappers without
# allowing pip to replace the CUDA-enabled Torch chosen for this machine.
python -m pip install 'transformers==4.57.6' 'accelerate==1.12.0' 'huggingface-hub<1.0' \
  'filelock' 'platformdirs' \
  'qwen-omni-utils' 'librosa' 'soundfile' 'sox' 'onnxruntime' 'einops' \
  'nagisa==0.2.11' 'soynlp==0.0.493' 'gradio' 'flask' 'pytz'
# Install wrappers without dependency resolution so the ASR-compatible
# Transformers version remains selected. torchaudio is installed above.
python -m pip install --no-deps 'qwen-asr==0.0.6' 'qwen-tts==0.1.1'

echo 'Qwen3 ASR/TTS packages installed. Download model weights on first run.'
