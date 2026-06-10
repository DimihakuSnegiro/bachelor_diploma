-- Демонстрационный сценарий мониторинга двух районов.
-- У каждого источника свой первичный пункт обработки, региональные потоки
-- агрегируются, а итоговая информация поступает в ЦПОД.
--   Север: датчики 1,2,3 -> пункты 11,12,13 -> центр 21 -> ЦПОД
--   Юг:    датчики 4,5   -> пункты 14,15    -> центр 22 -> ЦПОД
--   Мобильный комплекс 6 -> пункт 16 -------------------> ЦПОД
--   ЦПОД (100) -> конец
-- Распределения датчиков и пунктов — экспоненциальные (id=3) -> M/M/c.

INSERT INTO distributions (distribution_id, distribution_name) VALUES
    (1, 'Детерминированное'),
    (2, 'Равномерное'),
    (3, 'Экспоненциальное'),
    (4, 'Нормальное');

INSERT INTO action_codes (action_id, action_name) VALUES
    (1, 'DETECTION'),
    (2, 'WAITING_IN_QUEUE'),
    (3, 'START_PROCESSING'),
    (4, 'END_PROCESSING'),
    (5, 'EXPIRED_DATA_DROPPED');

INSERT INTO node_types (node_type_id, node_type_name) VALUES
    (1, 'sensor'),
    (2, 'processing_point');

-- Узлы: источники 1-6, первичные пункты 11-16, региональные центры 21/22,
-- центральный пункт 100.
INSERT INTO nodes (node_id, node_name, node_type_id) VALUES
    (1,  'РЛС «Север-1»', 1),
    (2,  'Оптический пост «Север-2»', 1),
    (3,  'БПЛА-разведчик «Орион»', 1),
    (4,  'РЛС «Юг-1»', 1),
    (5,  'Тепловизионный пост «Юг-2»', 1),
    (6,  'Мобильный комплекс «Рубеж»', 1),
    (11, 'Фильтрация данных РЛС «Север-1»', 2),
    (12, 'Обработка оптических данных', 2),
    (13, 'Обработка данных БПЛА', 2),
    (14, 'Фильтрация данных РЛС «Юг-1»', 2),
    (15, 'Обработка тепловизионных данных', 2),
    (16, 'Мобильный пункт «Рубеж»', 2),
    (21, 'Региональный центр «Север»', 2),
    (22, 'Региональный центр «Юг»', 2),
    (100, 'Центральный пункт обработки данных', 2);

-- Топология (у каждого узла ровно один следующий).
UPDATE nodes SET next_node_id = 11 WHERE node_id = 1;
UPDATE nodes SET next_node_id = 12 WHERE node_id = 2;
UPDATE nodes SET next_node_id = 13 WHERE node_id = 3;
UPDATE nodes SET next_node_id = 14 WHERE node_id = 4;
UPDATE nodes SET next_node_id = 15 WHERE node_id = 5;
UPDATE nodes SET next_node_id = 16 WHERE node_id = 6;

UPDATE nodes SET next_node_id = 21 WHERE node_id IN (11, 12, 13);  -- север -> региональный центр
UPDATE nodes SET next_node_id = 22 WHERE node_id IN (14, 15);      -- юг -> региональный центр
UPDATE nodes SET next_node_id = 100 WHERE node_id = 16;            -- прямой пункт -> ЦПОД
UPDATE nodes SET next_node_id = 100 WHERE node_id IN (21, 22);     -- региональные центры -> ЦПОД
-- ЦПОД (100): next_node_id = NULL (финал)

-- Датчики: intensity = средний интервал между сообщениями (мин).
-- Селективность определяет преимущественный выбор группы из заданного
-- для датчика упорядоченного списка.
INSERT INTO sensors
    (sensor_id, distribution_id, intensity, variance,
     selection_distribution_id, selection_mean, selection_variance)
VALUES
    (1, 3, 2.2, 1.0, 4, 1.20, 0.16),
    (2, 3, 3.2, 1.0, 4, 1.25, 0.16),
    (3, 3, 4.0, 1.0, 4, 2.00, 0.36),
    (4, 3, 2.8, 1.0, 4, 1.20, 0.16),
    (5, 3, 4.0, 1.0, 4, 1.30, 0.16),
    (6, 3, 5.0, 1.0, 4, 1.15, 0.16);

-- Пункты: expected_value = среднее время обработки (мин), эксп.
INSERT INTO processing_points (point_id, distribution_id, expected_value, variance, channels) VALUES
    (11, 3, 1.0, 0.5, 1),
    (12, 3, 1.2, 0.5, 1),
    (13, 3, 1.4, 0.7, 1),
    (14, 3, 1.1, 0.5, 1),
    (15, 3, 1.5, 0.7, 1),
    (16, 3, 1.0, 0.5, 1),
    (21, 3, 1.5, 1.0, 2),   -- Север: умеренная загрузка
    (22, 3, 1.6, 1.0, 1),   -- Юг: узкое место, заметная очередь
    (100, 3, 1.1, 0.8, 3);  -- ЦПОД: резерв пропускной способности

-- Группы наблюдения (90 объектов). Короткий срок актуальности приоритетной
-- группы делает на графиках заметными потери и влияние очередей.
INSERT INTO group_objects
    (group_id, group_name, start_object_id, end_object_id,
     lifetime_info_distribution, lifetime_info_mean, lifetime_info_variance)
VALUES
    (1, 'Воздушные объекты', 1001, 1040, 1, 12.0, 0.0),
    (2, 'Наземные объекты', 2001, 2035, 1, 20.0, 0.0),
    (3, 'Приоритетные объекты', 3001, 3015, 1, 4.0, 0.0);

-- Синхронизация SERIAL-последовательностей с явными id.
INSERT INTO sensor_group_choices (sensor_id, group_position, group_id) VALUES
    (1, 1, 1), (1, 2, 3),
    (2, 1, 2), (2, 2, 3),
    (3, 1, 1), (3, 2, 2), (3, 3, 3),
    (4, 1, 1), (4, 2, 3),
    (5, 1, 2), (5, 2, 3),
    (6, 1, 3), (6, 2, 1), (6, 3, 2);

SELECT setval('distributions_distribution_id_seq', (SELECT MAX(distribution_id) FROM distributions));
SELECT setval('action_codes_action_id_seq', (SELECT MAX(action_id) FROM action_codes));
SELECT setval('node_types_node_type_id_seq', (SELECT MAX(node_type_id) FROM node_types));
SELECT setval('nodes_node_id_seq', (SELECT MAX(node_id) FROM nodes));
SELECT setval('group_objects_group_id_seq', (SELECT MAX(group_id) FROM group_objects));
