CREATE TABLE report_run (
    source VARCHAR(20) NOT NULL,
    run_id VARCHAR(80) NOT NULL,
    content_hash CHAR(64) NOT NULL,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (source,run_id)
);
CREATE TABLE report_partition (
    source VARCHAR(20) NOT NULL,
    paid_date DATE NOT NULL,
    run_id VARCHAR(80) NOT NULL,
    PRIMARY KEY (source,paid_date)
);
