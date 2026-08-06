"""项目配置。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "models"
SCRIPTS_DIR = ROOT / "scripts"

DATA_DIR.mkdir(exist_ok=True)
MODEL_DIR.mkdir(exist_ok=True)

NEWS_POOL_FILE = DATA_DIR / "news_pool.json"

# 双库 PostgreSQL 连接配置
# 产品库：存储新闻产品信息
PRODUCT_DATABASE_URL = os.getenv(
    "PRODUCT_DATABASE_URL",
    f"sqlite:///{DATA_DIR / 'news_rec.db'}"
)
# 行为库：存储用户行为记录和推荐结果
ACTION_DATABASE_URL = os.getenv(
    "ACTION_DATABASE_URL",
    f"sqlite:///{DATA_DIR / 'news_rec.db'}"
)

# 兼容旧版单库配置（如果未配置双库则回退）
DEFAULT_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    ACTION_DATABASE_URL,
)

# 推荐默认参数
DEFAULT_TOP_K = 10
DEFAULT_RECENT_DAYS = 7  # 推荐时默认读取最近 7 天的行为
TRAIN_TEST_SPLIT_DAYS = 7  # 最近 7 天作为测试集

# 行为权重与采样
ACTION_TYPES = ["浏览", "下载", "搜索"]
ACTION_WEIGHT = {"浏览": 1.0, "下载": 2.0, "搜索": 0.6}

# 推荐结果写入配置
SAVE_RECOMMENDATIONS = os.getenv("SAVE_RECOMMENDATIONS", "1") == "1"
