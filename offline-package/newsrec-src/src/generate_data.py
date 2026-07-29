"""生成 1000 条合成用户行为数据并写入数据库。"""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from src.config import NEWS_POOL_FILE, ACTION_TYPES
from src.database import create_tables, insert_news, insert_behaviors

random.seed(42)

# 军事新闻主题类目与关键词
CATEGORIES = {
    "武器装备": ["航母", "战斗机", "导弹", "坦克", "无人机", "核潜艇", "驱逐舰", "高超音速武器", "雷达", "火炮"],
    "地区冲突": ["俄乌冲突", "中东局势", "朝鲜半岛", "台海", "南海", "印巴边境", "叙利亚", "阿富汗", "巴以冲突", "红海危机"],
    "军演训练": ["联合军演", "实弹演习", "登陆演练", "防空演习", "反恐演习", "海军远航", "空中加油", "野外驻训", "阅兵", "战备拉练"],
    "国防政策": ["军费预算", "兵役制度", "退役军人", "国防白皮书", "军民融合", "武器装备采购", "军事改革", "战区", "国防科技", "边防"],
    "军事历史": ["二战", "抗美援朝", "海湾战争", "诺曼底登陆", "珍珠港事件", "柏林墙", "越战", "冷战", "长征", "台儿庄战役"],
    "军事科技": ["隐形技术", "网络战", "电子战", "卫星导航", "激光武器", "人工智能作战", "量子通信", "军用机器人", "第六代战机", "电磁炮"],
    "国际军事": ["北约", "美军", "俄军", "解放军", "印军", "日本自卫队", "欧盟防务", "联合国维和", "军火贸易", "军事同盟"],
}

PREFIXES = ["最新：", "深度：", "快讯：", "战报：", "前线", "军方", "专家解读", "情报分析", "独家", "重磅"]
SUFFIXES = [
    "现场直击", "引发热议", "全面解析", "战局影响", "军情观察",
    "你需要知道的事", "政策解读", "未来展望", "实战应用", "战略风险提示"
]


def build_news_pool(count: int = 100):
    """生成候选新闻池并保存为 JSON。"""
    if NEWS_POOL_FILE.exists():
        with open(NEWS_POOL_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    pool = []
    cats = list(CATEGORIES.keys())
    idx = 0
    while len(pool) < count:
        cat = cats[idx % len(cats)]
        keyword = random.choice(CATEGORIES[cat])
        prefix = random.choice(PREFIXES)
        suffix = random.choice(SUFFIXES)
        title = f"{prefix}{keyword}{suffix}"
        if title not in {n["title"] for n in pool}:
            pool.append({
                "title": title,
                "category": cat,
                "summary": f"关于{keyword}的{suffix}。",
            })
            idx += 1

    with open(NEWS_POOL_FILE, "w", encoding="utf-8") as f:
        json.dump(pool, f, ensure_ascii=False, indent=2)
    return pool


def _random_time_within(days: int = 30):
    now = datetime.now().replace(microsecond=0)
    start = now - timedelta(days=days)
    delta = now - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def _duration_for(action: str):
    if action == "浏览":
        return random.randint(10, 300)
    if action == "下载":
        return random.randint(30, 600)
    return random.randint(5, 60)


def generate_behaviors(news_pool, n: int = 1000, user_count: int = 50):
    users = [f"user_{i:03d}" for i in range(1, user_count + 1)]
    cat_pool = list(CATEGORIES.keys())
    user_interests = {
        u: random.sample(cat_pool, k=random.randint(2, 3)) for u in users
    }

    title_by_cat = {}
    for item in news_pool:
        title_by_cat.setdefault(item["category"], []).append(item["title"])

    behaviors = []
    for _ in range(n):
        user = random.choice(users)
        action = random.choices(
            ACTION_TYPES, weights=[0.70, 0.15, 0.15], k=1
        )[0]
        interests = user_interests[user]

        if action == "搜索":
            cat = random.choice(interests) if random.random() < 0.85 else random.choice(cat_pool)
            keyword = random.choice(CATEGORIES[cat])
            query = f"{keyword} {random.choice(['最新', '解读', '分析', '推荐', '趋势'])}"
            element = query.strip()
        else:
            if random.random() < 0.80:
                cat = random.choice(interests)
            else:
                cat = random.choice(cat_pool)
            element = random.choice(title_by_cat[cat])

        duration = _duration_for(action)
        start = _random_time_within(30)
        end = start + timedelta(seconds=duration)
        behaviors.append({
            "username": user,
            "action_type": action,
            "element": element,
            "start_time": start,
            "end_time": end,
            "duration": duration,
        })

    # 按时间排序，更符合真实日志
    behaviors.sort(key=lambda x: x["start_time"])
    return behaviors, user_interests


def main():
    print("生成候选新闻池...")
    news_pool = build_news_pool(100)

    print("创建数据库表...")
    create_tables()

    print("写入新闻池...")
    insert_news(news_pool)

    print("生成 1000 条行为数据...")
    behaviors, interests = generate_behaviors(news_pool, n=1000)

    print(f"生成用户 {len(interests)} 位，行为 {len(behaviors)} 条，写入数据库...")
    insert_behaviors(behaviors)
    print("完成。")


if __name__ == "__main__":
    main()
