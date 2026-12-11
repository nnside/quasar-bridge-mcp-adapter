# Обновление

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Удаление](UNINSTALL.md) · [Отказ от прокси](DROP-PROXY.md) · [Неполадки](TROUBLESHOOTING.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

## Адаптера

```sh
cd quasar-bridge-mcp-adapter
git pull
bash install.sh "$(sed -n 's/^MCP_UPSTREAM=//p' ~/.mcp-proxy.env)"
bash install.sh --version
```

URL подставляется из текущего env, секрет вводить не нужно. Порт и адрес
прослушивания установщик тоже подставит из `~/.mcp-proxy.env` — просто нажмите
Enter на обоих вопросах, и настройки останутся прежними.

`--version` покажет версию установщика, версию установленного адаптера,
`sha256` и статус службы — они должны совпасть.

Если файл новее времени старта службы, перезапустите:

```sh
sudo systemctl restart mcp-proxy
systemctl show mcp-proxy -p ActiveEnterTimestamp
ls -l --time-style=+%F\ %T ~/mcp-proxy/mcp_proxy.py
```

## Secret URL

Перевыпуск: **Настройки → Устройства и службы → «HA-MCP» → HA-MCP Server →
Configure**, опция **Regenerate connect secrets now** → Submit. Старый URL
перестаёт работать сразу.

```sh
bash install.sh --set-url http://127.0.0.1:8123/api/webhook/mcp_НОВЫЙ
```

Команда делает бэкап env, перезапускает службу, проверяет, что `tools/list`
вернул инструменты, и печатает путь к резервной копии. При неудаче выходит
с кодом 1 и показывает команды возврата.

Колонку трогать не нужно.

## Смена порта или адреса прослушивания

Порт и адрес живут в `~/.mcp-proxy.env`. Меняются либо повторной установкой
(значения спросят, Enter оставляет текущее), либо правкой файла:

```sh
nano ~/.mcp-proxy.env      # MCP_PROXY_PORT=..., MCP_PROXY_BIND=...
chmod 600 ~/.mcp-proxy.env
sudo systemctl restart mcp-proxy
bash install.sh --version
grep 'proxy start' ~/mcp-proxy/mcp.log | tail -n 1   # видно listen=адрес:порт
```

**После смены порта обновите адрес на колонке** — в `runtime.env` он прописан
явно:

```sh
cd /data/opt/quasar-bridge
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://IP_ХОСТА:НОВЫЙ_ПОРТ/"|' runtime.env
sh app/control.sh restart
```

## Закрыть прямой порт 9584

В том же Configure: **Network access** → `this machine only (127.0.0.1)`.
Прямой путь `/private_...` перестанет быть доступен из локальной сети, вебхук
продолжит работать.

```sh
curl -sS -m 5 -o /dev/null -w 'LAN 9584 -> HTTP=%{http_code}\n' http://IP_ХОСТА:9584/
```

Ожидается `HTTP=000`.

## Quasar Bridge

Перед обновлением:

```sh
cd /data/opt/quasar-bridge
cp runtime.env runtime.env.pre-update-$(date +%Y%m%d)
cp config.json config.json.pre-update-$(date +%Y%m%d)
cat app/VERSION
```

Обновление (с компьютера):

```sh
curl -fsSL -o /tmp/install-quasar-bridge.sh https://github.com/skrashevich/quasar-bridge/releases/latest/download/install.sh
sh /tmp/install-quasar-bridge.sh root@IP_КОЛОНКИ -p 2222
```

На вопрос об изменении настроек — **Enter** (нет): `runtime.env` с адресом
адаптера и `config.json` останутся как есть.

Проверка:

```sh
cd /data/opt/quasar-bridge
sh app/control.sh status
set -a; . ./runtime.env; set +a
echo "$QUASAR_HOME_MCP_URL"
./app/bin/quasar-bridge -config config.json -check-backends
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
./app/bin/quasar-bridge -config config.json -query 'Выключи свет в гостиной'
```

Адаптер от версии Bridge не зависит и обновлять его не требуется.

## Если после обновления сломалось

```sh
cd /data/opt/quasar-bridge
cp runtime.env.pre-update-* runtime.env
cp config.json.pre-update-* config.json
sh app/control.sh restart
```

И журнал адаптера — там видно, какие инструменты вызывает новая версия:

```sh
tail -n 40 ~/mcp-proxy/mcp.log
```
