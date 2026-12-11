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

Перед правкой стоит прочитать [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) —
там разобрано, что именно ломается и почему правка находится в
`patch_inner`. Незнакомые термины — в [docs/GLOSSARY.md](docs/GLOSSARY.md).
Оглавление всей документации — [docs/README.md](docs/README.md).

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
  CI проверяет 3.9, 3.11, 3.12 и 3.13 на `ubuntu-24.04` (в `ubuntu-latest`
  с 26.04 версии 3.9 больше нет).
- Комментарии по-русски, имена — по-английски.
- Не добавляйте логирование секретов и тел запросов целиком.
