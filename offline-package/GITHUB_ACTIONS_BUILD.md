# 通过 GitHub Actions 免费构建 Docker 镜像

本机没有 Docker 时，可使用 GitHub Actions 免费构建 `newsrec-latest.tar`。

## 前提条件

1. 项目已推送到 GitHub 仓库。
2. 你有该仓库的写权限（或 fork 到自己账号下）。

## 使用步骤

### 1. 推送工作流文件

确保 `.github/workflows/build-docker-image.yml` 已提交到仓库 main 分支。

```bash
git add .github/workflows/build-docker-image.yml
git commit -m "Add GitHub Actions workflow to build Docker image"
git push origin main
```

### 2. 手动触发构建

进入 GitHub 仓库页面：

1. 点击顶部 **Actions** 标签
2. 左侧选择 **Build Newsrec Docker Image**
3. 点击右侧 **Run workflow** → 选择分支 main → 点击 **Run workflow**

### 3. 下载镜像 tar 包

等待工作流运行完成（约 3-5 分钟），在运行结果页面底部找到 **Artifacts** 区域：

- 下载 `newsrec-latest-tar`
- 解压后得到 `offline-package/newsrec-latest.tar`

### 4. 放入离线部署包

```bash
# 假设你已解压 artifact 到当前目录
cp offline-package/newsrec-latest.tar /path/to/your/offline-package/
```

这样离线部署包就齐全了：

```
offline-package/
├── newsrec-latest.tar     # Docker 镜像（GitHub Actions 构建）
├── newsrec-src/           # 源码与配置
└── wheels/                # 离线依赖
```

### 5. 在离线服务器部署

```bash
cd offline-package
docker load -i newsrec-latest.tar
cd newsrec-src
cp .env.production .env
# 按需修改 .env
docker compose up -d
```

## 工作流说明

`.github/workflows/build-docker-image.yml` 做了三件事：

1. 检出代码
2. 构建 Docker 镜像 `newsrec:latest`
3. 导出为 `offline-package/newsrec-latest.tar` 并上传为 artifact

artifact 默认保留 7 天，足够下载。

## 注意事项

- GitHub Actions 免费 runner 是 x86_64 架构，生成的镜像可直接用于 x86_64 离线服务器。
- 如果仓库是私有且对 Actions 分钟数敏感，建议只在需要时手动触发。
- 若公司网络限制无法访问 GitHub，可使用 Gitee、GitLab CI 或自建 Jenkins，工作流逻辑相同。
