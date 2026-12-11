#!/usr/bin/env bash
# Установщик MCP-адаптера совместимости для Quasar Bridge 0.8.x + ha-mcp 9.x.
# Запускать из корня репозитория: bash install.sh
#
#   bash install.sh                     спросить Secret URL, порт и адрес
#   bash install.sh <SECRET_URL>        установить, спросив только порт и адрес
#   bash install.sh --set-url <URL>     сменить только Secret URL
#
# Порт и адрес прослушивания спрашиваются только в интерактивном терминале.
# При повторной установке подставляются значения из ~/.mcp-proxy.env.
#   bash install.sh --show              текущий адрес (маскированно) и статус
#   bash install.sh --version           версии, sha256, статус службы
#   bash install.sh --uninstall         остановить и удалить службу
#   bash install.sh --help              справка
#
# Секрет живёт в ~/.mcp-proxy.env (права 600) и в репозиторий не попадает.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$SCRIPT_DIR/src/mcp_proxy.py"
UNIT_TEMPLATE="$SCRIPT_DIR/systemd/mcp-proxy.service"

DIR="$HOME/mcp-proxy"
ENVFILE="$HOME/.mcp-proxy.env"
UNIT=/etc/systemd/system/mcp-proxy.service
SERVICE=mcp-proxy.service
PORT="${MCP_PROXY_PORT:-}"
BIND="${MCP_PROXY_BIND:-}"
USER_NAME="$(id -un)"

# При повторной установке берём значения из текущего env, чтобы обновление
# не сбрасывало нестандартный порт или адрес на значения по умолчанию.
if [ -f "$ENVFILE" ]; then
  [ -n "$PORT" ] || PORT="$(sed -n 's/^MCP_PROXY_PORT=//p' "$ENVFILE" | head -n1)"
  [ -n "$BIND" ] || BIND="$(sed -n 's/^MCP_PROXY_BIND=//p' "$ENVFILE" | head -n1)"
fi
[ -n "$PORT" ] || PORT=8899
[ -n "$BIND" ] || BIND=0.0.0.0

adapter_version() {
  sed -n 's/^ADAPTER_VERSION = "\(.*\)"/\1/p' "$SOURCE" 2>/dev/null | head -n1
}

if [ "${1:-}" = "--version" ] || [ "${1:-}" = "-V" ]; then
  echo "install.sh: $(cat "$SCRIPT_DIR/VERSION" 2>/dev/null || echo '?')"
  if [ -f "$DIR/mcp_proxy.py" ]; then
    echo "установленный адаптер: $(sed -n 's/^ADAPTER_VERSION = "\(.*\)"/\1/p' "$DIR/mcp_proxy.py" | head -n1)"
    echo "файл:   $DIR/mcp_proxy.py"
    echo "sha256: $(sha256sum "$DIR/mcp_proxy.py" | cut -c1-16)…"
  else
    echo "адаптер не установлен ($DIR/mcp_proxy.py отсутствует)"
  fi
  echo "служба: $(systemctl is-active "$SERVICE" 2>/dev/null || echo 'не запущена')"
  exit 0
fi

if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<HELPEOF
Установщик MCP-адаптера для Quasar Bridge 0.8.x + ha-mcp 9.x
Версия адаптера: $(adapter_version)

  bash install.sh <SECRET_URL>   установить или переустановить адаптер
  bash install.sh                спросить Secret URL и установить
  bash install.sh --set-url <SECRET_URL>
                                 сменить только Secret URL (без переустановки)
  bash install.sh --show         текущий адрес (маскированно) и статус службы
  bash install.sh --version      версии, sha256 адаптера, статус службы
  bash install.sh --uninstall    остановить и удалить службу
  bash install.sh --help         эта справка

Порт и адрес прослушивания скрипт спрашивает в интерактивном терминале
(Enter — подставить текущее значение или значение по умолчанию 8899/0.0.0.0).
Задать без вопросов можно переменными окружения:
  MCP_PROXY_PORT=9000 MCP_PROXY_BIND=127.0.0.1 bash install.sh <SECRET_URL>

Файлы:
  ~/mcp-proxy/mcp_proxy.py   адаптер (python3, без зависимостей)
  ~/mcp-proxy/mcp.log        журнал обменов, ротация на 5 МБ
  ~/.mcp-proxy.env           секрет, права 600
  /etc/systemd/system/mcp-proxy.service

Где взять Secret URL: Home Assistant → Настройки → Устройства и службы →
«HA-MCP» → HA-MCP Server → Configure. Там же «Regenerate connect secrets now»
выпускает новые секреты; «Network access → this machine only» закрывает
прямой порт 9584.
HELPEOF
  exit 0
fi

if [ "${1:-}" = "--show" ]; then
  echo "Служба: $(systemctl is-active "$SERVICE" 2>/dev/null || echo 'не запущена')"
  if [ -f "$ENVFILE" ]; then
    echo "Файл:   $ENVFILE"
    sed -E 's/(mcp_|private_)(.{6}).*/\1\2…/' "$ENVFILE"
  else
    echo "Файл $ENVFILE не найден — адаптер не установлен"
  fi
  exit 0
fi

check_tools() {
  # Адрес для проверки вычисляем внутри: BIND может измениться после вопроса
  # установщика. Если адаптер привязан не к 0.0.0.0, 127.0.0.1 недоступен.
  local host="127.0.0.1"
  case "${BIND:-}" in
    0.0.0.0|"") ;;
    *) host="$BIND" ;;
  esac
  RESP="$(curl -sS -m 20 -X POST "http://$host:$PORT/" \
    -H 'Content-Type: application/json' \
    -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' 2>/dev/null || true)"
  printf '%s' "$RESP" | grep -q '"tools"'
}

