"""Flask 推荐 API 服务。"""
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request

# 确保能导入 src
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import DEFAULT_TOP_K, DEFAULT_RECENT_DAYS
from src.recommend import load_artifacts, recommend

app = Flask(__name__)

# 启动时加载模型产物；若产物不存在，API 会提示先运行训练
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
    """单用户推荐：body={"username": "user_001", "top_k": 10, "recent_days": 7}"""
    payload = request.get_json(force=True) or {}
    username = payload.get("username", "")
    top_k = payload.get("top_k", DEFAULT_TOP_K)
    recent_days = payload.get("recent_days", DEFAULT_RECENT_DAYS)
    if not username or not isinstance(username, str):
        return jsonify({"error": "请提供 username 字符串"}), 400

    try:
        artifacts = _get_artifacts()
        recs = recommend(
            username,
            top_k=int(top_k),
            recent_days=int(recent_days),
            artifacts=artifacts,
        )
        return jsonify({
            "username": username,
            "top_k": top_k,
            "recent_days": recent_days,
            "recommendations": recs,
            "count": len(recs),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/recommend/batch", methods=["POST"])
def recommend_batch():
    """批量推荐：body={"users": ["user_001", ...], "top_k": 10, "recent_days": 7}"""
    payload = request.get_json(force=True) or {}
    users = payload.get("users", [])
    top_k = payload.get("top_k", DEFAULT_TOP_K)
    recent_days = payload.get("recent_days", DEFAULT_RECENT_DAYS)
    if not isinstance(users, list) or not users:
        return jsonify({"error": "请提供 users 数组"}), 400

    try:
        artifacts = _get_artifacts()
        results = {}
        for u in users:
            results[u] = recommend(
                u,
                top_k=int(top_k),
                recent_days=int(recent_days),
                artifacts=artifacts,
            )
        return jsonify({"top_k": top_k, "recent_days": recent_days, "results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
