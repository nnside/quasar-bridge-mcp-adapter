# Удаление

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Обновление](UPDATE.md) · [Отказ от прокси](DROP-PROXY.md) · [Неполадки](TROUBLESHOOTING.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

## Убрать адаптер

Сначала верните колонку на прямой адрес — иначе Bridge останется без HA:

```sh
cd /data/opt/quasar-bridge
cp runtime.env runtime.env.bak-$(date +%Y%m%d-%H%M%S)
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://ha.example.com:8123/api/webhook/mcp_ВАШ_СЕКРЕТ"|' runtime.env
sh app/control.sh restart
```

Подставьте **актуальный** Secret URL из `~/.mcp-proxy.env` или из настроек
ha-mcp: старые бэкапы `runtime.env` содержат уже недействительный токен, если
вы его перевыпускали.

Затем на хосте:

```sh
bash install.sh --uninstall
systemctl status mcp-proxy     # должен быть "could not be found"
ss -ltn | grep 8899 || echo "8899 свободен"
```

Файлы остаются (логи, env, скрипт), удалить вручную:

```sh
rm -rf ~/mcp-proxy
rm -f ~/.mcp-proxy.env ~/.mcp-proxy.env.bak-* ~/.mcp-proxy.env.pre-reinstall
```

**Важно.** Если в Bridge ещё нет поддержки схемы ha-mcp 9.x, после удаления
адаптера инвентарь снова станет пустым: `exposed_entities:0` и «Не нашлось
подходящих устройств…». Проверьте заранее по [DROP-PROXY.md](DROP-PROXY.md).

## Полное удаление вместе с Bridge

Порядок важен: сначала вернуть Алисе прямое подключение к Яндексу, потом
удалять программу.

```sh
sh /data/opt/quasar-bridge/app/control.sh rollback && reboot
# убедиться, что Алиса отвечает как раньше
sh /data/opt/quasar-bridge/app/uninstall.sh
```

Затем удалить адаптер. Каталог `/data/opt/quasar-bridge` с настройками и
журналами остаётся; при желании удалите вручную.

## Что проверить после

| Проверка | Ожидание |
|---|---|
| `systemctl status mcp-proxy` | служба отсутствует |
| `ss -ltn \| grep 8899` | порт свободен |
| `-query 'Открыта ли штора в спальне?'` | работает (если фикс в Bridge вышел) |
| голосом | команда выполняется |
| `-check-backends` | `Home Assistant: N entities` |
