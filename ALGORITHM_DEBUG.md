# 新闻推荐系统 - 算法调试指南

> 本指南面向需要调试、优化新闻推荐算法的情况。
> 生产上线请使用 `offline-package/`，算法调试请直接使用本地源码仓库。

---

## 一、推荐算法在哪里

核心代码文件：

| 文件 | 作用 |
|------|------|
| [`src/recommend.py`](src/recommend.py) | **推荐算法核心**：新闻向量化、用户画像、相似度计算、冷启动兜底 |
| [`src/train.py`](src/train.py) | 训练入口，调用 `recommend.train()` |
| [`src/evaluate.py`](src/evaluate.py) | 推荐效果评估：HitRate@K、MRR@K、Coverage、Diversity |
| [`src/generate_data.py`](src/generate_data.py) | 生成合成产品/行为数据 |
| [`src/api.py`](src/api.py) | Flask API 服务 |
| [`src/config.py`](src/config.py) | 配置常量：权重、时间窗口、路径等 |
| [`src/database.py`](src/database.py) | 双库数据访问层 |
| [`models/*.pkl`](models/) | 训练产物：vectorizer、news_vectors、news_meta、popularity |

算法核心流程在 [`src/recommend.py`](src/recommend.py)：

1. **新闻内容向量化**：从 product 表读取新闻，将 `dataName + meta(tag/target/equipment/area/keyword)` 用 `TfidfVectorizer(analyzer='char_wb')` 转为向量。
2. **实时用户画像**：从 action 表读取用户最近 N 天行为，按行为权重和停留时长加权，生成兴趣向量。
3. **相似推荐**：计算用户向量与候选新闻向量的余弦相似度。
4. **结果写入**：推荐结果自动写入 B 库 recommend 表。
5. **冷启动兜底**：新用户或数据不足时，用热门新闻补满推荐列表。

---

## 二、offline-package 是否够调试

**结论：不够理想。**

| 场景 | 是否够用 | 说明 |
|------|----------|------|
| 生产环境上线 | ✅ 足够 | 包含镜像、依赖、源码，离线服务器无需联网 |
| 算法调试优化 | ❌ 不方便 | 需要频繁改代码、重训练、看指标，Docker/离线环境效率低 |

调试推荐直接用本地源码仓库，改完代码立刻运行训练和评估。

---

## 三、本地调试环境准备

### 3.1 进入项目目录

```bash
cd /Users/mac/Documents/96-AI/10-推荐
```

### 3.2 创建虚拟环境

推荐 Python 3.9（与离线 wheels 一致）：

```bash
python3.9 -m venv venv
source venv/bin/activate
```

如果本机没有 Python 3.9，可以先用 3.7/3.8 跑通逻辑，源码兼容 Python 3.7+。

### 3.3 安装依赖

```bash
pip install -r requirements.txt
```

### 3.4 配置数据库（可选 SQLite 快速验证）

```bash
export PRODUCT_DATABASE_URL="sqlite:///./data/news_rec.db"
export ACTION_DATABASE_URL="sqlite:///./data/news_rec.db"
```

生产环境使用 PostgreSQL：

```bash
export PRODUCT_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/newsrec_a"
export ACTION_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/newsrec_b"
```

---

## 四、标准调试流程

```bash
# 1. 生成合成数据
python -m src.generate_data

# 2. 训练模型
python -m src.train

# 3. 评估效果
python -m src.evaluate

# 4. 启动 API 看推荐结果
python -m src.api
```

改代码后重复步骤 2、3、4。

---

## 五、如何看懂当前效果

运行评估：

```bash
python -m src.evaluate
```

输出示例：

```
训练集 xxxx 条，测试集 xxxx 条， cutoff=...

评估结果（top_k=10, recent_days=7）：
  HitRate@10 : xx.xx%
  MRR@10     : x.xxxx
  Coverage   : xx.xx%
  Diversity  : x.xxxx
  报告已保存至 models/evaluation_report.json
```

报告文件：[`models/evaluation_report.json`](models/evaluation_report.json)

指标含义：

| 指标 | 含义 |
|------|------|
| **HitRate@K** | 测试集中用户实际交互的新闻出现在 Top-K 推荐中的比例 |
| **MRR@K** | 命中位置的倒数排名均值，越接近 1 越好 |
| **Coverage** | 推荐结果覆盖的候选新闻比例 |
| **Diversity** | 推荐列表去重后的物品占比 |

---

## 六、可调优的关键点

### 6.1 行为权重

位置：[`src/config.py`](src/config.py)

```python
ACTION_WEIGHT = {"浏览": 1.0, "下载": 2.0, "搜索": 0.6}
```

调试方向：
- 提高 `下载` 权重，看 HitRate 是否提升
- 尝试 `{"浏览": 1.0, "下载": 3.0, "搜索": 0.8, "点击": 1.2}`
- 给搜索更高权重，测试搜索行为对推荐的贡献

### 6.2 时间窗口

位置：[`src/config.py`](src/config.py)

```python
DEFAULT_RECENT_DAYS = 7  # 推荐时读取最近 7 天行为
TRAIN_TEST_SPLIT_DAYS = 7  # 最近 7 天作为测试集
```

调试方向：
- 缩短到 3 天，看是否更关注近期兴趣
- 延长到 14 天，看长期兴趣是否有帮助

### 6.3 TF-IDF 向量化参数

位置：[`src/recommend.py`](src/recommend.py) `build_news_vectors()`

```python
vectorizer = TfidfVectorizer(
    analyzer="char_wb",
    ngram_range=(2, 4),
    min_df=1,
    max_df=1.0,
)
```

