# Архитектура

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Обновление](UPDATE.md) · [Удаление](UNINSTALL.md) · [Отказ от прокси](DROP-PROXY.md) · [Неполадки](TROUBLESHOOTING.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

## Почему вообще нужен адаптер

Quasar Bridge строит инвентарь устройств в два шага:

1. `ha_search` по доменам (`light`, `switch`, `cover`, `fan`, `vacuum`,
   `sensor`, `binary_sensor`, `media_player`) с пагинацией;
2. `ha_get_entity_exposure` для проверки разрешения Assist — по одной
   сущности на вызов.

Решение принимается функцией `conversationExposure` в
`internal/home/exposure.go`. Она читает разрешение из двух мест:

```go
var value struct {
    ExposedTo struct {
        Conversation *bool `json:"conversation"`
    } `json:"exposed_to"`
    EntityEntry *struct {
        ID      string `json:"entity_id"`
        Options struct {
            Conversation struct {
                ShouldExpose *bool `json:"should_expose"`
            } `json:"conversation"`
        } `json:"options"`
    } `json:"entity_entry"`
}
```

Если обе обёртки отсутствуют, функция возвращает `false, nil` — не ошибку, а
«не разрешено». Комментарий в исходнике это подтверждает: «Missing permission,
malformed data and mismatched entities fail closed».

## Что отдаёт ha-mcp 9.x

Массовый вызов (`arguments: {}`):

```json
{
  "success": true,
  "exposed_entities": {
    "cover.bedroom_curtain": {"conversation": true}
  },
  "count": 1,
  "summary": {"conversation": 1}
}
```

Одиночный вызов (`arguments: {"entity_id": "cover.bedroom_curtain"}`):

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

Ни в одном из них нет `exposed_to` на верхнем уровне документа, а во втором
`should_expose` лежит глубже, чем ожидает Bridge в этом пути.

## Что делает адаптер

```
запрос Bridge ──► адаптер ──► ha-mcp
                    │            │
                    │◄───────────┘ ответ
                    │
              patch_inner()
                    │
                    ▼
               ответ Bridge
```

`patch_inner` работает с распарсенным внутренним JSON:

- массовый ответ — каждый `{"conversation": bool}` превращается в
  `{"exposed_to": {"conversation": bool}}`;
- одиночный — из `entity_entry.options.conversation.should_expose` собирается
  `{"conversation": bool}` и кладётся в `exposed_to` на верхний уровень и в
  `entity_entry`;
- массив `warnings` удаляется.

Функция идемпотентна: повторный проход по уже исправленному ответу ничего не
меняет. Это важно, потому что адаптер может стоять перед сервером, который
начнёт отдавать оба формата одновременно.

`fix` применяет правку к `content[*].text` и синхронизирует
`structuredContent` — но только если правился первый блок, который его
дублирует. Иначе можно подменить данные чужим блоком.

## Транспорт

Bridge шлёт MCP JSON-RPC через HTTP POST и принимает как `application/json`,
так и `text/event-stream`. Адаптер:

- читает тело с лимитом `MCP_PROXY_MAX_BODY` (по умолчанию 1 МБ, иначе `413`);
- ждёт ответ не дольше `MCP_PROXY_TIMEOUT` секунд (по умолчанию 180);
- слушает `MCP_PROXY_BIND:MCP_PROXY_PORT` (по умолчанию `0.0.0.0:8899`);
- пробрасывает `content-type`, `accept`, `mcp-session-id`,
  `mcp-protocol-version`, `authorization`;
- разбирает SSE, выбирая кадр с `result` или `error`;
- отвечает всегда `application/json` с одним объектом.

Ограничение: один ответ — один объект. Если сервер пришлёт несколько
результатов в одном потоке, лишние потеряются. Для текущего контракта Bridge
это безопасно.

## Почему не патч бинарника

Имена инструментов зашиты в `internal/home` и не параметризуются конфигом.
Подменить `ha_get_entity_exposure` на `ha_get_entity` в бинарнике нельзя:
строки в Go хранятся с префиксом длины, и более короткое имя сломает разбор.
Адаптер — единственный способ исправить формат без пересборки Bridge.
