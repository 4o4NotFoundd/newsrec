"""生成合成产品数据和用户行为数据，写入双库结构。"""
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from src.config import NEWS_POOL_FILE, ACTION_TYPES, PRODUCT_DATABASE_URL, ACTION_DATABASE_URL
from src.database import create_tables, insert_actions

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

TAGS = ["装备", "冲突", "演习", "政策", "历史", "科技", "国际"]
EQUIPMENT = ["歼-20", "东风-41", "山东舰", "055驱逐舰", "无人机蜂群"]
AREAS = ["台海", "南海", "东海", "朝鲜半岛", "中东", "东欧"]
TARGETS = ["机场", "港口", "指挥中心", "雷达站", "弹药库"]

PREFIXES = ["最新：", "深度：", "快讯：", "战报：", "前线", "军方", "专家解读", "情报分析", "独家", "重磅"]
SUFFIXES = [
    "现场直击", "引发热议", "全面解析", "战局影响", "军情观察",
    "你需要知道的事", "政策解读", "未来展望", "实战应用", "战略风险提示"
]


def build_products(count: int = 100):
    """生成候选新闻产品并保存为 JSON。"""
    if NEWS_POOL_FILE.exists():
        with open(NEWS_POOL_FILE, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if cached and len(cached) >= count:
            return cached

    pool = []
    cats = list(CATEGORIES.keys())
    idx = 0
    while len(pool) < count:
        cat = cats[idx % len(cats)]
        keyword = random.choice(CATEGORIES[cat])
        prefix = random.choice(PREFIXES)
        suffix = random.choice(SUFFIXES)
        title = f"{prefix}{keyword}{suffix}"
        if title not in {n["dataName"] for n in pool}:
            product_time = (datetime.now() - timedelta(days=random.randint(0, 30))).replace(microsecond=0)
            pool.append({
                "dataId": str(uuid.uuid4()),
                "dataName": title,
                "meta": {
                    "tag": [cat, random.choice(TAGS)],
                    "target": random.sample(TARGETS, k=random.randint(1, 2)),
                    "equipment": random.sample(EQUIPMENT, k=random.randint(0, 2)),
                    "area": random.sample(AREAS, k=random.randint(1, 2)),
                    "keyword": [keyword],
                },
                "productTime": product_time.isoformat(),
                "localPath": f"/news/{uuid.uuid4().hex[:12]}.html",
            })
            idx += 1

    NEWS_POOL_FILE.parent.mkdir(exist_ok=True)
    with open(NEWS_POOL_FILE, "w", encoding="utf-8") as f:
        json.dump(pool, f, ensure_ascii=False, indent=2)
    return pool


def _random_time_within(days: int = 30):
    now = datetime.now().replace(microsecond=0)
    start = now - timedelta(days=days)
    delta = now - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def _duration_for(action: str):
    if action in ("浏览", "点击"):
        return random.randint(10, 300)
    if action == "下载":
        return random.randint(30, 600)
    return random.randint(5, 60)


def generate_actions(products, n: int = 1000, user_count: int = 50):
    users = [f"user_{i:03d}" for i in range(1, user_count + 1)]
    cat_pool = list(CATEGORIES.keys())
    user_interests = {
        u: random.sample(cat_pool, k=random.randint(2, 3)) for u in users
    }

    name_by_cat = {}
    for item in products:
        tags = item.get("meta", {}).get("tag", [])
        cat = tags[0] if tags else "其他"
        name_by_cat.setdefault(cat, []).append(item["dataName"])

    actions = []
    prev_time = {u: _random_time_within(30) for u in users}

    for _ in range(n):
        user = random.choice(users)
        action = random.choices(
            ACTION_TYPES, weights=[0.70, 0.15, 0.15], k=1
        )[0]
        # 将内部 action 类型映射为更真实的类型
        if action == "浏览":
            mapped_action = random.choice(["浏览", "点击"])
        elif action == "下载":
            mapped_action = "下载"
        else:
            mapped_action = random.choice(["搜索", "输入"])

        interests = user_interests[user]

        if mapped_action in ("搜索", "输入"):
            cat = random.choice(interests) if random.random() < 0.85 else random.choice(cat_pool)
            keyword = random.choice(CATEGORIES[cat])
            query = f"{keyword} {random.choice(['最新', '解读', '分析', '推荐', '趋势'])}"
            element = query.strip()
        else:
            if random.random() < 0.80:
                cat = random.choice(interests)
            else:
                cat = random.choice(cat_pool)
            element = random.choice(name_by_cat.get(cat, name_by_cat.get(random.choice(cat_pool), [])))

        duration = _duration_for(mapped_action)
        start = prev_time[user]
        end = start + timedelta(seconds=duration)
        prev_time[user] = end

        actions.append({
            "user_name": user,
            "outer_text": element,
            "action_type": mapped_action,
            "start_time": start,
            "end_time": end,
            "duration": duration,
        })

    actions.sort(key=lambda x: x["start_time"])
    return actions, user_interests


def insert_products(products, product_url: str = PRODUCT_DATABASE_URL):
    """批量写入 product 表。"""
    from src.database import get_connection
    db_type, _ = __import__("src.database", fromlist=["parse_db_url"]).parse_db_url(product_url)
    conn = get_connection(product_url)
    try:
        cur = conn.cursor()
        rows = [
            (p["dataId"], p["dataName"], json.dumps(p.get("meta", {}), ensure_ascii=False),
             p["productTime"], p["localPath"])
            for p in products
        ]
        if db_type == "postgres":
            from psycopg2.extras import execute_values
            execute_values(
                cur,
                """INSERT INTO product (dataId, dataName, meta, productTime, localPath)
                   VALUES %s ON CONFLICT (dataId) DO NOTHING""",
                rows,
            )
        else:
            cur.executemany(
                """INSERT OR IGNORE INTO product (dataId, dataName, meta, productTime, localPath)
                   VALUES (?, ?, ?, ?, ?)""",
                rows,
            )
        conn.commit()
    finally:
        conn.close()


def main():
    print("生成候选新闻产品...")
    products = build_products(100)

    print("创建数据库表...")
    create_tables(PRODUCT_DATABASE_URL, ACTION_DATABASE_URL)

    print(f"写入 {len(products)} 条产品数据...")
    insert_products(products)

    print("生成 1000 条用户行为数据...")
    actions, interests = generate_actions(products, n=1000)

    print(f"生成用户 {len(interests)} 位，行为 {len(actions)} 条，写入数据库...")
    insert_actions(actions, ACTION_DATABASE_URL)
    print("完成。")


if __name__ == "__main__":
    main()
