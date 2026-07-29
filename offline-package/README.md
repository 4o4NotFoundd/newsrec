# 新闻推荐系统离线部署包说明

生成时间：2026-07-29
部署包位置：`/Users/mac/Documents/96-AI/10-推荐/offline-package`

## 包内容

```
offline-package/
├── OFFLINE_DEPLOY.md          # 完整部署说明
├── newsrec-src/               # 完整源码与配置
│   ├── src/                   # Python 源码
│   ├── scripts/               # 部署/训练/评估脚本
│   ├── data/                  # 新闻池与示例 SQLite 数据
│   ├── models/                # 预训练模型产物
│   ├── wheels/  (实际在 ../wheels)
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── requirements.txt
│   ├── .env.example
│   ├── .env.production        # 生产环境配置模板
│   ├── README.md
│   └── OFFLINE_DEPLOY.md
└── wheels/                    # x86_64 / Python 3.9 离线依赖
```

## 快速部署步骤

### 方式一：Docker 部署（推荐，需离线服务器有 Docker）

```bash
cd offline-package
# 若已有 Docker 镜像包 newsrec-latest.tar，则加载
# docker load -i newsrec-latest.tar

cd newsrec-src
cp .env.production .env
# 按需修改 .env 中的数据库连接等配置
docker compose up -d
```

> 注意：`newsrec-latest.tar` 镜像需要在一台有 Docker 且有网络的环境中运行 `bash scripts/package_for_offline.sh` 生成后，再拷贝到离线服务器。

### 方式二：pip 离线安装（无 Docker）

```bash
cd offline-package/newsrec-src
cp .env.production .env
# 按需修改 .env

bash scripts/deploy_offline.sh
```

该脚本会自动完成：创建虚拟环境、离线安装依赖、初始化数据库、训练模型、启动 gunicorn。

后续仅启动 API：

```bash
bash scripts/start_api.sh
```

## 环境检查

```bash
cd offline-package/newsrec-src
WHEEL_DIR=../wheels bash scripts/check_env.sh
```

## 验证接口

```bash
curl -s http://127.0.0.1:5000/health

curl -s -X POST http://127.0.0.1:5000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"username":"user_001","top_k":10}'
```

## 已验证项

- [x] `requirements.txt` 中所有包均已有对应 wheel
- [x] 本地启动 API 并通过 `/health`、`/recommend` 测试
- [x] 模型产物、示例数据已包含在包内
- [x] 离线部署脚本、环境检查脚本可用

## 注意事项

- 目标服务器架构：x86_64 / amd64，Python 3.9
- 若目标 Python 版本不同，需重新执行 `scripts/download_wheels.sh`
- 默认使用 SQLite；连接 PostgreSQL 时修改 `.env` 中的 `DATABASE_URL`
- 模型产物随包提供，新闻池/行为数据变化后需重新训练
