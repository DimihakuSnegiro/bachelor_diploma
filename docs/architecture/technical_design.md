# Технический проект (основы)

Схема программных модулей имитационной модели информационного обеспечения
и их взаимодействия с базой данных PostgreSQL.

```mermaid
flowchart LR
    user(["👤 Пользователь<br/>[аналитик]"])

    subgraph sys["Подсистема имитационного моделирования информационного обеспечения"]
        direction LR
        main["<b>main.py</b><br/><i>[точка входа]</i><br/>Запускает приложение"]
        app["<b>gui/app.py</b><br/><i>[графический интерфейс, PySide6]</i><br/>Главное окно: настройка<br/>структуры и запуск моделирования"]
        config["<b>gui/configuration_service.py</b><br/><i>[сервис конфигурации]</i><br/>CRUD и проверка структуры системы"]
        runner["<b>gui/simulation_runner.py</b><br/><i>[оркестратор прогона]</i><br/>Подготовка данных, запуск<br/>движка и сбор отчётов"]
        loadcfg["<b>db/load_config.py</b><br/><i>[загрузка конфигурации]</i><br/>Читает структуру системы из БД"]
        engine["<b>simulation/ — SimulationEngine</b><br/><i>[имитационный движок]</i><br/>Дискретно-событийная модель<br/>(events/, domain/, utils/)"]
        dynamics["<b>db/dynamics.py</b><br/><i>[запись динамики]</i><br/>Очистка и пакетная запись<br/>сообщений и событий"]
        analytics["<b>analytics/</b><br/><i>[аналитика и отчёты]</i><br/>Метрики, графики, выгрузка в CSV"]
        dbaccess["<b>db/database.py + db/models.py</b><br/><i>[слой доступа к данным]</i><br/>SQLAlchemy: engine, сессии, ORM-модели<br/>(подключение — settings.py / .env)"]
    end

    db[("<b>База данных</b><br/>[PostgreSQL]<br/>Конфигурация системы<br/>и динамика моделирования")]

    user -->|Взаимодействует с приложением| main
    main -->|Создаёт главное окно| app
    app -->|Просмотр и редактирование структуры| config
    app -->|Запуск моделирования| runner
    runner -.->|Проверка структуры| config
    runner -->|Загрузка параметров из БД| loadcfg
    runner -->|Запуск имитации| engine
    runner -->|Построение отчётов и графиков| analytics
    engine -->|Запись сообщений и событий| dynamics
    config -->|Чтение / запись конфигурации| dbaccess
    loadcfg -->|Чтение конфигурации| dbaccess
    dynamics -->|Запись динамики| dbaccess
    analytics -->|Чтение результатов| dbaccess
    dbaccess -->|Запросы на чтение/запись данных| db

    classDef module fill:#1565C0,stroke:#0D3D7A,color:#FFFFFF;
    classDef access fill:#0D47A1,stroke:#062E6B,color:#FFFFFF;
    classDef store fill:#2E78C7,stroke:#1B5694,color:#FFFFFF;
    classDef person fill:#08427B,stroke:#073B6F,color:#FFFFFF;
    class main,app,config,runner,loadcfg,engine,dynamics,analytics module;
    class dbaccess access;
    class db store;
    class user person;
```

## Как это соответствует коду

| Модуль на схеме | Файлы в `src/` | Роль |
|---|---|---|
| main.py | `src/main.py` | Точка входа, вызывает `run_app()` |
| gui/app.py | `src/gui/app.py` | Окно PySide6: вкладки датчиков, пунктов, групп, моделирования |
| configuration_service.py | `src/gui/configuration_service.py` | Загрузка снимка, добавление/удаление узлов, `validate()` |
| simulation_runner.py | `src/gui/simulation_runner.py` | `run_simulation()`: валидация → загрузка → движок → отчёты |
| load_config.py | `src/db/load_config.py` | `load_simulation_config()` — структура из БД в доменные объекты |
| SimulationEngine | `src/simulation/`, `src/events/`, `src/domain/`, `src/utils/` | Дискретно-событийный цикл моделирования |
| dynamics.py | `src/db/dynamics.py` | `reset_dynamics()`, `write_dynamics()` (пакетная запись) |
| analytics/ | `src/analytics/*` | `load_*` метрики, `create_*` графики, экспорт CSV |
| db/database.py + models.py | `src/db/database.py`, `src/db/models.py` | SQLAlchemy engine/сессии и ORM-модели |
| PostgreSQL | docker-compose, `init/ddl.sql` | Хранилище конфигурации и результатов |
