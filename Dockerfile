FROM python:3.9-slim

WORKDIR /app
ENV PYTHONPATH=/app

# scikit-learn 运行时需要 OpenMP 运行时
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制业务代码
COPY . .

EXPOSE 5000

# 默认连接 compose 中的 postgres 服务；离线环境通过环境变量覆盖
ENV PRODUCT_DATABASE_URL=postgresql://postgres:postgres@db:5432/newsrec_a
ENV ACTION_DATABASE_URL=postgresql://postgres:postgres@db:5432/newsrec_b
ENV AUTO_INIT_DATA=1
ENV SAVE_RECOMMENDATIONS=1

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "--timeout", "60", "src.api:app"]
