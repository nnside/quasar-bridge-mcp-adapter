# quasar-bridge-mcp-adapter

[![CI](https://github.com/nnside/quasar-bridge-mcp-adapter/actions/workflows/ci.yml/badge.svg)](https://github.com/nnside/quasar-bridge-mcp-adapter/actions/workflows/ci.yml)
![version](https://img.shields.io/badge/version-1.2.0-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![python](https://img.shields.io/badge/python-3.9%2B-yellow)

Небольшой HTTP-адаптер, который возвращает управление умным домом через
**Quasar Bridge 0.8.x** при работе с **ha-mcp 9.x**.

Голосовая команда «Алиса, открой штору в спальне» снова работает.

## С чего начать

| Если вы… | Откройте |
|---|---|
| ставите впервые | [docs/INSTALL.md](docs/INSTALL.md) |
| не понимаете терминов | [docs/GLOSSARY.md](docs/GLOSSARY.md) |
| получили `exposed_entities: 0` | [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) |
| хотите знать, почему сломалось | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| обновляетесь или меняете токен | [docs/UPDATE.md](docs/UPDATE.md) |
| убираете адаптер | [docs/UNINSTALL.md](docs/UNINSTALL.md) |
| ждёте фикс в Bridge | [docs/DROP-PROXY.md](docs/DROP-PROXY.md) |
| хотите помочь | [CONTRIBUTING.md](CONTRIBUTING.md) |

**Полное оглавление документации — [docs/README.md](docs/README.md).**
Частые вопросы — [docs/FAQ.md](docs/FAQ.md).

## Содержание

- [Проблема](#проблема)
- [Как это работает](#как-это-работает)
- [Требования](#требования)
- [Установка](#установка)
- [Управление](#управление)
- [Конфигурация](#конфигурация)
- [Безопасность](#безопасность)
- [Совместимость](#совместимость)
- [Структура проекта](#структура-проекта)
- [Разработка](#разработка)
- [Устранение неполадок](#устранение-неполадок)
- [About this repository](#about-this-repository)
- [Лицензия](#лицензия)

## Проблема

Quasar Bridge строит инвентарь устройств из ответа MCP-инструмента
`ha_get_entity_exposure` и читает разрешение Assist из поля
`exposed_to.conversation` на верхнем уровне документа.

ha-mcp 9.x отдаёт это разрешение иначе:

| Вызов | Формат ha-mcp 9.x |
|---|---|
| массовый (`{}`) | `{"light.x": {"conversation": true}}` — без обёрток |
| одиночный (`{"entity_id": "..."}`) | `entity_entry.options.conversation.should_expose` |

Разбор в Bridge (`internal/home/exposure.go`) при отсутствии ожидаемых полей
возвращает «не разрешено» **без ошибки в журнале** — fail-closed. Результат:

```json
{"level":"INFO","msg":"home_inventory","exposed_entities":0,"metadata_ms":14}
{"Route":"home","Answer":"Не нашлось подходящих устройств, разрешённых для голосового помощника в Home Assistant."}
```

При этом ручной `curl` к тому же MCP-серверу показывает все сущности
с `conversation: true`, `tools/list` содержит все нужные инструменты,
а `-check-backends` рапортует `Home Assistant: N entities`.

Симптом обманчив: выглядит как переименование инструмента
(`ha_get_entity_exposure` → `ha_get_entity`), но старое имя работает как шим.
Настоящая причина — схема payload'а.

> **Все сущности, зоны и домены в примерах вымышлены** (`cover.bedroom_curtain`,
> `light.living_room`, `ha.example.com`). Это сделано намеренно: реальные
> идентификаторы устройств и адреса Home Assistant в публичном репозитории
> не нужны.

## Как это работает

```
Яндекс Станция (Bridge 0.8.x)
        │  MCP JSON-RPC (POST, JSON или SSE)
        ▼
mcp_proxy.py  :8899        ← адаптер: добавляет exposed_to.conversation
        │
        ▼
Home Assistant webhook /api/webhook/mcp_...
        │
        ▼
ha-mcp 9.x (in-process сервер)
```

Адаптер не меняет смысл данных. Он делает две вещи:

1. в массовом ответе оборачивает `{"conversation": true}` в
   `{"exposed_to": {"conversation": true}}`;
2. в одиночном ответе поднимает `should_expose` в `exposed_to` — и на верхний
   уровень документа, и внутрь `entity_entry`.

Дополнительно снимается служебный массив `warnings` (сообщение о «stale tool
list»), чтобы он не попадал в ответ Bridge.

Имя инструмента `ha_get_entity_exposure` **не переименовывается** — оно
работает и ведёт себя предсказуемо.

## Требования

- Home Assistant 2026.12+ с установленным ha-mcp 9.x (in-process сервер,
  Secret URL / capability URL).
- Quasar Bridge 0.8.x на колонке с root и SSH.
- Linux-хост с `python3` (3.9+), `systemd`, `curl` — подойдёт сам Raspberry Pi
  с Home Assistant или любой постоянно включённый хост в локальной сети.
- Колонка и хост в одной сети.

## Установка

```sh
git clone https://github.com/nnside/quasar-bridge-mcp-adapter.git
cd quasar-bridge-mcp-adapter
bash install.sh
```

Скрипт спросит Secret URL ha-mcp: **Home Assistant → Настройки → Устройства и
службы → «HA-MCP» → HA-MCP Server → Configure**. Секрет — это путь после
`/api/webhook/`.

Потом спросит порт и адрес прослушивания (Enter — значения в скобках:
`8899` и `0.0.0.0`). Без вопросов — переменными:

```sh
MCP_PROXY_PORT=9000 MCP_PROXY_BIND=127.0.0.1 bash install.sh "http://127.0.0.1:8123/api/webhook/mcp_ВАШ_СЕКРЕТ"
```

Затем переключите колонку на адаптер:

```sh
cd /data/opt/quasar-bridge
cp runtime.env runtime.env.bak-$(date +%Y%m%d-%H%M%S)
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://IP_ХОСТА:8899/"|' runtime.env
sh app/control.sh restart
```

Проверка:

```sh
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
```

В строке `home_inventory` значение `exposed_entities` должно быть больше нуля.

Подробно: [docs/INSTALL.md](docs/INSTALL.md).

## Управление

```sh
bash install.sh --show          # текущий адрес (маскированно) и статус
bash install.sh --version       # версии, sha256, статус службы
bash install.sh --set-url URL   # сменить Secret URL
bash install.sh --uninstall     # снять службу
bash install.sh --help          # справка
```

## Конфигурация

Секрет хранится отдельно от юнита, в `~/.mcp-proxy.env` с правами `600`:

```
MCP_UPSTREAM=http://127.0.0.1:8123/api/webhook/mcp_XXXX
MCP_PROXY_BIND=0.0.0.0
MCP_PROXY_PORT=8899
```

Адаптер не содержит названий устройств, доменов и адресов: он работает
с любым Home Assistant и любым набором сущностей. Всё, что зависит от
окружения, вынесено в переменные:

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `MCP_UPSTREAM` | — (обязательна) | URL MCP-сервера |
| `MCP_PROXY_BIND` | `0.0.0.0` | адрес прослушивания: `0.0.0.0` — вся локальная сеть, `127.0.0.1` — только этот хост |
| `MCP_PROXY_PORT` | `8899` | порт адаптера |
| `MCP_PROXY_LOG` | `~/mcp-proxy/mcp.log` | журнал обменов |
| `MCP_PROXY_LOG_LIMIT` | `5242880` | размер журнала до ротации, байт |
| `MCP_PROXY_MAX_BODY` | `1048576` | лимит тела запроса, байт (превышение → `413`) |
| `MCP_PROXY_TIMEOUT` | `180` | таймаут ожидания MCP-сервера, секунды |

Порт и адрес прослушивания установщик спрашивает при установке (Enter —
подставить текущее значение из env или значение по умолчанию). Менять их потом
можно в `~/.mcp-proxy.env`, затем `sudo systemctl restart mcp-proxy`. После
смены порта не забудьте обновить адрес в `QUASAR_HOME_MCP_URL` на колонке.

## Безопасность

- **Порт 8899 слушает локальную сеть без авторизации.** Любой, кто может
  достучаться до этого порта, получает управление домом через адаптер.
  Не пробрасывайте его наружу. При необходимости ограничьте firewall'ом:
  `sudo ufw allow from IP_КОЛОНКИ to any port 8899 proto tcp && sudo ufw deny 8899/tcp`.
- Секрет не попадает ни в репозиторий, ни в systemd-юнит: только в
  `~/.mcp-proxy.env` с правами `600`.
- Тело запроса ограничено 1 МБ, превышение даёт `413`.
- Пока хост выключен, умный дом через Bridge недоступен. Голос и LLM от
  адаптера не зависят.
- Журнал содержит тела MCP-запросов, но не содержит секрет (он в URL, а URL
  пишется только путём `/`). Ротация — 5 МБ.

## Совместимость

| Компонент | Проверено |
|---|---|
| Quasar Bridge | 0.8.2 (Станция Миди, режим `hybrid`) |
| ha-mcp | 9.x, in-process сервер, Secret URL |
| Home Assistant | 2026.12 |
| ОС хоста | Raspberry Pi OS, Python 3.11 |
| Колонки | Станция Миди |

Работа с другими версиями вероятна, но не проверялась. Если Bridge научится
читать оба формата, адаптер станет не нужен — см. [docs/DROP-PROXY.md](docs/DROP-PROXY.md).

## Структура проекта

```
.
├── install.sh                  установщик и управление службой
├── src/mcp_proxy.py            адаптер
├── systemd/mcp-proxy.service   шаблон юнита (подстановки при установке)
├── examples/env.example        шаблон файла секрета
├── tests/test_adapter.py       юнит-тесты на фикстурах
├── docs/
│   ├── README.md               оглавление документации
│   ├── INSTALL.md              установка с нуля
│   ├── UPDATE.md               обновление, смена токена и порта
│   ├── UNINSTALL.md            удаление
│   ├── DROP-PROXY.md           отказ от адаптера после фикса
│   ├── TROUBLESHOOTING.md      симптомы и диагностика
│   ├── ARCHITECTURE.md         почему сломалось и как устроено
│   ├── GLOSSARY.md             термины
│   ├── FAQ.md                  частые вопросы
│   └── UPSTREAM-ISSUE.md       текст баг-репорта в апстрим
├── .github/                    CI и шаблон issue
├── Makefile                    короткие команды
├── CHANGELOG.md
├── SECURITY.md
├── CONTRIBUTING.md
└── LICENSE
```

## Разработка

```sh
make test     # юнит-тесты
make lint     # py_compile + bash -n
make install  # установка на текущий хост
```

Тесты не требуют Home Assistant: проверяются чистые функции разбора и правки
payload'а на фикстурах реальных ответов ha-mcp 9.x.

## Устранение неполадок

Кратко:

| Симптом | Причина |
|---|---|
| `exposed_entities:0` | адаптер не в цепочке или старый URL |
| `HTTP=502` | адаптер не видит Home Assistant |
| `HTTP=404` | Secret URL неверный |
| `HTTP=200`, тело пустое | неизвестный webhook: HA отвечает пустотой намеренно |
| `HTTP=413` | тело запроса больше 1 МБ |
| голос молчит, CLI работает | пустой кеш инвентаря, перезапустите Bridge |

Полная таблица и диагностика через журнал — [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## About this repository

**Description (для поля About):**

> HTTP-адаптер совместимости Quasar Bridge 0.8.x с ha-mcp 9.x: приводит разрешения Assist к формату, который понимает Bridge. Без него голосовое управление умным домом возвращает «не нашлось подходящих устройств».

**Topics:** `quasar-bridge`, `ha-mcp`, `home-assistant`, `mcp`, `yandex-station`, `alice`, `python`, `systemd`, `workaround`

## Благодарности

- [skrashevich/quasar-bridge](https://github.com/skrashevich/quasar-bridge) —
  мост между Яндекс Станцией и собственной LLM / Home Assistant.
- [homeassistant-ai/ha-mcp](https://github.com/homeassistant-ai/ha-mcp) —
  MCP-сервер для Home Assistant.

## Лицензия

MIT, см. [LICENSE](LICENSE).

## Отказ от ответственности

Проект не связан с Яндексом, Home Assistant и авторами Quasar Bridge и ha-mcp.
Это обходной путь для конкретной несовместимости форматов; используйте на свой
риск. Автор не несёт ответственности за действия, выполненные в вашем умном
доме через адаптер.
