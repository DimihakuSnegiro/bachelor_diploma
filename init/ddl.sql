CREATE TABLE distributions (
    distribution_id SERIAL PRIMARY KEY,
    distribution_name VARCHAR(255) NOT NULL
);

CREATE TABLE action_codes (
    action_id SERIAL PRIMARY KEY,
    action_name VARCHAR(255) NOT NULL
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
        REFERENCES nodes(node_id),

    CONSTRAINT fk_paths_target
        FOREIGN KEY (target_id)
        REFERENCES nodes(node_id)
);

CREATE TABLE group_objects (
    group_id SERIAL PRIMARY KEY,

    group_name VARCHAR(255) NOT NULL,

    start_object_id INT,
    end_object_id INT,

    lifetime_info_distribution INT,

    lifetime_info_mean FLOAT NOT NULL,
    lifetime_info_variance FLOAT NOT NULL,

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

    intensity FLOAT NOT NULL,
    variance FLOAT NOT NULL,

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

    expected_value FLOAT NOT NULL,
    variance FLOAT NOT NULL,

    channels INT NOT NULL,

    CONSTRAINT fk_processing_node
        FOREIGN KEY (point_id)
        REFERENCES nodes(node_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_processing_distribution
        FOREIGN KEY (distribution_id)
        REFERENCES distributions(distribution_id)
);