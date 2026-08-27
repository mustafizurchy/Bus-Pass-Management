-- =========================================
--  BUS PASS / TICKET MANAGEMENT SYSTEM
--  All tables created automatically by app
-- =========================================

CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    mobile        VARCHAR(15)  NOT NULL UNIQUE,
    role          VARCHAR(20)  NOT NULL DEFAULT 'commuter',
    gender        VARCHAR(20)  DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS routes (
    route_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    route_number  VARCHAR(10)  NOT NULL UNIQUE,
    route_name    VARCHAR(100) NOT NULL,
    origin        VARCHAR(100) NOT NULL,
    destination   VARCHAR(100) NOT NULL,
    distance_km   REAL         NOT NULL,
    stops         TEXT         DEFAULT NULL,
    frequency_min INTEGER      NOT NULL,
    first_bus     VARCHAR(10)  NOT NULL,
    last_bus      VARCHAR(10)  NOT NULL,
    total_trips   INTEGER      DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME     DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS fare_rules (
    fare_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    pass_type     VARCHAR(30)  NOT NULL UNIQUE,
    duration_days INTEGER      NOT NULL,
    fare_amount   REAL         NOT NULL,
    per_km_rate   REAL         DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS passes (
    pass_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    pass_code   VARCHAR(20)  NOT NULL UNIQUE,
    user_id     INTEGER      NOT NULL,
    route_id    INTEGER      DEFAULT NULL,
    fare_id     INTEGER      NOT NULL,
    pass_type   VARCHAR(30)  NOT NULL,
    issue_date  DATE         NOT NULL,
    expiry_date DATE         NOT NULL,
    fare_paid   REAL         NOT NULL,
    status      VARCHAR(20)  NOT NULL DEFAULT 'Active',
    issued_by   INTEGER      NOT NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)   REFERENCES users(user_id),
    FOREIGN KEY (route_id)  REFERENCES routes(route_id) ON DELETE SET NULL,
    FOREIGN KEY (fare_id)   REFERENCES fare_rules(fare_id),
    FOREIGN KEY (issued_by) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_code      VARCHAR(20)  NOT NULL UNIQUE,
    user_id          INTEGER      DEFAULT NULL,
    route_id         INTEGER      NOT NULL,
    boarding_stop    VARCHAR(100) NOT NULL,
    destination_stop VARCHAR(100) NOT NULL,
    ticket_type      VARCHAR(30)  NOT NULL DEFAULT 'Single',
    passengers       INTEGER      NOT NULL DEFAULT 1,
    fare_per_person  REAL         NOT NULL,
    total_fare       REAL         NOT NULL,
    travel_date      DATE         NOT NULL,
    status           VARCHAR(20)  NOT NULL DEFAULT 'Active',
    issued_by        INTEGER      NOT NULL,
    issued_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)   REFERENCES users(user_id)  ON DELETE SET NULL,
    FOREIGN KEY (route_id)  REFERENCES routes(route_id),
    FOREIGN KEY (issued_by) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    txn_reference    VARCHAR(30)  NOT NULL UNIQUE,
    user_id          INTEGER      DEFAULT NULL,
    transaction_type VARCHAR(30)  NOT NULL,
    reference_id     INTEGER      NOT NULL,
    amount           REAL         NOT NULL,
    payment_method   VARCHAR(30)  NOT NULL,
    payment_status   VARCHAR(20)  NOT NULL DEFAULT 'Success',
    payment_date     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    remarks          VARCHAR(255) DEFAULT NULL,

    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- Default admin account (password set by app on first run)
INSERT OR IGNORE INTO users (user_id, full_name, email, password_hash, mobile, role)
VALUES (1, 'System Admin', 'admin@bussystem.in', 'CHANGEME', '9999999999', 'admin');

-- Default fare rules
INSERT OR IGNORE INTO fare_rules (fare_id, pass_type, duration_days, fare_amount, per_km_rate) VALUES
(1, 'Daily',      1,   30.00, 2.00),
(2, 'Weekly',     7,  160.00, 1.80),
(3, 'Monthly',   30,  580.00, 1.60),
(4, 'Quarterly', 90, 1500.00, 1.50),
(5, 'Annual',   365, 5200.00, 1.40);