调试方向：
- 试试 `ngram_range=(1, 4)` 或 `(2, 5)`
- 调整 `min_df`/`max_df`

### 6.4 特征构造

位置：[`src/recommend.py`](src/recommend.py) `_feature_text()` / `_meta_to_text()`

当前逻辑把 `dataName` 和 `meta` 中的 tag/target/equipment/area/keyword 拼接。

调试方向：
- 只使用 meta 中的某些字段
- 给类目或关键词更高权重
- 加入 productTime 等时间特征

### 6.5 用户画像加权

位置：[`src/recommend.py`](src/recommend.py) `build_user_profile()`

当前逻辑：

```python
weight = ACTION_WEIGHT.get(action, 0.5) * np.log1p(duration)
```

调试方向：

**A. 加入时间衰减**

```python
from datetime import datetime
import numpy as np

days_ago = (datetime.now() - row["start_time"]).days
decay = np.exp(-days_ago / 7)
weight = ACTION_WEIGHT.get(action, 0.5) * np.log1p(duration) * decay
```

**B. 停留时长用不同函数**

```python
weight = ACTION_WEIGHT.get(action, 0.5) * np.sqrt(duration)
```

### 6.6 冷启动兜底

位置：[`src/recommend.py`](src/recommend.py) `compute_popularity()`

当前逻辑：按浏览/点击/下载次数排序热门新闻。

调试方向：
- 按类目分别计算热门
- 加入时间衰减，近期热门权重更高

---

## 七、推荐调试实验

### 实验 1：调整行为权重

1. 修改 `src/config.py`：
   ```python
   ACTION_WEIGHT = {"浏览": 1.0, "下载": 3.0, "搜索": 0.8, "点击": 1.2}
   ```
2. 运行：
   ```bash
   python -m src.train
   python -m src.evaluate
   ```
3. 对比 `models/evaluation_report.json` 中的 HitRate@10

### 实验 2：加入时间衰减

1. 修改 `src/recommend.py` `build_user_profile()`：
   ```python
   from datetime import datetime

   days_ago = (datetime.now() - row["start_time"]).days
   decay = np.exp(-days_ago / 7)
   weight = ACTION_WEIGHT.get(action, 0.5) * np.log1p(duration) * decay
   ```
2. 重新训练评估

### 实验 3：改进特征

1. 修改 `_feature_text()`，调整 meta 字段权重：
   ```python
   def _feature_text(product_item: dict) -> str:
       name = product_item.get("dataName", "")
       meta_text = _meta_to_text(product_item.get("meta", {}))
       # 重复 meta_text 以提高权重
       return f"{name} {meta_text} {meta_text}"
   ```
2. 重新训练评估

---

## 八、用 API 验证推荐结果

启动 API：

```bash
python -m src.api
```

健康检查：

```bash
curl -s http://127.0.0.1:5000/health
```

单用户推荐：

```bash
curl -s -X POST http://127.0.0.1:5000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"user_name":"user_001","top_k":10}'
```

批量推荐：

```bash
curl -s -X POST http://127.0.0.1:5000/recommend/batch \
  -H 'Content-Type: application/json' \
  -d '{"users":["user_001","user_002"],"top_k":5}'
```

为所有用户生成推荐：

```bash
curl -s -X POST http://127.0.0.1:5000/recommend/generate \
  -H 'Content-Type: application/json' \
  -d '{"top_k":10}'
```

---

## 九、调试技巧

### 9.1 快速对比多个参数

```python
from src.recommend import train
from src.evaluate import evaluate

for download_weight in [2.0, 3.0, 5.0]:
    import src.config as config
    config.ACTION_WEIGHT["下载"] = download_weight
    train()
    report = evaluate()
    print(f"下载权重={download_weight}: HitRate={report['hit_rate_at_k']}, MRR={report['mrr_at_k']}")
```

### 9.2 查看单个用户画像

```python
from src.recommend import load_behaviors, build_user_profile, load_artifacts

artifacts = load_artifacts()
behaviors = load_behaviors(username="user_001", recent_days=7)
profile, seen = build_user_profile(
    behaviors, artifacts["vectorizer"], artifacts["news_vectors"], artifacts["news_meta"]
)
print("已交互新闻：", seen)
print("用户画像维度：", profile.shape)
```

### 9.3 查看推荐中间结果

在 `src/recommend.py` 的 `recommend_for_user()` 中加日志：

```python
print(f"用户 {user_name} 行为数：{len(user_behaviors)}")
print(f"Top-K 推荐：{[r['dataName'] for r in recs]}")
```

---

## 十、常见问题

### Q1：改了代码为什么评估结果没变？

- 训练产物 `models/*.pkl` 是旧的，需要重新运行 `python -m src.train`
- API 启动时加载的模型也是旧的，需要重启 API

### Q2：评估指标很低怎么办？

- 检查训练/测试时间划分是否合理
- 检查行为权重是否过于平均
- 尝试加入时间衰减或改进特征

### Q3：冷启动用户推荐质量差？

- 优化 `compute_popularity()` 的热门计算逻辑
- 按类目分别计算热门榜

---

## 十一、总结

- **生产部署**：用 `offline-package/`
- **算法调试**：用本地源码仓库 + 虚拟环境
- **核心文件**：[`src/recommend.py`](src/recommend.py)、[`src/evaluate.py`](src/evaluate.py)、[`src/config.py`](src/config.py)
- **优化闭环**：改代码 → `python -m src.train` → `python -m src.evaluate` → 对比指标

如需针对某个具体方向（如时间衰减、多样性、冷启动）深入优化，可以继续细化实验。
