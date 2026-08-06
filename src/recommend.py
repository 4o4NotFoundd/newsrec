"""推荐算法核心：预训练新闻向量 + 实时读取最近一段时间行为生成用户画像。"""
import json
import pickle
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import (
    PRODUCT_DATABASE_URL,
    ACTION_DATABASE_URL,
    MODEL_DIR,
    NEWS_POOL_FILE,
    ACTION_WEIGHT,
    DEFAULT_TOP_K,
    DEFAULT_RECENT_DAYS,
    SAVE_RECOMMENDATIONS,
)
from src.database import (
    load_products,
    load_actions,
    insert_recommendations,
    clear_recommendations,
)

# 预训练产物
ARTIFACTS = {
    "vectorizer": MODEL_DIR / "vectorizer.pkl",
    "news_vectors": MODEL_DIR / "news_vectors.pkl",
    "news_meta": MODEL_DIR / "news_meta.pkl",
    "popularity": MODEL_DIR / "popularity.pkl",
}


def _meta_to_text(meta: dict) -> str:
    """将 product 的 meta JSON 转换为特征文本。"""
    if not meta:
        return ""
    parts = []
    for key in ["tag", "target", "equipment", "area", "keyword"]:
        value = meta.get(key)
        if value is None:
            continue
        if isinstance(value, list):
            parts.extend([str(v) for v in value])
        else:
            parts.append(str(value))
    return " ".join(parts)


def _feature_text(product_item: dict) -> str:
    """构造新闻特征文本。"""
    name = product_item.get("dataName", "")
    meta_text = _meta_to_text(product_item.get("meta", {}))
    if meta_text:
        return f"{name} {meta_text}"
    return name


