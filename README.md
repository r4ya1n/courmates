# Courmates

## Запуск тестов

Выполняйте команды из корня проекта. Понадобится `uv`. При первом запуске он создаст виртуальное окружение и установит зависимости.

Чтобы запустить тесты приложения `rentals` и увидеть результат каждого теста, используйте флаг `-v 2`.

```bash
uv run python backend/manage.py test rentals -v 2
```

Для запуска тестов всех приложений укажите каталог `backend`.

```bash
uv run python backend/manage.py test backend
```

Для запуска одного теста укажите полный путь к методу.

```bash
uv run python backend/manage.py test rentals.tests.test_rental_request.RentalRequestServiceTests.test_create_active_request
```

Django создаёт отдельную тестовую базу данных и удаляет её после завершения тестов.