if [ "${1:-}" = "--set-url" ]; then
  NEW_URL="${2:-}"
  if [ -z "$NEW_URL" ]; then
    printf 'Новый Secret URL: '
    read -r NEW_URL
  fi
  case "$NEW_URL" in
    http://*|https://*) ;;
    *) echo "Ошибка: URL должен начинаться с http:// или https://" >&2; exit 1 ;;
  esac
  if [ ! -f "$ENVFILE" ]; then
    echo "Ошибка: $ENVFILE не найден. Сначала выполните: bash install.sh <URL>" >&2
    exit 1
  fi
  cp "$ENVFILE" "$ENVFILE.bak-$(date +%Y%m%d-%H%M%S)"
  KEEP_CONFIG="$(grep -E '^(MCP_PROXY_PORT|MCP_PROXY_BIND|MCP_PROXY_LOG|MCP_PROXY_TIMEOUT|MCP_PROXY_MAX_BODY)=' "$ENVFILE" || true)"
  umask 077
  {
    echo "MCP_UPSTREAM=$NEW_URL"
    if [ -n "$KEEP_CONFIG" ]; then echo "$KEEP_CONFIG"; fi
  } > "$ENVFILE"
  chmod 600 "$ENVFILE"
  umask 022
  sudo systemctl restart "$SERVICE"
  sleep 2
  echo "Служба: $(systemctl is-active "$SERVICE")"
  if check_tools; then
    echo "Проверка: адаптер отвечает, список инструментов получен"
  else
    echo "ВНИМАНИЕ: tools/list не вернул список инструментов."
    echo "Ответ (первые 200 символов): $(printf '%s' "${RESP:-}" | head -c 200)"
    echo "Вероятно, MCP_UPSTREAM неверный или секрет перевыпущен."
    echo "Вернуть прежний URL:"
    echo "  cp $(ls -t "$ENVFILE".bak-* 2>/dev/null | head -n1) $ENVFILE"
    echo "  sudo systemctl restart $SERVICE"
    exit 1
  fi
  echo "Резервная копия прежнего env: $(ls -t "$ENVFILE".bak-* 2>/dev/null | head -n1)"
  exit 0
fi

if [ "${1:-}" = "--uninstall" ]; then
  sudo systemctl disable --now "$SERVICE" 2>/dev/null || true
  sudo rm -f "$UNIT"
  sudo systemctl daemon-reload
  echo "Служба удалена. Файлы остались: $DIR и $ENVFILE"
  exit 0
fi

UPSTREAM="${1:-${MCP_UPSTREAM:-}}"
if [ -z "$UPSTREAM" ]; then
  printf 'Secret URL ha-mcp (http://127.0.0.1:8123/api/webhook/mcp_...): '
  read -r UPSTREAM
fi
case "$UPSTREAM" in
  http://*|https://*) ;;
  *) echo "Ошибка: URL должен начинаться с http:// или https://" >&2; exit 1 ;;
esac

if [ -t 0 ]; then
  printf 'Порт адаптера [%s]: ' "$PORT"
  read -r ANSWER
  if [ -n "${ANSWER:-}" ]; then PORT="$ANSWER"; fi
  printf 'Адрес прослушивания [%s] (0.0.0.0 — вся локальная сеть, 127.0.0.1 — только этот хост): ' "$BIND"
  read -r ANSWER
  if [ -n "${ANSWER:-}" ]; then BIND="$ANSWER"; fi
fi
case "$PORT" in
  ''|*[!0-9]*) echo "Ошибка: порт должен быть числом, получено '$PORT'" >&2; exit 1 ;;
esac

command -v python3 >/dev/null 2>&1 || { echo "Ошибка: python3 не найден" >&2; exit 1; }
[ -f "$SOURCE" ] || { echo "Ошибка: не найден $SOURCE. Запускайте скрипт из корня репозитория." >&2; exit 1; }
[ -f "$UNIT_TEMPLATE" ] || { echo "Ошибка: не найден $UNIT_TEMPLATE" >&2; exit 1; }
PYTHON="$(command -v python3)"

mkdir -p "$DIR"
install -m 0644 "$SOURCE" "$DIR/mcp_proxy.py"

umask 077
{
  echo "MCP_UPSTREAM=$UPSTREAM"
  echo "MCP_PROXY_BIND=$BIND"
  echo "MCP_PROXY_PORT=$PORT"
} > "$ENVFILE"
chmod 600 "$ENVFILE"
umask 022

sed -e "s|__USER__|$USER_NAME|g" \
    -e "s|__ENVFILE__|$ENVFILE|g" \
    -e "s|__EXEC__|$PYTHON $DIR/mcp_proxy.py|g" \
    "$UNIT_TEMPLATE" | sudo tee "$UNIT" >/dev/null

sudo systemctl daemon-reload
sudo systemctl enable --now "$SERVICE" >/dev/null
sleep 2

echo "--- служба: $(systemctl is-active "$SERVICE") / $(systemctl is-enabled "$SERVICE")"
if check_tools; then
  echo "--- локальная проверка: список инструментов получен"
else
  echo "--- ВНИМАНИЕ: tools/list не вернул инструменты"
  echo "--- ответ: $(printf '%s' "${RESP:-}" | head -c 200)"
  echo "--- смотрите: journalctl -u $SERVICE -n 30"
fi

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
cat <<INFOEOF

Готово. Дальше на колонке (SSH, порт 2222):
  cd /data/opt/quasar-bridge
  cp runtime.env runtime.env.bak-\$(date +%Y%m%d-%H%M%S)
  sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://$IP:$PORT/"|' runtime.env
  sh app/control.sh restart
  ./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'

Журнал адаптера: $DIR/mcp.log
Удалить службу:  bash install.sh --uninstall
INFOEOF
