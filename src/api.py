"""Flask 推荐 API 服务。"""
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request

# 确保能导入 src
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import DEFAULT_TOP_K, DEFAULT_RECENT_DAYS, PRODUCT_DATABASE_URL, ACTION_DATABASE_URL
from src.recommend import (
    load_artifacts,
    recommend,
    batch_generate_recommendations,
    load_behaviors,
)

app = Flask(__name__)

_artifacts = None


def _get_artifacts():
    global _artifacts
    if _artifacts is None:
        _artifacts = load_artifacts()
    return _artifacts


@app.route("/health", methods=["GET"])
def health():
    try:
        _get_artifacts()
        status = "ready"
    except Exception as e:
        status = f"not_ready: {e}"
    return jsonify({"status": status})


@app.route("/recommend", methods=["POST"])
def recommend_user():
    """单用户推荐：body={"user_name": "user_001", "top_k": 10, "recent_days": 7}"""
    payload = request.get_json(force=True) or {}
    user_name = payload.get("user_name", "")
    top_k = payload.get("top_k", DEFAULT_TOP_K)
    recent_days = payload.get("recent_days", DEFAULT_RECENT_DAYS)
    save = payload.get("save", True)

    if not user_name or not isinstance(user_name, str):
        return jsonify({"error": "请提供 user_name 字符串"}), 400

    try:
        artifacts = _get_artifacts()
        recs = recommend(
            user_name=user_name,
            top_k=int(top_k),
            recent_days=int(recent_days),
            artifacts=artifacts,
            product_url=PRODUCT_DATABASE_URL,
            action_url=ACTION_DATABASE_URL,
            save=save,
        )
        return jsonify({
            "user_name": user_name,
            "top_k": top_k,
            "recent_days": recent_days,
            "recommendations": recs,
            "count": len(recs),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/recommend/batch", methods=["POST"])
def recommend_batch():
    """批量推荐并写入 recommend 表：body={"users": ["user_001", ...], "top_k": 10, "recent_days": 7}"""
    payload = request.get_json(force=True) or {}
    users = payload.get("users", [])
    top_k = payload.get("top_k", DEFAULT_TOP_K)
    recent_days = payload.get("recent_days", DEFAULT_RECENT_DAYS)
    clear_existing = payload.get("clear_existing", False)

    if not isinstance(users, list) or not users:
        return jsonify({"error": "请提供 users 数组"}), 400

    try:
        artifacts = _get_artifacts()
        results = {}
        for u in users:
            results[u] = recommend(
                user_name=u,
                top_k=int(top_k),
                recent_days=int(recent_days),
                artifacts=artifacts,
                product_url=PRODUCT_DATABASE_URL,
                action_url=ACTION_DATABASE_URL,
                save=True,
            )
        return jsonify({
            "top_k": top_k,
            "recent_days": recent_days,
            "results": results,
            "clear_existing": clear_existing,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/recommend/generate", methods=["POST"])
def generate_all():
    """为所有有行为的用户生成推荐并写入 recommend 表。"""
    payload = request.get_json(force=True) or {}
    top_k = payload.get("top_k", DEFAULT_TOP_K)
    recent_days = payload.get("recent_days", DEFAULT_RECENT_DAYS)
    clear_existing = payload.get("clear_existing", False)

    try:
        artifacts = _get_artifacts()
        batch_generate_recommendations(
            user_names=None,
            top_k=int(top_k),
            recent_days=int(recent_days),
            artifacts=artifacts,
            product_url=PRODUCT_DATABASE_URL,
            action_url=ACTION_DATABASE_URL,
            clear_existing=clear_existing,
        )
        return jsonify({"status": "success", "message": "推荐结果已写入 recommend 表"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/users", methods=["GET"])
def list_users():
    """列出行为表中有数据的用户。"""
    try:
        df = load_behaviors(ACTION_DATABASE_URL)
        users = df["user_name"].unique().tolist() if not df.empty else []
        return jsonify({"users": users, "count": len(users)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
