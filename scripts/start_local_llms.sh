#!/usr/bin/env bash
# Start three Ollama instances, each serving a different model on its own port.
#
# Usage:
#   ./scripts/start_local_llms.sh          # start all three
#   ./scripts/start_local_llms.sh --stop   # kill all three
#
# Ports / models (override via env vars):
#   OLLAMA_PORT_1=11434  OLLAMA_MODEL_1=llama3.2
#   OLLAMA_PORT_2=11435  OLLAMA_MODEL_2=mistral
#   OLLAMA_PORT_3=11436  OLLAMA_MODEL_3=qwen2.5

set -euo pipefail

# Intent Analyzer
OLLAMA_PORT_1="${OLLAMA_PORT_1:-11434}"
OLLAMA_MODEL_1="${OLLAMA_MODEL_1:-llama3.2:1b}"

# SQL Engine
OLLAMA_PORT_2="${OLLAMA_PORT_2:-11435}"
OLLAMA_MODEL_2="${OLLAMA_MODEL_2:-sqlcoder:7b}"

# Skeleton Generator
OLLAMA_PORT_3="${OLLAMA_PORT_3:-11436}"
OLLAMA_MODEL_3="${OLLAMA_MODEL_3:-phi3.5}"

PID_DIR="/tmp/ollama_pids"
LOG_DIR="/tmp/ollama_logs"

# Warmup behavior (loads model into memory after server starts)
OLLAMA_WARMUP="${OLLAMA_WARMUP:-1}"
OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE:-30m}"
OLLAMA_WARMUP_TIMEOUT="${OLLAMA_WARMUP_TIMEOUT:-180}"

# ── Helpers ──────────────────────────────────────────────────────────────────

log() { echo "[$(date '+%H:%M:%S')] $*"; }

check_ollama() {
    if ! command -v ollama &>/dev/null; then
        echo "Error: ollama is not installed or not in PATH."
        echo "Install it from https://ollama.com"
        exit 1
    fi
}

port_in_use() {
    local port="$1"
    ss -ltn 2>/dev/null | grep -q ":${port} " || \
    lsof -iTCP:"${port}" -sTCP:LISTEN &>/dev/null 2>&1
}

wait_for_port() {
    local port="$1"
    local model="$2"
    local retries=30
    local i=0
    while ! curl -sf "http://localhost:${port}/api/tags" &>/dev/null; do
        if (( i++ >= retries )); then
            log "ERROR: ollama on port ${port} did not become ready in time."
            return 1
        fi
        sleep 1
    done
    log "Port ${port} is ready."
}

check_model_present() {
    local port="$1"
    local model="$2"
    local present
    present=$(OLLAMA_HOST="http://localhost:${port}" ollama list 2>/dev/null | awk 'NR>1 {print $1}' || true)
    if echo "$present" | grep -q "^${model}"; then
        log "Model '${model}' already present on port ${port}."
        return 0
    else
        log "Model '${model}' is not present on port ${port}."
        log "Skipping auto-pull. Run this once manually if needed:"
        log "  OLLAMA_HOST=http://localhost:${port} ollama run ${model}"
        return 1
    fi
}

warmup_model() {
    local port="$1"
    local model="$2"

    if [[ "$OLLAMA_WARMUP" != "1" ]]; then
        return 0
    fi

    log "Warming model '${model}' on port ${port} (keep_alive=${OLLAMA_KEEP_ALIVE}, timeout=${OLLAMA_WARMUP_TIMEOUT}s) …"
    if curl -sf "http://localhost:${port}/api/generate" \
        --max-time "${OLLAMA_WARMUP_TIMEOUT}" \
        -H 'Content-Type: application/json' \
        -d "{\"model\":\"${model}\",\"prompt\":\"ping\",\"stream\":false,\"keep_alive\":\"${OLLAMA_KEEP_ALIVE}\"}" \
        >/dev/null; then
        log "Model '${model}' warmed and loaded on port ${port}."
        return 0
    fi

    log "WARNING: warmup failed for '${model}' on port ${port}."
    return 1
}

