"""推荐算法核心：预训练新闻向量 + 推荐时实时读取最近一段时间行为生成用户画像。"""
import json
import pickle
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import (
    DEFAULT_DATABASE_URL,
    MODEL_DIR,
    NEWS_POOL_FILE,
    ACTION_WEIGHT,
    DEFAULT_TOP_K,
    DEFAULT_RECENT_DAYS,
)
from src.database import get_connection, parse_db_url

# 只保留预训练且相对稳定的产物；用户画像实时计算
ARTIFACTS = {
    "vectorizer": MODEL_DIR / "vectorizer.pkl",
    "news_vectors": MODEL_DIR / "news_vectors.pkl",
    "news_titles": MODEL_DIR / "news_titles.pkl",
    "popularity": MODEL_DIR / "popularity.pkl",
}


def _feature_text(news_item):
    return f"{news_item['category']} {news_item['title']}"


def load_news_pool():
    with open(NEWS_POOL_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_behaviors(
    url: str = DEFAULT_DATABASE_URL,
    username: str = None,
    recent_days: int = None,
):
    """读取行为数据。可指定用户和最近 N 天。"""
    db_type, _ = parse_db_url(url)
    conn = get_connection(url)
    try:
        sql = "SELECT username, action_type, element, start_time, end_time, duration FROM behaviors"
        params = []
        conditions = []
        placeholder = "?" if db_type == "sqlite" else "%s"
        if username:
            conditions.append(f"username = {placeholder}")
            params.append(username)
        if recent_days is not None:
            cutoff = datetime.now() - timedelta(days=recent_days)
            conditions.append(f"start_time >= {placeholder}")
            params.append(cutoff)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY start_time"

        behaviors = pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()

    if not behaviors.empty:
        behaviors["start_time"] = pd.to_datetime(behaviors["start_time"])
        behaviors["end_time"] = pd.to_datetime(behaviors["end_time"])
    return behaviors


def build_news_vectors(news_pool):
    texts = [_feature_text(n) for n in news_pool]
    titles = [n["title"] for n in news_pool]
    # char_wb 对中文友好，不需要外部分词
    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
        min_df=1,
        max_df=1.0,
    )
    vectors = vectorizer.fit_transform(texts)
    return vectorizer, vectors, titles


def build_user_profile(
    user_behaviors: pd.DataFrame,
    vectorizer,
    news_vectors,
    news_titles,
):
    """根据一个用户的行为序列实时构建用户画像与已交互集合。"""
    title_to_idx = {t: i for i, t in enumerate(news_titles)}
    accum = None
    total_weight = 0.0
    user_seen = set()

    if user_behaviors.empty:
        return None, user_seen

    for _, row in user_behaviors.iterrows():
        action = row["action_type"]
        element = row["element"]
        duration = max(1, int(row["duration"]))
        weight = ACTION_WEIGHT.get(action, 0.5) * np.log1p(duration)

        if action in ("浏览", "下载"):
            user_seen.add(element)
            idx = title_to_idx.get(element)
            if idx is not None:
                vec = news_vectors[idx]
            else:
                # 未知标题直接向量化
                vec = vectorizer.transform([element])
        elif action == "搜索":
            vec = vectorizer.transform([element])
        else:
            continue

        if accum is None:
            accum = weight * vec
        else:
            accum = accum + weight * vec
        total_weight += weight

    if accum is None or total_weight <= 0:
        return None, user_seen

    profile = accum / total_weight
    # L2 归一化
    if hasattr(profile, "data"):
        norm = np.linalg.norm(profile.data)
    else:
        norm = np.linalg.norm(profile.toarray())
    if norm > 0:
        profile = profile / norm
    return profile, user_seen


def compute_popularity(behaviors: pd.DataFrame, news_titles):
    counts = (
        behaviors[behaviors["action_type"].isin(["浏览", "下载"])]
        .groupby("element")
        .size()
        .reindex(news_titles, fill_value=0)
        .sort_values(ascending=False)
    )
    return counts.index.tolist()


def recommend_for_user(
    username: str,
    user_behaviors: pd.DataFrame,
    vectorizer,
    news_vectors,
    news_titles: list,
    popularity: list,
    top_k: int = DEFAULT_TOP_K,
):
    profile, seen = build_user_profile(
        user_behaviors, vectorizer, news_vectors, news_titles
    )

    if profile is not None:
        scores = cosine_similarity(profile, news_vectors).flatten()
        # 排除已交互过的新闻
        for t in seen:
            if t in news_titles:
                scores[news_titles.index(t)] = -1.0
        top_idx = np.argsort(scores)[::-1][:top_k]
        recs = [{"title": news_titles[i], "score": float(round(scores[i], 4))} for i in top_idx if scores[i] > -0.5]
    else:
        recs = []

    # 冷启动/兜底：用热门新闻补满
    if len(recs) < top_k:
        existing = {r["title"] for r in recs}
        for t in popularity:
            if t not in existing and t not in seen:
                recs.append({"title": t, "score": None})
            if len(recs) >= top_k:
                break

    return recs[:top_k]


def train(url: str = DEFAULT_DATABASE_URL, artifacts: dict = ARTIFACTS):
    """预训练新闻向量与热门兜底列表。"""
    print("加载行为数据...")
    behaviors = load_behaviors(url)
    news_pool = load_news_pool()

    print(f"行为记录 {len(behaviors)} 条，候选新闻 {len(news_pool)} 条")
    print("构建新闻内容向量...")
    vectorizer, news_vectors, news_titles = build_news_vectors(news_pool)

    print("计算热门兜底...")
    popularity = compute_popularity(behaviors, news_titles)

    MODEL_DIR.mkdir(exist_ok=True)
    with open(artifacts["vectorizer"], "wb") as f:
        pickle.dump(vectorizer, f)
    with open(artifacts["news_vectors"], "wb") as f:
        pickle.dump(news_vectors, f)
    with open(artifacts["news_titles"], "wb") as f:
        pickle.dump(news_titles, f)
    with open(artifacts["popularity"], "wb") as f:
        pickle.dump(popularity, f)

    print(f"模型产物已保存到 {MODEL_DIR}")
    return {
        "vectorizer": vectorizer,
        "news_vectors": news_vectors,
        "news_titles": news_titles,
        "popularity": popularity,
    }


def load_artifacts(artifacts: dict = ARTIFACTS):
    loaded = {}
    for key, path in artifacts.items():
        with open(path, "rb") as f:
            loaded[key] = pickle.load(f)
    return loaded


def recommend(
    username: str,
    top_k: int = DEFAULT_TOP_K,
    recent_days: int = DEFAULT_RECENT_DAYS,
    artifacts: dict = None,
    url: str = DEFAULT_DATABASE_URL,
):
    """实时读取用户最近一段时间行为并推荐。"""
    if artifacts is None:
        artifacts = load_artifacts()

    user_behaviors = load_behaviors(
        url=url,
        username=username,
        recent_days=recent_days,
    )
    return recommend_for_user(
        username,
        user_behaviors,
        artifacts["vectorizer"],
        artifacts["news_vectors"],
        artifacts["news_titles"],
        artifacts["popularity"],
        top_k=top_k,
    )
