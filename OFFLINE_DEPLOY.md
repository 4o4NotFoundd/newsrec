# 新闻推荐系统 - 离线服务器部署完整教程

> 本教程面向需要在**无互联网访问的 x86_64 服务器**上部署新闻推荐系统的场景。
> 所有依赖、源码、模型产物已打包在 `offline-package/` 目录中。
> 本版本采用**双库 PostgreSQL 架构**：A 库存 product 表，B 库存 action 表和 recommend 表。

---

## 一、部署包内容

将 `offline-package/` 拷贝到离线服务器后，结构如下：

```
offline-package/
├── newsrec-latest.tar          # Docker 镜像包（约 464MB）
├── newsrec-src/                # 源码与配置文件
│   ├── Dockerfile
│   ├── docker-compose.yml      # app 使用 image 方式启动
│   ├── requirements.txt
│   ├── .env.production         # 生产环境配置模板
│   ├── .env.example
│   ├── src/                    # Python 业务代码
│   ├── scripts/                # 初始化/训练/部署脚本
│   ├── data/                   # 本地缓存数据
│   ├── models/                 # 预训练模型产物
│   └── README.md / OFFLINE_DEPLOY.md / GITHUB_ACTIONS_BUILD.md
├── wheels/                     # x86_64 / Python 3.9 离线 pip 依赖
├── OFFLINE_DEPLOY.md           # 本文件
├── GITHUB_ACTIONS_BUILD.md     # 镜像构建说明
└── README.md
```

---

## 二、离线服务器环境要求

| 项目 | 要求 |
|------|------|
| 架构 | x86_64 / amd64 |
| 操作系统 | Linux（推荐 Ubuntu 20.04+ / CentOS 7+） |
| Python | 3.9（如用 pip 离线安装方式） |
| Docker | 20.10+（如用 Docker 方式） |
| Docker Compose | 2.0+（如用 Docker 方式） |
| 内存 | ≥2GB |
| 磁盘 | ≥2GB 可用空间 |
| 数据库 | PostgreSQL 12+（Docker 方式会自动启动 PG） |

---

## 三、部署方式一：Docker（推荐）

### 3.1 前置检查

```bash
docker --version
docker compose version
```

### 3.2 加载镜像

```bash
cd offline-package
docker load -i newsrec-latest.tar
```

查看镜像：

```bash
docker images | grep newsrec
```

### 3.3 配置环境变量

```bash
cd newsrec-src
cp .env.production .env
```

编辑 `.env`：

```bash
# A 库：product 表（新闻产品）
PRODUCT_DATABASE_URL=postgresql://postgres:postgres@db:5432/newsrec_a

# B 库：action 表（用户行为）+ recommend 表（推荐结果）
ACTION_DATABASE_URL=postgresql://postgres:postgres@db:5432/newsrec_b

# API 端口
PORT=5000

# 数据库为空时是否自动生成数据
AUTO_INIT_DATA=1

# 推荐结果是否自动写入 recommend 表
SAVE_RECOMMENDATIONS=1
```

如果 PostgreSQL 不在 Docker 内部而在其他主机，修改 `db` 主机名和端口。

### 3.4 启动服务

```bash
cd offline-package/newsrec-src
docker compose up -d
```

### 3.5 查看日志

```bash
docker compose logs -f app
```

首次启动会自动：
1. 创建 `newsrec_a` 和 `newsrec_b` 两个数据库
2. 分别创建 `product`、`action`、`recommend` 表
3. 若数据库为空且 `AUTO_INIT_DATA=1`，生成合成数据
4. 若模型产物不存在，自动训练
5. 启动 gunicorn API，监听 `0.0.0.0:5000`

### 3.6 验证部署

```bash
# 健康检查
curl -s http://127.0.0.1:5000/health

# 单用户推荐
curl -s -X POST http://127.0.0.1:5000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"user_name":"user_001","top_k":10}'

# 批量推荐并写入 recommend 表
curl -s -X POST http://127.0.0.1:5000/recommend/batch \
  -H 'Content-Type: application/json' \
  -d '{"users":["user_001","user_002"],"top_k":5}'

# 为所有用户生成推荐
curl -s -X POST http://127.0.0.1:5000/recommend/generate \
  -H 'Content-Type: application/json' \
  -d '{"top_k":10}'
```

---

## 四、部署方式二：pip 离线安装（无 Docker）

### 4.1 前置检查

```bash
python3 --version    # 需要 3.9
python3 -m pip --version
```

### 4.2 一键部署

```bash
cd offline-package/newsrec-src
cp .env.production .env
# 修改 .env 中的数据库连接为实际 PG 地址

bash scripts/deploy_offline.sh
```

