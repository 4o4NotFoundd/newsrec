"""推荐效果评估：基于时间划分训练/测试集，计算命中率与 MRR。"""
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    PRODUCT_DATABASE_URL,
    ACTION_DATABASE_URL,
    TRAIN_TEST_SPLIT_DAYS,
    DEFAULT_TOP_K,
    DEFAULT_RECENT_DAYS,
    MODEL_DIR,
)
from src.recommend import (
    load_behaviors,
    load_news_pool,
    build_news_vectors,
    compute_popularity,
    recommend_for_user,
)


def evaluate(
    product_url: str = PRODUCT_DATABASE_URL,
    action_url: str = ACTION_DATABASE_URL,
    top_k: int = DEFAULT_TOP_K,
    split_days: int = TRAIN_TEST_SPLIT_DAYS,
    recent_days: int = DEFAULT_RECENT_DAYS,
    output: Path = MODEL_DIR / "evaluation_report.json",
):
    behaviors = load_behaviors(action_url)
    news_pool = load_news_pool(product_url)

    if behaviors.empty:
        raise ValueError("行为数据库中没有数据，无法评估")

    cutoff = behaviors["start_time"].max() - timedelta(days=split_days)
    train_df = behaviors[behaviors["start_time"] < cutoff].copy()
    test_df = behaviors[
        (behaviors["start_time"] >= cutoff)
        & (behaviors["action_type"].isin(["浏览", "下载", "点击"]))
    ].copy()

    print(f"训练集 {len(train_df)} 条，测试集 {len(test_df)} 条， cutoff={cutoff}")

    vectorizer, news_vectors, news_meta = build_news_vectors(news_pool)
    popularity = compute_popularity(train_df, news_meta)

    hits = 0
    rr_sum = 0.0
    per_user = {}
    recommended_items = set()
    total_recs = 0

    for _, row in test_df.iterrows():
        user = row["user_name"]
        target = row["outer_text"]
        user_train = train_df[
            (train_df["user_name"] == user)
            & (train_df["start_time"] >= cutoff - timedelta(days=recent_days))
        ].copy()

        recs = recommend_for_user(
            user,
            user_train,
            vectorizer,
            news_vectors,
            news_meta,
            popularity,
            top_k=top_k,
        )
        rec_titles = [r["dataName"] for r in recs]
        total_recs += len(rec_titles)
        recommended_items.update(rec_titles)

        hit = False
        rank = None
        if target in rec_titles:
            hit = True
            rank = rec_titles.index(target) + 1
            hits += 1
            rr_sum += 1.0 / rank

        per_user.setdefault(user, {"total": 0, "hits": 0, "rr": 0.0})
        per_user[user]["total"] += 1
        if hit:
            per_user[user]["hits"] += 1
            per_user[user]["rr"] += 1.0 / rank

    n = len(test_df)
    report = {
        "top_k": top_k,
        "split_days": split_days,
        "recent_days": recent_days,
        "cutoff": cutoff.isoformat(),
        "train_size": len(train_df),
        "test_size": n,
        "hit_rate_at_k": round(hits / n, 4) if n else 0.0,
        "mrr_at_k": round(rr_sum / n, 4) if n else 0.0,
        "coverage": round(len(recommended_items) / len(news_meta), 4),
        "diversity": round(len(recommended_items) / total_recs, 4) if total_recs else 0.0,
        "per_user": {
            u: {
                "total": v["total"],
                "hits": v["hits"],
                "hit_rate": round(v["hits"] / v["total"], 4) if v["total"] else 0.0,
                "mrr": round(v["rr"] / v["total"], 4) if v["total"] else 0.0,
            }
            for u, v in per_user.items()
        },
    }

    MODEL_DIR.mkdir(exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n评估结果（top_k={top_k}, recent_days={recent_days}）：")
    print(f"  HitRate@{top_k} : {report['hit_rate_at_k']:.2%}")
    print(f"  MRR@{top_k}     : {report['mrr_at_k']:.4f}")
    print(f"  Coverage       : {report['coverage']:.2%}")
    print(f"  Diversity      : {report['diversity']:.4f}")
    print(f"  报告已保存至 {output}")
    return report


if __name__ == "__main__":
    evaluate()
