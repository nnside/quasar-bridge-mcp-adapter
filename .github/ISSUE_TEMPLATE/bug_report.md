---
name: Баг
about: Что-то не работает: пустой инвентарь, ошибки адаптера
title: "[bug] "
labels: bug
---

## Что происходит

<!-- Опишите симптом: голос отвечает «Не нашлось подходящих устройств»? Адаптер отдаёт 502? -->

## Ожидаемое поведение

## Окружение

| | |
|---|---|
| Версия адаптера (`bash install.sh --version`) | |
| Версия Quasar Bridge (`cat /data/opt/quasar-bridge/app/VERSION`) | |
| Версия ha-mcp | |
| Версия Home Assistant | |
| Модель колонки | |
| ОС хоста, версия Python | |

## Проверки

- [ ] `bash install.sh --show` — служба `active`, URL прописан
- [ ] `curl -X POST http://127.0.0.1:8899/ -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'` возвращает список
- [ ] `-check-backends` показывает `Home Assistant: N entities`
- [ ] `-query` показывает `exposed_entities` больше нуля

## Логи

```
# строка home_inventory из -query
```

```
# последние 30 строк ~/mcp-proxy/mcp.log
```

**Убедитесь, что Secret URL заменён на `mcp_XXXX`.**
