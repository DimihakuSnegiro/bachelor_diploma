INSERT INTO distributions (distribution_name) VALUES
    ('deterministic'),
    ('uniform'),
    ('exponential'),
    ('normal');

INSERT INTO action_codes (action_name) VALUES
    ('detection'),
    ('waiting_in_queue'),
    ('start_processing'),
    ('end_processing'),
    ('expired_data_dropped');