start_instance() {
    local port="$1"
    local model="$2"
    local pid_file="${PID_DIR}/ollama_${port}.pid"
    local log_file="${LOG_DIR}/ollama_${port}.log"

    if [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
        log "Instance on port ${port} already running (pid $(cat "$pid_file"))."
        if check_model_present "$port" "$model"; then
            log "Instance on port ${port} ready with model '${model}'."
            return 0
        fi
        log "Instance on port ${port} is running, but model '${model}' is missing."
        return 1
    fi

    if port_in_use "$port"; then
        if curl -sf "http://localhost:${port}/api/tags" &>/dev/null; then
            log "Port ${port} is in use by an existing Ollama server."
            if check_model_present "$port" "$model"; then
                log "Existing server on port ${port} is ready with model '${model}'."
                return 0
            fi
            log "Existing server on port ${port} is running, but model '${model}' is missing."
            return 1
        fi

        log "WARNING: port ${port} is already in use by a non-Ollama process."
        return 1
    fi

    log "Starting ollama on port ${port} (model: ${model}) …"
    OLLAMA_HOST="0.0.0.0:${port}" ollama serve >> "$log_file" 2>&1 &
    local pid=$!
    echo "$pid" > "$pid_file"
    log "  PID ${pid} — logs: ${log_file}"

    wait_for_port "$port" "$model"
    if check_model_present "$port" "$model"; then
        log "Instance on port ${port} ready with model '${model}'."
        return 0
    fi

    log "Instance on port ${port} is running, but model '${model}' is missing."
    return 1
}

stop_all() {
    log "Stopping all managed Ollama instances …"
    for pid_file in "${PID_DIR}"/ollama_*.pid; do
        [[ -f "$pid_file" ]] || continue
        local pid
        pid=$(cat "$pid_file")
        local port
        port=$(basename "$pid_file" .pid | sed 's/ollama_//')
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid"
            log "  Stopped port ${port} (pid ${pid})."
        else
            log "  Port ${port} (pid ${pid}) was not running."
        fi
        rm -f "$pid_file"
    done
    log "Done."
}

# ── Main ─────────────────────────────────────────────────────────────────────

check_ollama
mkdir -p "$PID_DIR" "$LOG_DIR"

if [[ "${1:-}" == "--stop" ]]; then
    stop_all
    exit 0
fi

# Trap Ctrl-C / SIGTERM to cleanly stop all instances
trap 'echo; log "Interrupted — stopping all instances …"; stop_all; exit 0' INT TERM

log "Starting 3 Ollama instances:"
log "  1. port=${OLLAMA_PORT_1}  model=${OLLAMA_MODEL_1}"
log "  2. port=${OLLAMA_PORT_2}  model=${OLLAMA_MODEL_2}"
log "  3. port=${OLLAMA_PORT_3}  model=${OLLAMA_MODEL_3}"
echo

missing_models=0
warmup_failures=0

if start_instance "$OLLAMA_PORT_1" "$OLLAMA_MODEL_1"; then
    warmup_model "$OLLAMA_PORT_1" "$OLLAMA_MODEL_1" || warmup_failures=$((warmup_failures + 1))
else
    missing_models=$((missing_models + 1))
fi

if start_instance "$OLLAMA_PORT_2" "$OLLAMA_MODEL_2"; then
    warmup_model "$OLLAMA_PORT_2" "$OLLAMA_MODEL_2" || warmup_failures=$((warmup_failures + 1))
else
    missing_models=$((missing_models + 1))
fi

if start_instance "$OLLAMA_PORT_3" "$OLLAMA_MODEL_3"; then
    warmup_model "$OLLAMA_PORT_3" "$OLLAMA_MODEL_3" || warmup_failures=$((warmup_failures + 1))
else
    missing_models=$((missing_models + 1))
fi

echo
log "Startup completed. PID files in ${PID_DIR}/"
log "Logs in ${LOG_DIR}/"

if (( missing_models > 0 )); then
    echo
    log "WARNING: ${missing_models} configured model(s) are missing."
    log "Run 'ollama run <model>' once (with OLLAMA_HOST set to the target port) to install each missing model."
fi

if (( warmup_failures > 0 )); then
    echo
    log "WARNING: ${warmup_failures} model warmup request(s) failed."
    log "This can happen if GPU/CPU memory is constrained."
fi

if [[ "$OLLAMA_WARMUP" == "1" ]]; then
    echo
    log "Warmup enabled: models are requested to stay loaded for ${OLLAMA_KEEP_ALIVE}."
    log "Use 'OLLAMA_WARMUP=0 ./scripts/start_local_llms.sh' to skip model loading."
fi
echo
log "To stop:  ./scripts/start_local_llms.sh --stop"
log "To use one in .env:"
log "  LLM_BACKEND=local"
log "  LOCAL_LLM_HOST=localhost"
log "  LOCAL_LLM_PORT=${OLLAMA_PORT_1}   # or ${OLLAMA_PORT_2} / ${OLLAMA_PORT_3}"
log "  LOCAL_LLM_MODEL=${OLLAMA_MODEL_1}  # or ${OLLAMA_MODEL_2} / ${OLLAMA_MODEL_3}"
