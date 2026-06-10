workspace "Технический проект (основы)" "Схема программных модулей имитационной модели информационного обеспечения и их взаимодействия с PostgreSQL." {

    model {
        user = person "Пользователь" "Аналитик, который настраивает структуру системы, запускает моделирование и просматривает отчеты."

        simulationSystem = softwareSystem "Имитационная модель информационного обеспечения" "Desktop-приложение для настройки структуры информационного обеспечения, запуска дискретно-событийной имитации и анализа результатов." {
            desktopApplication = container "Приложение" "Графическое приложение, объединяющее настройку конфигурации, запуск моделирования и просмотр результатов." "Python 3.12, PySide6" {
                main = component "main.py" "Запускает приложение из корня проекта и передает управление графическому интерфейсу." "Точка входа"
                app = component "gui/app.py" "Создает главное окно, вкладки конфигурации, форму запуска и окна с графиками результатов." "Графический интерфейс, PySide6"
                configurationService = component "gui/configuration_service.py" "Загружает снимок конфигурации, выполняет CRUD-операции и проверяет корректность структуры." "Сервис конфигурации"
                runner = component "gui/simulation_runner.py" "Валидирует параметры запуска, загружает конфигурацию, запускает движок и собирает отчеты." "Оркестратор прогона"
                loadConfig = component "db/load_config.py" "Преобразует записи БД в доменные объекты датчиков, пунктов обработки и групп." "Загрузка конфигурации"
                simulationEngine = component "simulation/ + events/ + domain/ + utils/" "Выполняет дискретно-событийное моделирование: очередь событий, обработка сообщений, маршрутизация и генерация времени." "Имитационный движок"
                dynamics = component "db/dynamics.py" "Очищает и пакетно записывает динамику моделирования: сообщения и события." "Запись динамики"
                analytics = component "analytics/" "Читает результаты моделирования, рассчитывает метрики, строит графики и формирует CSV-выгрузки." "Аналитика и отчеты"
                dataAccess = component "db/database.py + db/models.py" "Создает SQLAlchemy engine, сессии и ORM-модели. Параметры подключения берутся из settings.py и .env." "Слой доступа к данным, SQLAlchemy"
            }

            postgres = container "База данных" "Хранит конфигурацию системы, справочники, сообщения, события и результаты моделирования." "PostgreSQL 15" "Database"
        }

        user -> main "Взаимодействует с приложением"
        main -> app "Создает главное окно"
        app -> configurationService "Просмотр и редактирование структуры"
        app -> runner "Запускает моделирование"
        app -> analytics "Экспортирует журнал событий в CSV"
        runner -> configurationService "Проверяет структуру перед запуском"
        runner -> dynamics "Очищает результаты предыдущего прогона"
        runner -> loadConfig "Запрашивает параметры модели из БД"
        runner -> simulationEngine "Запускает имитацию"
        runner -> analytics "Запрашивает метрики, графики и отчеты"
        simulationEngine -> dynamics "Передает сообщения и события для записи"
        configurationService -> dataAccess "Читает и записывает конфигурацию"
        loadConfig -> dataAccess "Читает структуру системы"
        dynamics -> dataAccess "Записывает динамику моделирования"
        analytics -> dataAccess "Читает результаты моделирования"
        dataAccess -> postgres "Запросы на чтение и запись данных"
    }

    views {
        component desktopApplication "technicalDesign" {
            title "Технический проект (основы)"
            description "Компонентная схема программных модулей проекта."

            include user
            include main
            include app
            include configurationService
            include runner
            include loadConfig
            include simulationEngine
            include dynamics
            include analytics
            include dataAccess
            include postgres

            autoLayout lr 300 180
        }

        styles {
            element "Element" {
                color "#ffffff"
                fontSize 20
                shape RoundedBox
            }

            element "Person" {
                background "#08427b"
                shape Person
            }

            element "Component" {
                background "#1565c0"
                stroke "#0d47a1"
                width 260
                height 130
            }

            element "Container" {
                background "#1976d2"
                stroke "#0d47a1"
            }

            element "Database" {
                background "#438dd5"
                stroke "#1b5e9f"
                shape Cylinder
                width 260
                height 150
            }

            relationship "Relationship" {
                color "#333333"
                fontSize 16
                thickness 2
                routing Orthogonal
                width 320
            }
        }
    }
}
