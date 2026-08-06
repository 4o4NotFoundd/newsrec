# 新闻推荐系统（离线部署版 / 双库架构）

基于用户行为数据的内容推荐系统，支持从 **PostgreSQL 双库**读取新闻产品和用户行为，实时生成推荐结果并写入推荐表。

## 目录结构

```
.
├── data/                    # 本地数据目录
├── src/
│   ├── config.py            # 配置常量
│   ├── database.py          # 双库数据库连接（PG / SQLite）
│   ├── generate_data.py     # 生成合成产品/行为数据
│   ├── recommend.py         # 推荐算法核心
│   ├── train.py             # 训练入口
│   ├── evaluate.py          # 推荐准确性评估
│   └── api.py               # Flask 推荐 API
├── scripts/
│   ├── init_product_db.sql  # product 库表初始化
│   ├── init_action_db.sql   # action/recommend 库表初始化
│   ├── entrypoint.sh        # Docker 启动入口
│   ├── train.sh             # 训练脚本
│   ├── evaluate.sh          # 评估脚本
│   ├── deploy_offline.sh    # 非 Docker 离线部署脚本
│   └── download_wheels.sh   # 离线依赖下载脚本
├── models/                  # 模型产物
├── requirements.txt         # Python 依赖
├── Dockerfile               # 服务镜像
├── docker-compose.yml       # 本地/离线一键编排
├── OFFLINE_DEPLOY.md        # 离线服务器部署完整教程
├── ALGORITHM_DEBUG.md       # 算法调试指南
└── README.md
```

## 数据模型

### A 库 product 表（新闻产品）

| 字段 | 说明 |
|------|------|
| `dataId` | 产品唯一 ID |
| `dataName` | 产品名称/新闻标题 |
| `meta` | JSONB，包含 `tag`/`target`/`equipment`/`area`/`keyword` |
| `productTime` | 发布时间 |
| `localPath` | 本地路径 |

### B 库 action 表（用户行为）

| 字段 | 说明 |
|------|------|
| `id` | 行为 ID |
| `user_name` | 用户名 |
| `outer_text` | 交互元素名称，如新闻标题 |
| `action_type` | 行为类型：浏览/点击/下载/搜索/输入 |
| `start_time` | 行为开始时间 |
| `end_time` | 行为结束时间 |
| `duration` | 行为持续时长（秒） |

### B 库 recommend 表（推荐结果）

| 字段 | 说明 |
|------|------|
| `id` | 推荐记录 ID |
| `user_name` | 用户名 |
| `dataId` | 推荐产品 ID |
| `dataName` | 推荐产品名称 |
| `meta` | 产品 meta 信息 |
| `productTime` | 产品发布时间 |
| `localPath` | 本地路径 |
| `recommendReason` | 推荐原因 |
| `score` | 推荐分数 |
| `created_at` | 推荐生成时间 |

## 推荐算法说明

1. **内容向量化（离线预训练）**：从 product 表读取新闻，将 `dataName + meta(tag/target/equipment/area/keyword)` 用 `TfidfVectorizer(analyzer='char_wb')` 转为向量。
2. **实时用户画像**：推荐时从 action 表读取该用户最近 N 天行为，按行为权重和停留时长加权，实时生成兴趣向量。
3. **相似推荐**：计算用户向量与候选新闻向量的余弦相似度，排除已交互过的新闻，返回 Top-K。
4. **结果写入**：推荐结果自动写入 B 库 recommend 表。
5. **冷启动兜底**：新用户或数据不足时，用历史热门新闻补满推荐列表。

## 快速开始（本地无 PG 也可验证）

```bash
# 1. 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 生成合成数据
python -m src.generate_data

# 4. 训练模型
python -m src.train

# 5. 评估推荐准确性
python -m src.evaluate

# 6. 启动 API
python -m src.api
```

## 环境变量

```bash
# 产品库（新闻 product 表）
export PRODUCT_DATABASE_URL="postgresql://用户名:密码@host:5432/newsrec_a"

# 行为库（action 表 + recommend 表）
export ACTION_DATABASE_URL="postgresql://用户名:密码@host:5432/newsrec_b"

# API 端口
export PORT=5000

# 数据库为空时是否自动生成数据
export AUTO_INIT_DATA=1

# 推荐结果是否自动写入 recommend 表
export SAVE_RECOMMENDATIONS=1
```

## API 接口

启动后访问 `http://127.0.0.1:5000`。

- **健康检查**
  ```
  GET /health
  ```

- **单个用户推荐**
  ```
  POST /recommend
  Content-Type: application/json
  {"user_name": "user_001", "top_k": 10, "recent_days": 7, "save": true}
  ```

- **批量推荐并写入 recommend 表**
  ```
  POST /recommend/batch
  Content-Type: application/json
  {"users": ["user_001", "user_002"], "top_k": 5, "recent_days": 7}
  ```

- **为所有用户生成推荐**
  ```
  POST /recommend/generate
  Content-Type: application/json
  {"top_k": 10, "recent_days": 7, "clear_existing": false}
  ```

- **列出有行为的用户**
  ```
  GET /users
  ```

## 离线 x86 服务器部署

详见 [`OFFLINE_DEPLOY.md`](OFFLINE_DEPLOY.md)。

简要步骤：

```bash
cd offline-package
docker load -i newsrec-latest.tar
cd newsrec-src
cp .env.production .env
# 按需修改 .env
docker compose up -d
```

## 算法调试

详见 [`ALGORITHM_DEBUG.md`](ALGORITHM_DEBUG.md)。

## 评估指标

- **HitRate@K**：测试集中用户实际交互的新闻出现在 Top-K 推荐中的比例。
- **MRR@K**：命中位置的倒数排名均值。
- **Coverage**：推荐结果覆盖的候选新闻比例。
- **Diversity**：推荐列表去重后的物品占比。

## 依赖环境

- Python 3.9（离线 wheels 针对 cp39）
- PostgreSQL 12+（生产环境）
- Docker & Docker Compose（可选，推荐）

主要 Python 包见 [`requirements.txt`](requirements.txt)。
