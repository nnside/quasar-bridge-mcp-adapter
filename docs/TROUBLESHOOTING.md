# Устранение неполадок

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Обновление](UPDATE.md) · [Удаление](UNINSTALL.md) · [Отказ от прокси](DROP-PROXY.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

## Быстрая триада

> В командах ниже порт `8899` и адрес `127.0.0.1` — значения по умолчанию.
> Если вы меняли порт или адрес прослушивания, подставьте свои из
> `~/.mcp-proxy.env` (их же показывает `bash install.sh --show`).

```sh
bash install.sh --show                                    # служба и URL
tail -n 20 ~/mcp-proxy/mcp.log                            # обмены и fixed=True
grep 'proxy start' ~/mcp-proxy/mcp.log | tail -n 1        # версия в работе
```

## Симптомы

| Симптом | Причина | Что делать |
|---|---|---|
| `exposed_entities:0` при живом адаптере | адаптер не в цепочке | проверить `QUASAR_HOME_MCP_URL` на колонке |
| `exposed_entities:0`, в журнале нет запросов | Bridge ходит мимо | `bash install.sh --show`, сверить URL |
| `HTTP=502` на 8899 | адаптер не видит HA | `curl http://127.0.0.1:8123/`, проверить `MCP_UPSTREAM` |
| `HTTP=404` | Secret URL неверный или перевыпущен | `bash install.sh --set-url URL` |
| `HTTP=401/403` | в ha-mcp включена авторизация `ha_auth` | выбрать режим `none` (Secret URL) |
| `HTTP=200`, тело пустое | неизвестный webhook: HA отвечает пустотой намеренно, чтобы не выдавать существование секрета | сверить URL с настройками ha-mcp |
| `HTTP=413` | тело больше 1 МБ | это не MCP-трафик, проверить, кто обращается к порту |
| колонка не соединяется | firewall, изоляция клиентов на роутере | `wget` с колонки на `IP:8899` |
| голос молчит, CLI работает | пустой кеш инвентаря | `sh app/control.sh restart` |
| служба перезапускается | ошибка в env или занят порт | `journalctl -u mcp-proxy -n 30` |
| в журнале `fixed=False` для exposure | ответ уже в нужном формате | вероятно, Bridge починили — см. [DROP-PROXY.md](DROP-PROXY.md) |

## Диагностика через журнал

Журнал содержит все обмены: запрос, ответ и метку `fixed` (`True` — адаптер
что-то поправил). Секрет в журнал не попадает.

```sh
# какие инструменты вызывает Bridge
grep -o '"name":"[a-z_]*"' ~/mcp-proxy/mcp.log | sort | uniq -c | sort -rn

# сколько ответов правилось
grep '^<<<' ~/mcp-proxy/mcp.log | sort | uniq -c

# кто обращается к порту
grep '^>>> ' ~/mcp-proxy/mcp.log | awk '{print $3}' | sort | uniq -c
```

## Проверка формата ответа вручную

```sh
curl -sS -o /tmp/e.raw -X POST "http://127.0.0.1:8899/" -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"ha_get_entity_exposure","arguments":{"entity_id":"cover.bedroom_curtain"}}}'
python3 -c "
import json
d = json.load(open('/tmp/e.raw'))
inner = json.loads(d['result']['content'][0]['text'])
print('exposed_to:', inner.get('exposed_to'))
print('should_expose:', ((inner.get('entity_entry') or {}).get('options') or {}).get('conversation'))
"
```

Ожидается `{'conversation': True}` и `{'should_expose': True}`.

## Логи Home Assistant

Настройки → Система → Журналы, фильтр `ha_mcp`. Если запросов от адаптера нет
вовсе — проблема в сети или URL, а не в адаптере.
