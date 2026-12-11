# Готовый текст issue в апстрим

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Обновление](UPDATE.md) · [Удаление](UNINSTALL.md) · [Отказ от прокси](DROP-PROXY.md) · [Неполадки](TROUBLESHOOTING.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

Репозиторий: `skrashevich/quasar-bridge`.
Заголовок:

> home_inventory: exposed_entities=0 при ha-mcp 9.x — разбор разрешений Assist не поддерживает актуальную схему, ошибка не логируется

Тело:

---

Проверено на Quasar Bridge 0.8.2 (Станция Миди, hybrid) и ha-mcp 9.x
(in-process сервер, Secret URL).

**Симптом.** Голосовая команда «открой штору в спальне» → «Не удалось
получить ответ». Диагностика:

```
{"level":"INFO","msg":"home_inventory","exposed_entities":0,"metadata_ms":14}
{"Route":"home","Answer":"Не нашлось подходящих устройств, разрешённых для голосового помощника в Home Assistant."}
```

При этом `-check-backends` показывает `Home Assistant: 65 entities`,
`tools/list` содержит все нужные инструменты, а ручной `tools/call`
возвращает 17 сущностей с разрешением Assist.

**Причина.** `conversationExposure` в `internal/home/exposure.go` читает
разрешение из двух мест:

- `exposed_to.conversation` на верхнем уровне документа;
- `entity_entry.options.conversation.should_expose`.

ha-mcp 9.x отдаёт данные в третьем виде:

- одиночный вызов — разрешение есть в
  `entity_entry.options.conversation.should_expose: true`, `exposed_to`
  отсутствует;
- массовый вызов — `"exposed_entities": {"light.x": {"conversation": true}}`,
  без обёрток `exposed_to` и `entity_entry` вообще.

В обоих случаях функция возвращает `false, nil` — не ошибку, а «не разрешено»
(fail-closed, как и задумано комментарием). Поэтому инвентарь пуст, а в
журнале нет ни одной строки об ошибке.

**Минимальный пример (массовый ответ):**

```json
{
  "success": true,
  "exposed_entities": {
    "cover.bedroom_curtain": {"conversation": true},
    "light.living_room": {"conversation": true}
  },
  "count": 2,
  "summary": {"conversation": 2}
}
```

**Минимальный пример (одиночный ответ):**

```json
{
  "success": true,
  "entity_id": "cover.bedroom_curtain",
  "entity_entry": {
    "entity_id": "cover.bedroom_curtain",
    "area_id": "bedroom",
    "area": "Спальня",
    "options": {"conversation": {"should_expose": true}}
  }
}
```

**Проверка гипотезы.** Промежуточный прокси, который добавляет
`exposed_to: {"conversation": true}` на верхний уровень (и в массовом, и в
одиночном ответе), немедленно даёт `exposed_entities: 1..8` и работающие
команды `cover.close_cover` / `light.turn_off` с подтверждением через
`ha_get_state`. То есть транспорт, Secret URL, пагинация и `ha_search` в
порядке — ломается только разбор разрешений.

**Что предлагаю:**

1. Поддержать в `conversationExposure` третий формат: `{"conversation": bool}`
   прямо в объекте сущности массового ответа.
2. Для одиночного ответа принимать
   `entity_entry.options.conversation.should_expose` — вторая ветка в коде
   есть, но в реальном ответе не срабатывает; стоит перепроверить, как
   документ передаётся в функцию.
3. Логировать отфильтрованные сущности хотя бы счётчиком:
   `home_inventory exposed_entities=0 filtered_unparsed=17`. Молчаливый
   `false, nil` превращает несовместимость схемы в невидимую поломку.
4. Добавить в регресс-тесты фикстуры ответов ha-mcp 9.x в обоих форматах.

Рабочий обход с тестами и документацией:
https://github.com/nnside/quasar-bridge-mcp-adapter

---

Перед публикацией замените ссылку на свой репозиторий и убедитесь, что в
тексте нет реальных Secret URL.
