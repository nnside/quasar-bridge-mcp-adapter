# Установка

> [← Оглавление](README.md) · [Обновление](UPDATE.md) · [Удаление](UNINSTALL.md) · [Отказ от прокси](DROP-PROXY.md) · [Неполадки](TROUBLESHOOTING.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

## 0. Предпосылки

- Home Assistant 2026.12+ с ha-mcp 9.x (in-process сервер, Secret URL).
- Quasar Bridge 0.8.x на колонке, root и SSH.
- Хост с `python3` (3.9+), `systemd`, `curl`, постоянно включённый.
- Колонка и хост в одной сети.

Проверка на хосте:

```sh
python3 -V
curl -sS -o /dev/null -w 'HA local HTTP=%{http_code}\n' http://127.0.0.1:8123/
ss -ltn | grep -E ':8123|:8899' || echo "8899 свободен"
```

Ожидается Python 3.x, `HTTP=200`, свободный порт 8899.

## 1. Установка службы

```sh
git clone https://github.com/nnside/quasar-bridge-mcp-adapter.git
cd quasar-bridge-mcp-adapter
bash install.sh
```

На запрос вставьте Secret URL целиком:

```
http://127.0.0.1:8123/api/webhook/mcp_ВАШ_СЕКРЕТ
```

Затем скрипт спросит две вещи — Enter подставляет значение в скобках:

```
Порт адаптера [8899]:
Адрес прослушивания [0.0.0.0] (0.0.0.0 — вся локальная сеть, 127.0.0.1 — только этот хост):
```

- **порт** меняйте, только если 8899 занят;
- **адрес** оставьте `0.0.0.0`, если колонка обращается к адаптеру по сети.
  Поставьте `127.0.0.1`, если адаптер нужен только этому хосту (тогда
  колонка его не увидит — подходит лишь для отладки через SSH-туннель).

Передать оба значения без вопросов:

```sh
MCP_PROXY_PORT=9000 MCP_PROXY_BIND=127.0.0.1 bash install.sh "http://127.0.0.1:8123/api/webhook/mcp_ВАШ_СЕКРЕТ"
```

Скрипт создаст:

```
~/mcp-proxy/mcp_proxy.py      адаптер
~/mcp-proxy/mcp.log           журнал обменов
~/.mcp-proxy.env              секрет, права 600
/etc/systemd/system/mcp-proxy.service
```

Ожидаемый вывод: `служба: active / enabled` и `локальная проверка: список
инструментов получен`. Если вместо этого `ВНИМАНИЕ: tools/list не вернул
инструменты` — Secret URL указан неверно.

## 2. Проверка с колонки

`curl` на колонке нет, используйте `wget`:

```sh
BODY='{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"ha_get_entity_exposure","arguments":{"entity_id":"cover.bedroom_curtain"}}}'
wget -q -T 20 -O /tmp/pc.raw --header='Content-Type: application/json' --post-data="$BODY" http://IP_ХОСТА:8899/
echo "exit: $?  размер: $(wc -c < /tmp/pc.raw)"
head -c 200 /tmp/pc.raw
```

Нужно: `exit: 0`, размер больше нуля, в ответе есть `"exposed_to"`.
Если пусто — проблема в сети между колонкой и хостом, адаптер не трогайте.
Если вы меняли порт, замените `8899` в адресе на свой.

## 3. Переключение колонки

```sh
cd /data/opt/quasar-bridge
cp runtime.env runtime.env.bak-$(date +%Y%m%d-%H%M%S)
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://IP_ХОСТА:8899/"|' runtime.env
grep -n QUASAR_HOME_MCP_URL runtime.env
sh app/control.sh restart
sleep 3
sh app/control.sh status
```

В `runtime.env` теперь адрес адаптера, а не секрет: дальнейшие смены токена
колонку не затрагивают.

## 4. Приёмка

```sh
cd /data/opt/quasar-bridge
set -a; . ./runtime.env; set +a
./app/bin/quasar-bridge -config config.json -check-backends
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
./app/bin/quasar-bridge -config config.json -query 'Выключи свет в гостиной'
```

| Проверка | Ожидание |
|---|---|
| `-check-backends` | `LLM: ok; Home Assistant: N entities` |
| `-query` про штору | `home_inventory` с `exposed_entities` больше 0 |
| `-query` про свет | `Готово: …`, состояние меняется |
| голосом | «Алиса, открой штору в спальне» — срабатывает |

**Внимание:** `-query` реально выполняет команды. Для проверки выбирайте
безопасное действие (штора, лампа), а не замок.

## 5. Не работает?

См. [TROUBLESHOOTING.md](TROUBLESHOOTING.md). Откат на прямой адрес:

```sh
cd /data/opt/quasar-bridge
cp "$(ls -t runtime.env.bak-* | head -n1)" runtime.env
sh app/control.sh restart
```