该脚本会自动完成：
1. 创建 Python 虚拟环境 `venv/`
2. 从 `../wheels/` 离线安装所有依赖
3. 若 action 表为空，自动生成合成数据
4. 若模型产物不存在，自动训练
5. 启动 gunicorn API 服务

### 4.3 后续启动

```bash
bash scripts/start_api.sh
```

### 4.4 环境检查

```bash
bash scripts/check_env.sh
```

---

## 五、数据库说明

### 5.1 Docker 方式自动建库建表

`entrypoint.sh` 会自动：
- 创建 `newsrec_a` 和 `newsrec_b` 数据库
- 在 `newsrec_a` 创建 `product` 表
- 在 `newsrec_b` 创建 `action` 和 `recommend` 表

### 5.2 已有 PostgreSQL 时的表结构

如果服务器已有 PG，需手动建库建表：

```bash
# 创建数据库
psql -U postgres -c "CREATE DATABASE newsrec_a;"
psql -U postgres -c "CREATE DATABASE newsrec_b;"

# 建表
psql -U postgres -d newsrec_a -f scripts/init_product_db.sql
psql -U postgres -d newsrec_b -f scripts/init_action_db.sql
```

### 5.3 表结构

详见：
- [`scripts/init_product_db.sql`](scripts/init_product_db.sql)
- [`scripts/init_action_db.sql`](scripts/init_action_db.sql)

---

## 六、模型更新与重新训练

### 6.1 Docker 方式重新训练

```bash
cd offline-package/newsrec-src
docker compose exec app python -m src.train
```

### 6.2 pip 方式重新训练

```bash
cd offline-package/newsrec-src
source venv/bin/activate
python -m src.train
```

### 6.3 评估推荐效果

```bash
python -m src.evaluate
```

结果保存在 `models/evaluation_report.json`。

---

## 七、常见问题排查

### 7.1 Docker 方式

| 问题 | 排查方法 |
|------|----------|
| 服务起不来 | `docker compose logs -f app` 查看日志 |
| 数据库连接失败 | 检查 `.env` 中 `PRODUCT_DATABASE_URL` 和 `ACTION_DATABASE_URL` |
| 端口被占用 | 修改 `.env` 中的 `PORT` 和 `docker-compose.yml` 的端口映射 |
| 镜像加载失败 | 确认 `newsrec-latest.tar` 完整，重新 `docker load -i` |
| 提示 python:3.9-slim 不存在 | 已修复：本版本使用 `image: newsrec:latest`，不会再拉取基础镜像 |

### 7.2 pip 方式

| 问题 | 排查方法 |
|------|----------|
| 依赖安装失败 | 运行 `bash scripts/check_env.sh` 检查 wheels 完整性 |
| Python 版本不对 | 确保 Python 3.9；wheels 针对 cp39/manylinux2014_x86_64 |
| 模型产物缺失 | 运行 `python -m src.train` |
| action 表为空 | 运行 `python -m src.generate_data` |

---

## 八、API 接口速查

### 健康检查

```bash
GET /health
```

### 单用户推荐

```bash
POST /recommend
Content-Type: application/json

{"user_name": "user_001", "top_k": 10, "recent_days": 7, "save": true}
```

### 批量推荐

```bash
POST /recommend/batch
Content-Type: application/json

{"users": ["user_001", "user_002"], "top_k": 5, "recent_days": 7}
```

### 为所有用户生成推荐

```bash
POST /recommend/generate
Content-Type: application/json

{"top_k": 10, "recent_days": 7, "clear_existing": false}
```

### 列出用户

```bash
GET /users
```

---

## 九、重新构建镜像

如果修改了源码，需要重新构建镜像：

### 9.1 本地有 Docker

```bash
bash scripts/build_docker_image.sh
```

### 9.2 通过 GitHub Actions 免费构建

详见 [`GITHUB_ACTIONS_BUILD.md`](GITHUB_ACTIONS_BUILD.md)。

---

## 十、总结

1. **最简单路径**：把 `offline-package/` 拷到离线服务器，执行 `docker load -i newsrec-latest.tar` 和 `docker compose up -d`。
2. **无 Docker 路径**：执行 `bash scripts/deploy_offline.sh`。
3. 两种路径都会自动建库建表、初始化数据、训练模型、启动 API。
4. 本版本使用 **image 方式启动**，离线服务器不会再尝试拉取 `python:3.9-slim`。
5. 全部材料已就绪，离线服务器无需联网。

如有问题，先运行 `bash scripts/check_env.sh`（pip 方式）或 `docker compose logs -f app`（Docker 方式）查看详细信息。
