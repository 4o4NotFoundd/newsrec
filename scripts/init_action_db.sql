-- 在 newsrec_b 数据库中执行：创建 action 和 recommend 表
CREATE TABLE IF NOT EXISTS action (
    id SERIAL PRIMARY KEY,
    user_name TEXT NOT NULL,
    outer_text TEXT NOT NULL,
    action_type TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    duration INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_action_user ON action(user_name);
CREATE INDEX IF NOT EXISTS idx_action_time ON action(start_time);

CREATE TABLE IF NOT EXISTS recommend (
    id SERIAL PRIMARY KEY,
    user_name TEXT NOT NULL,
    dataId TEXT NOT NULL,
    dataName TEXT NOT NULL,
    meta JSONB,
    productTime TIMESTAMP,
    localPath TEXT,
    recommendReason TEXT,
    score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_recommend_user ON recommend(user_name);
CREATE INDEX IF NOT EXISTS idx_recommend_created ON recommend(created_at);
