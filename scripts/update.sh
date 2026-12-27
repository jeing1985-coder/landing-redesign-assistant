#!/usr/bin/env bash
# Автоматическое обновление landing-redesign-assistant по release-version.txt.

set -euo pipefail

# Cron обычно запускает задачи с урезанным PATH.
if [[ -z "${PATH:-}" ]]; then
  export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
else
  export PATH="${PATH}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
fi

PROJECT_DIR="${PROJECT_DIR:-/opt/landing-redesign-assistant}"
COMPOSE_FILE="${PROJECT_DIR}/docker-compose.prod.yml"
COMPOSE_PROJECT="landing-redesign-assistant"
STATE_FILE="${PROJECT_DIR}/.installed-version"
LOCK_FILE="${PROJECT_DIR}/update.lock"
LOG_DIR="${PROJECT_DIR}/logs"
LOG_FILE="${LOG_DIR}/update.log"
RELEASE_URL="${RELEASE_URL:-https://raw.githubusercontent.com/jeing1985-coder/landing-redesign-assistant/main/release-version.txt}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:3010/api/health}"
BACKEND_CONTAINER="${BACKEND_CONTAINER:-landing-redesign-backend}"
VERSION_REGEX='^[0-9]+\.[0-9]+\.[0-9]+$'
DEFAULT_VERSION="0.1.0"
MAX_LOG_LINES="${MAX_LOG_LINES:-400}"
HEALTH_ATTEMPTS="${HEALTH_ATTEMPTS:-30}"
HEALTH_DELAY_SECONDS="${HEALTH_DELAY_SECONDS:-2}"

mkdir -p "${LOG_DIR}"

log() {
  local message="$1"
  printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "${message}" | tee -a "${LOG_FILE}"
}

rotate_log() {
  if [[ -f "${LOG_FILE}" ]]; then
    local lines
    lines="$(wc -l < "${LOG_FILE}" | tr -d ' ')"
    if [[ "${lines}" =~ ^[0-9]+$ ]] && (( lines > MAX_LOG_LINES )); then
      tail -n "${MAX_LOG_LINES}" "${LOG_FILE}" > "${LOG_FILE}.tmp"
      mv "${LOG_FILE}.tmp" "${LOG_FILE}"
    fi
  fi
}

require_command() {
  local command_name="$1"
  if ! command -v "${command_name}" >/dev/null 2>&1; then
    log "Не найдена обязательная команда: ${command_name}."
    exit 1
  fi
}

compose() {
  APP_VERSION="${APP_VERSION}" docker compose \
    -p "${COMPOSE_PROJECT}" \
    -f "${COMPOSE_FILE}" \
    "$@"
}

read_installed_version() {
  local version="${DEFAULT_VERSION}"
  if [[ -f "${STATE_FILE}" ]]; then
    version="$(tr -d '[:space:]' < "${STATE_FILE}")"
  fi
  printf '%s' "${version}"
}

fetch_release_version() {
  local raw
  raw="$(curl -fsSL --max-time 20 "${RELEASE_URL}")" || return 1
  raw="${raw//$'\r'/}"
  raw="${raw%%$'\n'*}"
  printf '%s' "${raw}" | tr -d '[:space:]'
}

wait_for_health() {
  local attempt status body
  for attempt in $(seq 1 "${HEALTH_ATTEMPTS}"); do
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${BACKEND_CONTAINER}" 2>/dev/null || true)"
    if [[ "${status}" == "healthy" ]]; then
      body="$(curl -fsS --max-time 5 "${HEALTH_URL}" || true)"
      if [[ "${body}" == *'"status":"ok"'* || "${body}" == *'"status": "ok"'* ]]; then
        return 0
      fi
    fi
    sleep "${HEALTH_DELAY_SECONDS}"
  done
  return 1
}

deploy_version() {
  local version="$1"
  export APP_VERSION="${version}"
  if ! compose pull; then
    log "Не удалось скачать образы версии ${version}."
    return 1
  fi
  if ! compose up -d --remove-orphans; then
    log "Не удалось запустить контейнеры версии ${version}."
    return 1
  fi
}

rollback_version() {
  local version="$1"
  log "Обновление не удалось. Восстанавливаю версию ${version}."
  export APP_VERSION="${version}"
  if ! compose up -d --remove-orphans; then
    log "Не удалось запустить предыдущую версию ${version}."
    return 1
  fi
  if wait_for_health; then
    log "Предыдущая версия ${version} снова работает."
    return 0
  fi
  log "Не удалось восстановить предыдущую версию ${version}."
  return 1
}

require_command curl
require_command docker
require_command flock
require_command tee

exec 9>"${LOCK_FILE}"
if ! flock -n 9; then
  log "Обновление уже выполняется, повторный запуск пропущен."
  exit 0
fi

rotate_log

if [[ ! -d "${PROJECT_DIR}" ]]; then
  log "Каталог проекта ${PROJECT_DIR} не найден."
  exit 1
fi

cd "${PROJECT_DIR}"

if [[ ! -f "${COMPOSE_FILE}" ]]; then
  log "Файл ${COMPOSE_FILE} не найден."
  exit 1
fi

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  log "Серверный файл .env не найден. Обновление остановлено."
  exit 1
fi

installed_version="$(read_installed_version)"
if [[ ! "${installed_version}" =~ ${VERSION_REGEX} ]]; then
  log "Установленная версия имеет неверный формат."
  exit 1
fi

if ! remote_version="$(fetch_release_version)"; then
  log "Не удалось получить release-version.txt из GitHub."
  exit 1
fi

if [[ ! "${remote_version}" =~ ${VERSION_REGEX} ]]; then
  log "Файл release-version.txt содержит неверный номер версии."
  exit 1
fi

if [[ "${remote_version}" == "${installed_version}" ]]; then
  log "Новой версии нет. Установлена ${installed_version}."
  exit 0
fi

log "Найдена новая версия ${remote_version}. Текущая версия ${installed_version}."

if ! deploy_version "${remote_version}"; then
  rollback_version "${installed_version}" || true
  exit 1
fi

if wait_for_health; then
  printf '%s\n' "${remote_version}" > "${STATE_FILE}"
  log "Обновление до версии ${remote_version} завершено успешно."
  exit 0
fi

rollback_version "${installed_version}" || true
exit 1
