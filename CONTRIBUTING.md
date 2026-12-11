# Как помочь проекту

## Сообщить о проблеме

Приложите:

- версию Quasar Bridge: `cat /data/opt/quasar-bridge/app/VERSION`;
- версию ha-mcp (из настроек интеграции);
- версию адаптера: `bash install.sh --version`;
- строку `home_inventory` из `-query`;
- сырой ответ `ha_get_entity_exposure` без аргументов и с `entity_id`
  (секреты вырезать);
- фрагмент `~/mcp-proxy/mcp.log` с вызовами exposure.

**Не публикуйте Secret URL.** Замените его на `mcp_XXXX`.

## Изменить код

1. Форкните репозиторий и создайте ветку: `git checkout -b fix/short-name`.
2. Правьте `src/mcp_proxy.py`. Логика правок — в функции `patch_inner`;
   обработка ответа — в `fix`.
3. Добавьте тест в `tests/test_adapter.py` на реальной фикстуре ответа.
4. Проверьте: `make test && make lint`.
5. Поднимите версию в `src/mcp_proxy.py` (`ADAPTER_VERSION`) и в `VERSION`,
   допишите `CHANGELOG.md`.
6. Откройте pull request с описанием: что сломано, как воспроизвести, что
   изменилось.

## Стиль

- Python 3.9+, стандартная библиотека, без внешних зависимостей.
- Комментарии по-русски, имена — по-английски.
- Не добавляйте логирование секретов и тел запросов целиком.
