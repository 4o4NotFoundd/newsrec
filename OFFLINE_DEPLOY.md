# 新闻推荐系统 - 离线部署指南

## 离线服务器部署要求

- 目标架构：x86_64 / amd64
- Python：3.9（与 wheels 平台一致）
- 内存：建议 ≥2GB
- 磁盘：建议 ≥2GB 可用空间
- 数据库：可选 PostgreSQL 12+；无 PG 时默认使用 SQLite

## 部署包内容

```
newsrec-offline-package/
├── newsrec-latest.tar       # Docker 镜像（方案 A）
├── newsrec-src/             # 完整源码与编排文件
│   ├── docker-compose.yml
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   ├── .env.production      # 生产环境配置模板
│   ├── src/
│   ├── scripts/
│   ├── data/
│   ├── models/
│   └── README.md
└── wheels/                  # x86_64 / Python 3.9 离线依赖

```

## 部署方式

### 方式一：Docker 部署（推荐）

离线服务器需要有 Docker 和 Docker Compose。

#### 获取 `newsrec-latest.tar` 镜像包

如果 `offline-package/` 下还没有 `newsrec-latest.tar`，可通过以下任一方式获取：

**A. 在有 Docker 的有网机器本地构建**

```bash
cd newsrec-src
bash scripts/build_docker_image.sh
```

**B. 通过 GitHub Actions 免费构建（本机无 Docker 时推荐）**

1. 将本项目推送到 GitHub 仓库（`.github/workflows/build-docker-image.yml` 已包含在工作流中）。
2. 进入仓库 **Actions** → **Build Newsrec Docker Image** → **Run workflow**。
3. 等待构建完成，下载 artifact `newsrec-latest-tar`，解压得到 `offline-package/newsrec-latest.tar`。

详细步骤见 [`GITHUB_ACTIONS_BUILD.md`](GITHUB_ACTIONS_BUILD.md)。

#### 在离线服务器部署

```bash
cd offline-package
docker load -i newsrec-latest.tar
cd newsrec-src
cp .env.production .env
# 修改 .env 中的数据库连接等配置
docker compose up -d
```

### 方式二：直接 pip 离线安装

离线服务器有 Python 3.9，无 Docker。

```bash
cd newsrec-offline-package/newsrec-src
cp .env.production .env
# 按需修改 .env

bash scripts/deploy_offline.sh
```

该脚本会：
1. 创建 Python 虚拟环境
2. 从 `wheels/` 离线安装依赖
3. 初始化数据库（若为空则自动生成数据）
4. 训练模型（若产物不存在）
5. 启动 gunicorn API 服务

后续只需启动 API 时：

```bash
bash scripts/start_api.sh
```

## 验证部署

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

## 环境检查

```bash
cd newsrec-offline-package/newsrec-src
WHEEL_DIR=../wheels bash scripts/check_env.sh
```

## 重新训练

```bash
source venv/bin/activate
python -m src.train
```

## 连接 PostgreSQL

修改 `.env`：

```bash
DATABASE_URL=postgresql://用户名:密码@host:5432/数据库名
```

并确保 PG 中已执行 `scripts/init_db.sql` 建表。

## 注意事项

- `wheels/` 中的依赖针对 `manylinux2014_x86_64` + `cp39`；若目标 Python 版本不同，需在有网环境重新执行 `scripts/download_wheels.sh`。
- 模型产物（`models/*.pkl`）已随源码提供；如行为数据/新闻池变化，需重新训练。
- SQLite 模式数据保存在 `data/news_rec.db`。

## 有问题时

1. 运行 `bash scripts/check_env.sh` 检查依赖与产物完整性。
2. 查看 `data/` 和 `models/` 是否存在。
3. 查看 Docker 日志：`docker compose logs -f app`。
