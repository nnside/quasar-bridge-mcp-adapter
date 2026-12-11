# Отказ от адаптера, когда фикс выйдет в Bridge

> [← Оглавление](README.md) · [Установка](INSTALL.md) · [Обновление](UPDATE.md) · [Удаление](UNINSTALL.md) · [Неполадки](TROUBLESHOOTING.md) · [Архитектура](ARCHITECTURE.md) · [Глоссарий](GLOSSARY.md) · [FAQ](FAQ.md)

Адаптер нужен только потому, что Bridge 0.8.x не понимает схему разрешений
ha-mcp 9.x. Как только это починят, прокси убирается.

## Как узнать, что фикс вышел

- Issue в `skrashevich/quasar-bridge` закрыт или в нём появился ответ.
- В `internal/home/exposure.go` появилась поддержка `{"conversation": true}`
  без обёрток или `should_expose` на верхнем уровне.
- В release notes новой версии упомянута совместимость с ha-mcp.

Следить достаточно за одним файлом — именно там разбор разрешений.

## A/B-тест без риска

Временно вернуть прямой адрес, посмотреть на `exposed_entities`, сразу
откатиться, если число осталось нулевым.

```sh
cd /data/opt/quasar-bridge
cp runtime.env runtime.env.with-proxy
cp runtime.env runtime.env.direct-test
sed -i 's|^QUASAR_HOME_MCP_URL=.*|QUASAR_HOME_MCP_URL="http://ha.example.com:8123/api/webhook/mcp_ВАШ_СЕКРЕТ"|' runtime.env.direct-test
```

Подставьте актуальный секрет (он же в `~/.mcp-proxy.env`). Затем:

```sh
cp runtime.env.direct-test runtime.env
sh app/control.sh restart
sleep 3
set -a; . ./runtime.env; set +a
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
```

| `exposed_entities` | Значение |
|---|---|
| больше 0 | фикс работает, прокси можно убирать |
| `0` | фикс не вышел, возвращаем прокси |

## Если фикс работает

Проверьте путь действия и голос:

```sh
./app/bin/quasar-bridge -config config.json -query 'Выключи свет в гостиной'
```

Голосом обязательно: голосовой путь использует кеш инвентаря и может вести
себя иначе, чем CLI.

```sh
# на колонке — прямой URL уже прописан
rm -f runtime.env.with-proxy runtime.env.direct-test

# на хосте
bash install.sh --uninstall

# через несколько дней стабильной работы
rm -rf ~/mcp-proxy ~/.mcp-proxy.env
```

## Если фикс не вышел

```sh
cd /data/opt/quasar-bridge
cp runtime.env.with-proxy runtime.env
sh app/control.sh restart
./app/bin/quasar-bridge -config config.json -query 'Открыта ли штора в спальне?'
```

Держите `runtime.env.with-proxy` под рукой — экономит время при следующей
проверке.

## Не спешите

Подержите прямой адрес хотя бы два дня на разных командах: штора, свет,
вопрос о состоянии, группа устройств. Адаптер идемпотентен: если Bridge уже
понимает оба формата, он просто добавляет ненужное поле и ничего не ломает.
