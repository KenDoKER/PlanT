# Резервная копия PostgreSQL

Выполняйте команды из корня PlanT. Используйте уникальное имя резервной копии на каждый запуск. Формат custom сохраняет таблицы, индексы, последовательности и версию Alembic. При копировании через `docker compose cp` бинарные данные не проходят через текстовый конвейер PowerShell.

```powershell
docker compose exec -T postgres pg_dump -U plant -d plant -Fc -f /tmp/plant.dump
docker compose cp postgres:/tmp/plant.dump ./plant.dump
docker compose exec -T postgres pg_restore --list /tmp/plant.dump
```

Для полного восстановления на другом узле храните защищённую копию тома `credentials` и настроек `.env` отдельно от дампа. Ключ token_key необходим для расшифрования подключений Google. Резервные копии включают данные проектов и сессии пользователей.

## Пробное восстановление

Автоматическая проверка создаёт временную БД, восстанавливает в неё свежий дамп, выводит ревизию и количество задач, затем освобождает проверочные ресурсы:

```powershell
docker compose exec -T postgres sh /opt/plant/check-backup.sh
```

Выберите имя новой, пустой базы. Ниже используется `plant_restore_check`. В работающем контейнере выполните:

```powershell
docker compose cp ./plant.dump postgres:/tmp/plant-restore.dump
docker compose exec -T postgres createdb -U plant plant_restore_check
docker compose exec -T postgres pg_restore --exit-on-error --single-transaction -U plant -d plant_restore_check /tmp/plant-restore.dump
docker compose exec -T postgres psql -U plant -d plant_restore_check -c "SELECT version_num FROM alembic_version"
docker compose exec -T postgres psql -U plant -d plant_restore_check -c "SELECT count(*) FROM tasks"
```

Сверьте версию и количество задач с исходным снимком. При аварийном переносе разверните отдельный экземпляр Compose с восстановленными секретами и загрузите дамп в пустую БД до запуска миграции, API и фоновых процессов. Сохраните исходный экземпляр до проверки восстановленного.
