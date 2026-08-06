-- 在 newsrec_a 数据库中执行：创建 product 表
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
