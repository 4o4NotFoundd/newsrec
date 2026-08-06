-- 初始化双库结构
-- 此脚本在 postgres 默认库执行，创建 newsrec_a 和 newsrec_b 两个业务库

CREATE DATABASE IF NOT EXISTS newsrec_a;
CREATE DATABASE IF NOT EXISTS newsrec_b;

\c newsrec_a;

CREATE TABLE IF NOT EXISTS product (
    dataId TEXT PRIMARY KEY,
    dataName TEXT NOT NULL,
    meta JSONB,
    productTime TIMESTAMP,
    localPath TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_product_name ON product(dataName);
CREATE INDEX IF NOT EXISTS idx_product_time ON product(productTime);

\c newsrec_b;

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
