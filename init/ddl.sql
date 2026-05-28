CREATE TABLE distributions (
    distribution_id SERIAL PRIMARY KEY,
    distribution_name VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE action_codes (
    action_id SMALLSERIAL PRIMARY KEY,
    action_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE nodes (
    node_id SERIAL PRIMARY KEY,
    node_type VARCHAR(50) NOT NULL
);

CREATE TABLE paths (
    path_id SERIAL PRIMARY KEY,

    source_id INT NOT NULL,
    target_id INT NOT NULL,

    CONSTRAINT fk_paths_source
        FOREIGN KEY (source_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_paths_target
        FOREIGN KEY (target_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE
);

CREATE TABLE group_objects (
    group_id SERIAL PRIMARY KEY,

    group_name VARCHAR(255) NOT NULL,

    start_object_id INT,
    end_object_id INT,

    lifetime_info_distribution INT,
    lifetime_info_mean DOUBLE PRECISION NOT NULL,
    lifetime_info_variance DOUBLE PRECISION NOT NULL,

    CONSTRAINT fk_group_start_object
        FOREIGN KEY (start_object_id)
        REFERENCES nodes(node_id),

    CONSTRAINT fk_group_end_object
        FOREIGN KEY (end_object_id)
        REFERENCES nodes(node_id),

    CONSTRAINT fk_group_distribution
        FOREIGN KEY (lifetime_info_distribution)
        REFERENCES distributions(distribution_id)
);

CREATE TABLE sensors (
    sensor_id INT PRIMARY KEY,

    sensor_name VARCHAR(255) NOT NULL,

    distribution_id INT,
    intensity DOUBLE PRECISION NOT NULL,
    variance DOUBLE PRECISION NOT NULL,

    CONSTRAINT fk_sensor_node
        FOREIGN KEY (sensor_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_sensor_distribution
        FOREIGN KEY (distribution_id)
        REFERENCES distributions(distribution_id)
);

CREATE TABLE processing_points (
    point_id INT PRIMARY KEY,

    point_name VARCHAR(255) NOT NULL,

    distribution_id INT,
    expected_value DOUBLE PRECISION NOT NULL,
    variance DOUBLE PRECISION NOT NULL,
    channels INT NOT NULL,

    CONSTRAINT fk_processing_node
        FOREIGN KEY (point_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_processing_distribution
        FOREIGN KEY (distribution_id)
        REFERENCES distributions(distribution_id)
);

CREATE TABLE messages (
    message_id BIGSERIAL PRIMARY KEY,

    group_id INT NOT NULL,
    object_id INT NOT NULL,
    sensor_id INT NOT NULL,

    trigger_number INT NOT NULL,

    detection_time TIMESTAMP NOT NULL,
    relevance_time TIMESTAMP NOT NULL,

    CONSTRAINT fk_message_group
        FOREIGN KEY (group_id)
        REFERENCES group_objects(group_id),

    CONSTRAINT fk_message_sensor
        FOREIGN KEY (sensor_id)
        REFERENCES sensors(sensor_id),

    CONSTRAINT uq_message_task
        UNIQUE (group_id, object_id, sensor_id, trigger_number)
);

CREATE TABLE message_events (
    event_id BIGSERIAL PRIMARY KEY,

    message_id BIGINT NOT NULL,

    source_id INT,
    location_point_id INT NOT NULL,
    action_id SMALLINT NOT NULL,

    action_time TIMESTAMP NOT NULL,

    CONSTRAINT fk_event_message
        FOREIGN KEY (message_id)
        REFERENCES messages(message_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_event_source
        FOREIGN KEY (source_id)
        REFERENCES nodes(node_id),

    CONSTRAINT fk_event_location
        FOREIGN KEY (location_point_id)
        REFERENCES nodes(node_id),

    CONSTRAINT fk_event_action
        FOREIGN KEY (action_id)
        REFERENCES action_codes(action_id)
);