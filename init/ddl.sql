CREATE TABLE distributions (
    distribution_id SERIAL PRIMARY KEY,
    distribution_name VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE action_codes (
    action_id SMALLSERIAL PRIMARY KEY,
    action_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE node_types (
    node_type_id SMALLSERIAL PRIMARY KEY,
    node_type_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE nodes (
    node_id SERIAL PRIMARY KEY,
    node_name VARCHAR(255) NOT NULL,
    node_type_id SMALLINT NOT NULL,
    next_node_id INT,

    CONSTRAINT fk_node_type
        FOREIGN KEY (node_type_id)
        REFERENCES node_types(node_type_id),

    CONSTRAINT fk_node_next
        FOREIGN KEY (next_node_id)
        REFERENCES nodes(node_id)
);

CREATE TABLE sensors (
    sensor_id INT PRIMARY KEY,
    distribution_id INT,
    intensity DOUBLE PRECISION NOT NULL,
    variance DOUBLE PRECISION NOT NULL,
    selection_distribution_id INT NOT NULL DEFAULT 1,
    selection_mean DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    selection_variance DOUBLE PRECISION NOT NULL DEFAULT 0.0,

    CONSTRAINT fk_sensor_node
        FOREIGN KEY (sensor_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_sensor_distribution
        FOREIGN KEY (distribution_id)
        REFERENCES distributions(distribution_id),

    CONSTRAINT fk_sensor_selection_distribution
        FOREIGN KEY (selection_distribution_id)
        REFERENCES distributions(distribution_id)
);

CREATE TABLE processing_points (
    point_id INT PRIMARY KEY,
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

CREATE TABLE group_objects (
    group_id SERIAL PRIMARY KEY,
    group_name VARCHAR(255) NOT NULL,

    start_object_id INT,
    end_object_id INT,

    lifetime_info_distribution INT,
    lifetime_info_mean DOUBLE PRECISION NOT NULL,
    lifetime_info_variance DOUBLE PRECISION NOT NULL,

    CONSTRAINT fk_group_distribution
        FOREIGN KEY (lifetime_info_distribution)
        REFERENCES distributions(distribution_id)
);

CREATE TABLE sensor_group_choices (
    sensor_id INT NOT NULL,
    group_position INT NOT NULL,
    group_id INT NOT NULL,

    CONSTRAINT pk_sensor_group_choices
        PRIMARY KEY (sensor_id, group_position),

    CONSTRAINT uq_sensor_group_choices_sensor_group
        UNIQUE (sensor_id, group_id),

    CONSTRAINT ck_sensor_group_choices_position_positive
        CHECK (group_position > 0),

    CONSTRAINT fk_sensor_group_choices_sensor
        FOREIGN KEY (sensor_id)
        REFERENCES sensors(sensor_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_sensor_group_choices_group
        FOREIGN KEY (group_id)
        REFERENCES group_objects(group_id)
        ON DELETE CASCADE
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

    node_id INT NOT NULL,
    action_id SMALLINT NOT NULL,
    action_time TIMESTAMP NOT NULL,

    CONSTRAINT fk_event_message
        FOREIGN KEY (message_id)
        REFERENCES messages(message_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_event_node
        FOREIGN KEY (node_id)
        REFERENCES nodes(node_id),

    CONSTRAINT fk_event_action
        FOREIGN KEY (action_id)
        REFERENCES action_codes(action_id)
);
