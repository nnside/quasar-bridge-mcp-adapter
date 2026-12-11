# Документация

Оглавление всей документации проекта. Выберите строку по своей ситуации.

## С чего начать

| Ситуация | Документ |
|---|---|
| Ставлю впервые | [Быстрый старт](#быстрый-старт) → [INSTALL.md](INSTALL.md) |
| Голос не управляет домом, ошибки | [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |
| Не понимаю терминов | [GLOSSARY.md](GLOSSARY.md) |
| Обновляю проект или меняю токен | [UPDATE.md](UPDATE.md) |
| Хочу убрать адаптер | [UNINSTALL.md](UNINSTALL.md) |
| В Bridge починили разбор — прокси не нужен | [DROP-PROXY.md](DROP-PROXY.md) |
| Хочу понять, почему сломалось | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Частые вопросы | [FAQ.md](FAQ.md) |
| Баг в апстриме Bridge | [UPSTREAM-ISSUE.md](UPSTREAM-ISSUE.md) |
| Хочу помочь проекту | [../CONTRIBUTING.md](../CONTRIBUTING.md) |

## Быстрый старт

Четыре шага, если всё уже настроено и нужен только адаптер:

```sh
# 1. на хосте с Home Assistant
git clone https://github.com/nnside/quasar-bridge-mcp-adapter.git
cd quasar-bridge-mcp-adapter
bash install.sh          # спросит Secret URL, порт и адрес

# 2. на колонке по SSH
cd /data/opt/quasar-bridge
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://IP_ХОСТА:8899/"|' runtime.env
sh app/control.sh restart

# 3. проверка
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
```

Признак успеха — в строке `home_inventory` значение `exposed_entities` больше
нуля. Подробности и объяснение каждого шага: [INSTALL.md](INSTALL.md).

## Все документы

| Документ | О чём |
|---|---|
| [INSTALL.md](INSTALL.md) | установка с нуля: предпосылки, три вопроса установщика, проверка с колонки, приёмка |
| [UPDATE.md](UPDATE.md) | обновление адаптера, смена Secret URL, смена порта, обновление самого Bridge |
| [UNINSTALL.md](UNINSTALL.md) | удаление службы, очистка файлов, возврат колонки на прямой адрес |
| [DROP-PROXY.md](DROP-PROXY.md) | как проверить, что фикс вышел, и убрать адаптер без риска |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | таблица симптомов, диагностика по журналу, ручная проверка ответа |
| [ARCHITECTURE.md](ARCHITECTURE.md) | почему сломалось, что отдаёт ha-mcp, как устроен разбор в Bridge |
| [GLOSSARY.md](GLOSSARY.md) | термины: MCP, exposure, Secret URL, fail-closed, фикстура и другие |
| [FAQ.md](FAQ.md) | частые вопросы: патч бинарника, открытый порт, HA OS, другие колонки |
| [UPSTREAM-ISSUE.md](UPSTREAM-ISSUE.md) | готовый текст баг-репорта в skrashevich/quasar-bridge |

Вне `docs/`: [README.md](../README.md) — обзор проекта,
[CHANGELOG.md](../CHANGELOG.md) — что менялось,
[SECURITY.md](../SECURITY.md) — модель угроз,
[CONTRIBUTING.md](../CONTRIBUTING.md) — как участвовать.

## Соглашения в документации

- `IP_ХОСТА`, `IP_КОЛОНКИ`, `mcp_ВАШ_СЕКРЕТ` — плейсхолдеры, замените на свои.
- `8899` и `0.0.0.0` в примерах — значения по умолчанию. Если вы их меняли,
  смотрите фактические: `bash install.sh --show`.
- `-query` **реально выполняет** команды в Home Assistant. Для проверок
  выбирайте безопасное действие: штора, лампа.
- Все сущности в примерах вымышлены (`cover.bedroom_curtain`,
  `light.living_room`), домены — `ha.example.com`.
