#!/usr/bin/env bash
# ==============================================================================
# Update Existing Refractory Server In-Place & Restart Cleanly
# Works whether the server is run via systemd, tmux/screen, nohup, or pm2
# ==============================================================================
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "=================================================================="
echo " Updating Refractory Server in: ${APP_DIR}"
echo "=================================================================="

cd "${APP_DIR}"

# 1. Detect active virtual environment
VENV_DIR=""
for cand in "${APP_DIR}/venv" "${APP_DIR}/.venv" "/home/ubuntu/refractory-trl/venv" "/home/ubuntu/refractory-server/venv"; do
    if [ -x "${cand}/bin/python" ]; then
        VENV_DIR="${cand}"
        break
    fi
done

if [ -z "${VENV_DIR}" ]; then
    echo "[!] Virtual environment not found, creating ${APP_DIR}/venv..."
    python3 -m venv "${APP_DIR}/venv"
    VENV_DIR="${APP_DIR}/venv"
fi

echo "[1/4] Using Python venv: ${VENV_DIR}"

# 2. Re-install editable refractory_core package so updated formulas/shapes in refractory_core/ are active
echo "[2/4] Updating refractory_core package in venv..."
"${VENV_DIR}/bin/pip" uninstall -y refractory_core refractory-core refractory-ai 2>/dev/null || true
find "${VENV_DIR}/lib" -name "refractory_core*" -exec rm -rf {} + 2>/dev/null || true
"${VENV_DIR}/bin/pip" install -e "${APP_DIR}" --no-deps --quiet || "${VENV_DIR}/bin/pip" install -e "${APP_DIR}" --no-deps

# 3. Stop any old uvicorn / python processes holding port 8000
echo "[3/4] Stopping old backend processes on port 8000..."
sudo systemctl stop refractory 2>/dev/null || true
sudo fuser -k 8000/tcp 2>/dev/null || true
sudo pkill -9 -f "uvicorn" 2>/dev/null || true
sleep 1

# 4. Update systemd service to point to APP_DIR and start it
echo "[4/4] Starting updated server from ${APP_DIR}..."
CURRENT_USER="$(whoami)"
sudo tee /etc/systemd/system/refractory.service >/dev/null <<EOF
[Unit]
Description=RefractoryAI BOF Lining Copilot Server (FastAPI / Uvicorn)
After=network.target

[Service]
Type=simple
User=${CURRENT_USER}
Group=${CURRENT_USER}
WorkingDirectory=${APP_DIR}
Environment="PATH=${VENV_DIR}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Environment="PYTHONPATH=${APP_DIR}"
Environment="PYTHONUNBUFFERED=1"
Environment="OMP_NUM_THREADS=4"
Environment="MKL_NUM_THREADS=4"
ExecStart=${VENV_DIR}/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-keep-alive 120
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable refractory
sudo systemctl restart refractory
sleep 2

echo "=================================================================="
echo " Verifying live server health & formula count:"
curl -s http://127.0.0.1:8000/health && echo ""
FORMULA_COUNT=$(curl -s http://127.0.0.1:8000/api/v1/core/formulas | python3 -c "import sys, json; d=json.load(sys.stdin); print(len(d))" 2>/dev/null || echo "unknown")
echo " Active Formulas on Server: ${FORMULA_COUNT} (expected: 167)"
echo "=================================================================="
