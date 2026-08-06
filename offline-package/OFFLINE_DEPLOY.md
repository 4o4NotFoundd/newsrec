# 新闻推荐系统 - 离线服务器部署完整教程

> 本教程面向需要在**无互联网访问的 x86_64 服务器**上部署新闻推荐系统的场景。
> 所有依赖、源码、模型产物已打包在 `offline-package/` 目录中。

---

## 一、部署包内容

将 `offline-package/` 拷贝到离线服务器后，结构如下：

```
offline-package/
├── newsrec-latest.tar          # Docker 镜像包（约 464MB）
├── newsrec-src/                # 源码与配置文件
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── requirements.txt
│   ├── .env.production         # 生产环境配置模板
│   ├── .env.example
│   ├── src/                    # Python 业务代码
│   ├── scripts/                # 初始化/训练/部署脚本
│   ├── data/                   # 新闻池与 SQLite 数据
│   ├── models/                 # 预训练模型产物
│   └── README.md / OFFLINE_DEPLOY.md / GITHUB_ACTIONS_BUILD.md
├── wheels/                     # x86_64 / Python 3.9 离线 pip 依赖
├── OFFLINE_DEPLOY.md           # 本文件
├── GITHUB_ACTIONS_BUILD.md     # 镜像构建说明
└── README.md                   # 项目说明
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
| 数据库 | 可选 PostgreSQL 12+；无 PG 时默认 SQLite |

---

## 三、部署方式一：Docker（推荐，最简单）

### 3.1 前置检查

在离线服务器执行：

```bash
docker --version
docker compose version
```

确保都有版本号输出。

### 3.2 加载镜像

```bash
cd offline-package
docker load -i newsrec-latest.tar
```

加载成功后查看镜像：

```bash
docker images | grep newsrec
```

应看到 `newsrec:latest`。

### 3.3 配置环境变量

```bash
cd newsrec-src
cp .env.production .env
```

编辑 `.env`，根据离线服务器实际情况修改：

```bash
# 方式 A：无 PostgreSQL，使用 SQLite（默认）
DATABASE_URL=sqlite:///./data/news_rec.db

# 方式 B：有 PostgreSQL，取消下面注释并修改连接信息
# DATABASE_URL=postgresql://用户名:密码@localhost:5432/newsrec

# API 端口
PORT=5000

# 数据库为空时是否自动生成数据
AUTO_INIT_DATA=1
```

### 3.4 启动服务

#### 3.4.1 使用 SQLite（无 PG）

直接启动 app 容器即可：

```bash
cd offline-package/newsrec-src
# 修改 docker-compose.yml，注释掉 db 服务（或直接用下面命令）
docker compose up -d app
```

> 默认 `docker-compose.yml` 包含 PG 服务。若使用 SQLite，建议先编辑 `docker-compose.yml`：
> - 删除 `db` 服务
> - 删除 `app.depends_on`
> - 将 `app.environment.DATABASE_URL` 改为 `sqlite:///./data/news_rec.db`

#### 3.4.2 使用 PostgreSQL

先确保 PG 已安装并执行过建表脚本：

```bash
psql -U postgres -d newsrec -f scripts/init_db.sql
```

然后启动：

```bash
cd offline-package/newsrec-src
docker compose up -d
```

### 3.5 查看日志

```bash
cd offline-package/newsrec-src
docker compose logs -f app
```

首次启动会自动：
1. 等待数据库就绪
2. 若数据库为空且 `AUTO_INIT_DATA=1`，生成 1000 条行为数据
3. 若模型产物不存在，自动训练
4. 启动 gunicorn API，监听 `0.0.0.0:5000`

### 3.6 验证部署

```bash
# 健康检查
curl -s http://127.0.0.1:5000/health

# 单用户推荐
curl -s -X POST http://127.0.0.1:5000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"username":"user_001","top_k":10}'

# 批量推荐
curl -s -X POST http://127.0.0.1:5000/recommend/batch \
  -H 'Content-Type: application/json' \
  -d '{"users":["user_001","user_002"],"top_k":5}'
```

---

## 四、部署方式二：pip 离线安装（无 Docker）

适用于离线服务器不能安装 Docker 的场景。

### 4.1 前置检查

```bash
python3 --version    # 需要 3.9
python3 -m pip --version
```

### 4.2 一键部署

```bash
cd offline-package/newsrec-src
cp .env.production .env
# 按需修改 .env

bash scripts/deploy_offline.sh
```

