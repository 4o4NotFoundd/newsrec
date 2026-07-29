# 新闻推荐系统（离线部署版）

基于 1000 条用户行为数据的内容推荐系统，支持从 PostgreSQL 读取行为日志，给用户推荐符合兴趣的新闻，并可通过历史数据评估推荐准确性。

## 目录结构

```
.
├── data/                    # 数据目录（默认 SQLite、新闻池 JSON）
├── src/
│   ├── config.py            # 配置常量
│   ├── database.py          # 数据库连接（PG / SQLite）
│   ├── generate_data.py     # 生成 1000 条合成行为数据
│   ├── recommend.py         # 推荐算法核心
│   ├── train.py             # 训练入口
│   ├── evaluate.py          # 推荐准确性评估
│   └── api.py               # Flask 推荐 API
├── scripts/
│   ├── init_db.sql          # PG 表初始化
│   ├── entrypoint.sh        # Docker 启动入口
│   ├── generate_and_load.sh # 生成数据脚本
│   ├── train.sh             # 训练脚本
│   ├── evaluate.sh          # 评估脚本
│   └── download_wheels.sh   # 离线依赖下载脚本
├── models/                  # 模型产物（vectorizer、用户画像等）
├── requirements.txt         # Python 依赖
├── Dockerfile               # 服务镜像
├── docker-compose.yml       # 本地/离线一键编排
└── README.md
```

## 推荐算法说明

1. **内容向量化（离线预训练）**：将新闻标题 + 类目用 `TfidfVectorizer(analyzer='char_wb')` 转为向量，适配中文无需外部分词。模型产物只保存新闻向量与热门兜底列表。
2. **实时用户画像**：推荐时从数据库读取该用户最近一段时间（默认 7 天）的行为，按行为权重和停留时长加权，实时生成兴趣向量。
3. **相似推荐**：计算用户向量与候选新闻向量的余弦相似度，排除已交互过的新闻，返回 Top-K。
4. **冷启动兜底**：新用户或数据不足时，用历史热门新闻补满推荐列表。

> 无需每次手动训练模型：新闻向量模型可长期不变；只要数据库里有新行为，下一次推荐请求会实时使用最新行为。

## 快速开始（本地无 PG 也可验证）

```bash
# 1. 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 生成 1000 条行为数据（默认写入 SQLite data/news_rec.db）
python -m src.generate_data

# 4. 训练模型
python -m src.train

# 5. 评估推荐准确性
python -m src.evaluate

# 6. 启动 API
python -m src.api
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
  {"username": "user_001", "top_k": 10, "recent_days": 7}
  ```
  - `username`：必填，用户标识
  - `top_k`：可选，返回推荐数量，默认 10
  - `recent_days`：可选，读取最近 N 天行为，默认 7

- **批量推荐**
  ```
  POST /recommend/batch
  Content-Type: application/json
  {"users": ["user_001", "user_002"], "top_k": 5, "recent_days": 7}
  ```

## 连接 PostgreSQL

默认使用 SQLite。连接 PG 时设置环境变量：

```bash
export DATABASE_URL="postgresql://用户名:密码@host:5432/数据库名"
```

然后重新执行生成/训练/评估/启动。

## 离线 x86 服务器部署

### 方案 A：Docker 镜像（推荐）

在有网机器执行一键打包脚本（需要 Docker、rsync）：

```bash
bash scripts/package_for_offline.sh
```

这会在 `offline-package/` 下生成：
- `newsrec-latest.tar`：服务镜像
- `wheels/`：离线 pip 依赖
- `newsrec-src/`：完整源码与编排文件

将 `offline-package/` 拷贝到离线服务器后：

```bash
cd offline-package
docker load -i newsrec-latest.tar
cd newsrec-src
docker compose up -d
```

服务启动后会自动建表、生成数据、训练并监听 5000 端口。

### 方案 B：手动导出 Docker 镜像

1. 在有网机器构建并导出镜像：
   ```bash
   docker build -t newsrec:latest .
   docker save -o newsrec.tar newsrec:latest
   ```
2. 将 `newsrec.tar`、项目源码、`docker-compose.yml` 拷贝到离线服务器。
3. 在离线服务器加载镜像：
   ```bash
   docker load -i newsrec.tar
   docker compose up -d
   ```
4. 服务启动后会自动建表、生成数据、训练并监听 5000 端口。

### 方案 C：pip 离线安装

1. 在有网机器下载对应平台 wheel：
   ```bash
   # 默认 Python 3.9 / x86_64，可修改环境变量 PY_VERSION/PLATFORM
   bash scripts/download_wheels.sh
   ```
2. 将项目目录和 `wheels/` 拷贝到离线服务器。
3. 离线安装：
   ```bash
   pip install --no-index --find-links wheels -r requirements.txt
   ```
4. 配置 PG 连接后启动服务：
   ```bash
   export DATABASE_URL="postgresql://..."
   python -m src.generate_data
   python -m src.train
   gunicorn -w 2 -b 0.0.0.0:5000 src.api:app
   ```

## 评估指标

`src/evaluate.py` 按时间划分训练/测试集（默认最近 7 天为测试集），计算：

- **HitRate@K**：测试集中用户实际点击的新闻出现在 Top-K 推荐中的比例。
- **MRR@K**：命中位置的倒数排名均值。
- **Coverage**：推荐结果覆盖的候选新闻比例。
- **Diversity**：推荐列表去重后的物品占比。

报告保存于 `models/evaluation_report.json`。

## 重新训练

新闻向量模型只有在候选新闻池/类目发生较大变化时才需要重新训练。用户产生新行为后，**推荐服务会自动使用数据库中的最新行为**，无需重新训练。

需要重新训练时执行：

```bash
python -m src.train
```

API 会在下一次请求时重新加载模型产物；或在 Docker 中重启容器。

## 依赖环境

- Python 3.7+
- PostgreSQL 12+（可选，默认 SQLite）
- Docker & Docker Compose（可选）

主要 Python 包见 `requirements.txt`。
