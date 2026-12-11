#!/usr/bin/env bash
set -euo pipefail

export PYTHONNOUSERSITE=1

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_DIR="${ROOT_DIR}/.conda-env"

if [[ ! -x "${ENV_DIR}/bin/python" ]]; then
  conda create -y -p "${ENV_DIR}" -c conda-forge \
    python=3.12 pkg-config glib pango cairo ffmpeg sox
fi

export PATH="${ENV_DIR}/bin:${PATH}"
export PKG_CONFIG_PATH="${ENV_DIR}/lib/pkgconfig${PKG_CONFIG_PATH:+:${PKG_CONFIG_PATH}}"
python -m pip install -r "${ROOT_DIR}/code/requirements.txt"
(cd "${ROOT_DIR}/code/remotion" && npm ci)

echo "Core environment ready at ${ENV_DIR}"
echo "Run: source ${ENV_DIR}/bin/activate"
echo "Then install Qwen backends with: bash ${ROOT_DIR}/scripts/install_qwen.sh"