该脚本会自动完成：
1. 创建 Python 虚拟环境 `venv/`
2. 从 `../wheels/` 离线安装所有依赖
3. 若数据库为空，自动生成 1000 条行为数据
4. 若模型产物不存在，自动训练
5. 启动 gunicorn API 服务

### 4.3 后续启动

如果只需要启动 API（依赖已安装、数据已准备）：

```bash
bash scripts/start_api.sh
```

### 4.4 环境检查

```bash
bash scripts/check_env.sh
```

---

## 五、配置文件说明

### 5.1 `.env` 关键项

| 变量 | 说明 | 示例 |
|------|------|------|
| `DATABASE_URL` | 数据库连接字符串 | `sqlite:///./data/news_rec.db` 或 `postgresql://...` |
| `PORT` | API 监听端口 | `5000` |
| `AUTO_INIT_DATA` | 数据库为空时自动生成数据 | `1` 或 `0` |

### 5.2 使用 PostgreSQL 时的额外步骤

1. 安装并启动 PostgreSQL
2. 创建数据库：`CREATE DATABASE newsrec;`
3. 执行建表脚本：`psql -U postgres -d newsrec -f scripts/init_db.sql`
4. 修改 `.env` 中的 `DATABASE_URL`
5. 手动生成数据：`python -m src.generate_data`
6. 训练模型：`python -m src.train`
7. 启动服务

---

## 六、模型更新与重新训练

新闻向量模型通常不需要频繁训练。只有当**新闻池/类目发生较大变化**时才需要重新训练。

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
| 数据库连接失败 | 检查 `.env` 中 `DATABASE_URL`；确保 PG 已建表 |
| 端口被占用 | 修改 `.env` 中的 `PORT` 和 `docker-compose.yml` 的端口映射 |
| 镜像加载失败 | 确认 `newsrec-latest.tar` 完整（约 464MB），重新 `docker load -i` |

### 7.2 pip 方式

| 问题 | 排查方法 |
|------|----------|
| 依赖安装失败 | 运行 `bash scripts/check_env.sh` 检查 wheels 完整性 |
| Python 版本不对 | 确保 Python 3.9；wheels 针对 cp39/manylinux2014_x86_64 |
| 模型产物缺失 | 运行 `python -m src.train` |
| 数据库为空 | 运行 `python -m src.generate_data` |

### 7.3 网络与下载

本部署包已包含所有依赖和镜像，离线服务器**不需要联网**。

如果未来需要重新构建 `newsrec-latest.tar`：

1. 在有 Docker 有网的机器上：
   ```bash
   cd newsrec-src
   bash scripts/build_docker_image.sh
   ```
2. 或通过 GitHub Actions 免费构建，详见 [`GITHUB_ACTIONS_BUILD.md`](GITHUB_ACTIONS_BUILD.md)。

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

{"username": "user_001", "top_k": 10, "recent_days": 7}
```

### 批量推荐

```bash
POST /recommend/batch
Content-Type: application/json

{"users": ["user_001", "user_002"], "top_k": 5, "recent_days": 7}
```

---

## 九、总结

1. **最简单路径**：把 `offline-package/` 拷到离线服务器，执行 `docker load -i newsrec-latest.tar`，然后 `docker compose up -d`。
2. **无 Docker 路径**：执行 `bash scripts/deploy_offline.sh`。
3. 两种路径都会自动初始化数据、训练模型、启动 API。
4. 全部材料已就绪，离线服务器无需联网。

如有问题，先运行 `bash scripts/check_env.sh`（pip 方式）或 `docker compose logs -f app`（Docker 方式）查看详细信息。






两种部署方式
方式一：Docker（推荐）
把 offline-package/ 拷到离线服务器：

cd offline-package
docker load -i newsrec-latest.tar
cd newsrec-src
cp .env.production .env
# 按需修改 .env
docker compose up -d
方式二：无 Docker，pip 离线安装
cd offline-package/newsrec-src
cp .env.production .env
bash scripts/deploy_offline.sh
两种方式都会自动建表、生成数据、训练模型、启动 API。

验证
启动后访问：

curl -s http://127.0.0.1:5000/health
curl -s -X POST http://127.0.0.1:5000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"username":"user_001","top_k":10}'
详细步骤、PG 配置、故障排查见 offline-package/OFFLINE_DEPLOY.md。