def _cache_news_pool(products_df: pd.DataFrame):
    """将 product 数据缓存为本地 JSON，便于调试和备用。"""
    records = []
    for _, row in products_df.iterrows():
        meta = row.get("meta", {})
        if isinstance(meta, str):
            meta = json.loads(meta) if meta else {}
        records.append({
            "dataId": row.get("dataId"),
            "dataName": row.get("dataName"),
            "meta": meta,
            "productTime": row.get("productTime").isoformat() if pd.notna(row.get("productTime")) else None,
            "localPath": row.get("localPath"),
        })
    NEWS_POOL_FILE.parent.mkdir(exist_ok=True)
    with open(NEWS_POOL_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def load_news_pool(product_url: str = PRODUCT_DATABASE_URL, use_cache: bool = False):
    """加载候选新闻池。
    默认从 product 表读取；use_cache=True 时从本地 JSON 读取。
    """
    if use_cache and NEWS_POOL_FILE.exists():
        with open(NEWS_POOL_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    df = load_products(product_url)
    if df.empty:
        if NEWS_POOL_FILE.exists():
            with open(NEWS_POOL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    records = []
    for _, row in df.iterrows():
        meta = row.get("meta", {})
        if isinstance(meta, str):
            meta = json.loads(meta) if meta else {}
        records.append({
            "dataId": row.get("dataId"),
            "dataName": row.get("dataName"),
            "meta": meta,
            "productTime": row.get("productTime"),
            "localPath": row.get("localPath"),
        })

    _cache_news_pool(df)
    return records


def load_behaviors(
    action_url: str = ACTION_DATABASE_URL,
    user_name: str = None,
    recent_days: int = None,
):
    """读取用户行为数据。"""
    return load_actions(action_url, user_name=user_name, recent_days=recent_days)


def build_news_vectors(news_pool):
    """构建新闻内容向量。"""
    texts = [_feature_text(n) for n in news_pool]
    meta_list = [n for n in news_pool]
    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
        min_df=1,
        max_df=1.0,
    )
    vectors = vectorizer.fit_transform(texts)
    return vectorizer, vectors, meta_list


def build_user_profile(
    user_behaviors: pd.DataFrame,
    vectorizer,
    news_vectors,
    news_meta: list,
):
    """根据用户行为序列实时构建用户画像。"""
    name_to_idx = {n["dataName"]: i for i, n in enumerate(news_meta) if n.get("dataName")}
    accum = None
    total_weight = 0.0
    user_seen = set()

    if user_behaviors.empty:
        return None, user_seen

    for _, row in user_behaviors.iterrows():
        action = row["action_type"]
        element = row["outer_text"]
        duration = max(1, int(row["duration"]))
        weight = ACTION_WEIGHT.get(action, 0.5) * np.log1p(duration)

        if action in ("浏览", "下载", "点击"):
            user_seen.add(element)
            idx = name_to_idx.get(element)
            if idx is not None:
                vec = news_vectors[idx]
            else:
                # 未匹配到 product，直接用文本向量化
                vec = vectorizer.transform([element])
        elif action in ("搜索", "输入"):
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
    if hasattr(profile, "data"):
        norm = np.linalg.norm(profile.data)
    else:
        norm = np.linalg.norm(profile.toarray())
    if norm > 0:
        profile = profile / norm
    return profile, user_seen


def compute_popularity(behaviors: pd.DataFrame, news_meta: list):
    """计算热门兜底列表，按交互次数排序。"""
    names = [n.get("dataName", "") for n in news_meta]
    counts = (
        behaviors[behaviors["action_type"].isin(["浏览", "下载", "点击"])]
        .groupby("outer_text")
        .size()
        .reindex(names, fill_value=0)
        .sort_values(ascending=False)
    )
    return counts.index.tolist()


def _build_recommend_reason(product: dict, trigger: str = None) -> str:
    """生成推荐原因说明。"""
    meta = product.get("meta", {})
    tags = meta.get("tag", [])
    targets = meta.get("target", [])

    reasons = []
    if tags:
        tag_str = ", ".join(tags) if isinstance(tags, list) else str(tags)
        reasons.append(f"标签：{tag_str}")
    if targets:
        target_str = ", ".join(targets) if isinstance(targets, list) else str(targets)
        reasons.append(f"目标：{target_str}")
    if trigger:
        reasons.append(f"基于您对[{trigger}]的兴趣")

    if reasons:
        return "；".join(reasons)
    return "热门推荐"


def recommend_for_user(
    user_name: str,
    user_behaviors: pd.DataFrame,
    vectorizer,
    news_vectors,
    news_meta: list,
    popularity: list,
    top_k: int = DEFAULT_TOP_K,
):
    """为一个用户生成推荐列表。"""
    profile, seen = build_user_profile(user_behaviors, vectorizer, news_vectors, news_meta)
    name_to_idx = {n["dataName"]: i for i, n in enumerate(news_meta) if n.get("dataName")}

    recs = []
    if profile is not None:
        scores = cosine_similarity(profile, news_vectors).flatten()
        # 排除已交互过的新闻
        for title in seen:
            idx = name_to_idx.get(title)
            if idx is not None:
                scores[idx] = -1.0
        top_idx = np.argsort(scores)[::-1][:top_k]
        for i in top_idx:
            if scores[i] <= -0.5:
                continue
            product = news_meta[i]
            recs.append({
                "dataId": product.get("dataId"),
                "dataName": product.get("dataName"),
                "meta": product.get("meta", {}),
                "productTime": product.get("productTime"),
                "localPath": product.get("localPath"),
                "score": float(round(scores[i], 4)),
                "recommendReason": _build_recommend_reason(product),
            })

    # 冷启动/兜底
    if len(recs) < top_k:
        existing = {r["dataName"] for r in recs}
        for title in popularity:
            if title in existing or title in seen:
                continue
            idx = name_to_idx.get(title)
            if idx is None:
                continue
            product = news_meta[idx]
            recs.append({
                "dataId": product.get("dataId"),
                "dataName": product.get("dataName"),
                "meta": product.get("meta", {}),
                "productTime": product.get("productTime"),
                "localPath": product.get("localPath"),
                "score": None,
                "recommendReason": _build_recommend_reason(product),
            })
            if len(recs) >= top_k:
                break

    return recs[:top_k]


def train(
    product_url: str = PRODUCT_DATABASE_URL,
    action_url: str = ACTION_DATABASE_URL,
    artifacts: dict = ARTIFACTS,
):
    """预训练新闻向量与热门兜底列表。"""
    print("加载产品数据...")
    news_pool = load_news_pool(product_url)
    print(f"候选新闻 {len(news_pool)} 条")

    print("加载行为数据...")
    behaviors = load_behaviors(action_url)
    print(f"行为记录 {len(behaviors)} 条")

    print("构建新闻内容向量...")
    vectorizer, news_vectors, news_meta = build_news_vectors(news_pool)

    print("计算热门兜底...")
    popularity = compute_popularity(behaviors, news_meta)

    MODEL_DIR.mkdir(exist_ok=True)
    with open(artifacts["vectorizer"], "wb") as f:
        pickle.dump(vectorizer, f)
    with open(artifacts["news_vectors"], "wb") as f:
        pickle.dump(news_vectors, f)
    with open(artifacts["news_meta"], "wb") as f:
        pickle.dump(news_meta, f)
    with open(artifacts["popularity"], "wb") as f:
        pickle.dump(popularity, f)

    print(f"模型产物已保存到 {MODEL_DIR}")
    return {
        "vectorizer": vectorizer,
        "news_vectors": news_vectors,
        "news_meta": news_meta,
        "popularity": popularity,
    }


def load_artifacts(artifacts: dict = ARTIFACTS):
    loaded = {}
    for key, path in artifacts.items():
        with open(path, "rb") as f:
            loaded[key] = pickle.load(f)
    return loaded


def recommend(
    user_name: str,
    top_k: int = DEFAULT_TOP_K,
    recent_days: int = DEFAULT_RECENT_DAYS,
    artifacts: dict = None,
    product_url: str = PRODUCT_DATABASE_URL,
    action_url: str = ACTION_DATABASE_URL,
    save: bool = SAVE_RECOMMENDATIONS,
):
    """实时读取用户最近一段时间行为并推荐。"""
    if artifacts is None:
        artifacts = load_artifacts()

    user_behaviors = load_behaviors(
        action_url=action_url,
        user_name=user_name,
        recent_days=recent_days,
    )
    recs = recommend_for_user(
        user_name,
        user_behaviors,
        artifacts["vectorizer"],
        artifacts["news_vectors"],
        artifacts["news_meta"],
        artifacts["popularity"],
        top_k=top_k,
    )

    if save and recs:
        rows = []
        for r in recs:
            pt = r.get("productTime")
            if hasattr(pt, "to_pydatetime"):
                pt = pt.to_pydatetime()
            elif pt is not None and not isinstance(pt, (datetime, str)):
                pt = str(pt)
            rows.append({
                "user_name": user_name,
                "dataId": r["dataId"],
                "dataName": r["dataName"],
                "meta": r.get("meta", {}),
                "productTime": pt,
                "localPath": r.get("localPath"),
                "recommendReason": r.get("recommendReason", ""),
                "score": r.get("score"),
            })
        insert_recommendations(rows, action_url)

    return recs


def batch_generate_recommendations(
    user_names: list = None,
    top_k: int = DEFAULT_TOP_K,
    recent_days: int = DEFAULT_RECENT_DAYS,
    artifacts: dict = None,
    product_url: str = PRODUCT_DATABASE_URL,
    action_url: str = ACTION_DATABASE_URL,
    clear_existing: bool = False,
):
    """批量生成推荐结果并写入 recommend 表。
    如果 user_names 为空，则对 action 表中所有有行为的用户生成推荐。
    """
    if artifacts is None:
        artifacts = load_artifacts()

    if clear_existing:
        clear_recommendations(action_url)

    if not user_names:
        behaviors = load_behaviors(action_url)
        if behaviors.empty:
            print("没有行为数据，无法生成推荐")
            return
        user_names = behaviors["user_name"].unique().tolist()

    print(f"为 {len(user_names)} 个用户生成推荐...")
    for user_name in user_names:
        recs = recommend(
            user_name=user_name,
            top_k=top_k,
            recent_days=recent_days,
            artifacts=artifacts,
            product_url=product_url,
            action_url=action_url,
            save=True,
        )
        print(f"  {user_name}: {len(recs)} 条推荐")

    print("推荐结果已写入 recommend 表")
