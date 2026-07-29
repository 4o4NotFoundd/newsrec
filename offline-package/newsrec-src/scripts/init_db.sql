CREATE TABLE IF NOT EXISTS news (
    id SERIAL PRIMARY KEY,
    title TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS behaviors (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    action_type TEXT NOT NULL,
    element TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    duration INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_behaviors_user ON behaviors(username);
CREATE INDEX IF NOT EXISTS idx_behaviors_time ON behaviors(start_time);
