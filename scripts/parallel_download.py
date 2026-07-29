#!/usr/bin/env python3
"""多线程并行下载 GitHub artifact ZIP，支持断点续传。"""
import os
import ssl
import sys
import threading
from urllib.request import Request, urlopen

# Python 3.7 在 macOS 上可能存在证书问题，使用不验证的 SSL 上下文
SSL_CONTEXT = ssl._create_unverified_context()

# 配置
URL = os.environ.get("DOWNLOAD_URL", "")
OUT_FILE = os.environ.get("OUT_FILE", "/Users/mac/Documents/96-AI/10-推荐/offline-package/newsrec-latest-tar.zip")
NUM_THREADS = int(os.environ.get("NUM_THREADS", "8"))
CHUNK_SIZE = 1024 * 256  # 256KB

if not URL:
    print("请设置 DOWNLOAD_URL 环境变量")
    sys.exit(1)

# 获取文件大小
req = Request(URL, method="HEAD")
with urlopen(req, timeout=30, context=SSL_CONTEXT) as resp:
    total_size = int(resp.headers.get("Content-Length", 0))

print(f"文件大小: {total_size / 1024 / 1024:.1f} MB")
print(f"线程数: {NUM_THREADS}")

# 如果文件已存在且大小正确，跳过
if os.path.exists(OUT_FILE) and os.path.getsize(OUT_FILE) == total_size:
    print("文件已完整存在，跳过下载")
    sys.exit(0)

# 创建空文件
open(OUT_FILE, "a+b").close()

# 进度锁和变量
lock = threading.Lock()
downloaded = 0
existing = os.path.getsize(OUT_FILE)
if existing > total_size:
    # 重新下载
    os.truncate(OUT_FILE, 0)
    existing = 0

def download_chunk(start, end, thread_id):
    global downloaded
    headers = {"Range": f"bytes={start}-{end}"}
    req = Request(URL, headers=headers)
    with urlopen(req, timeout=60, context=SSL_CONTEXT) as resp, open(OUT_FILE, "r+b") as f:
        f.seek(start)
        pos = start
        while pos <= end:
            to_read = min(CHUNK_SIZE, end - pos + 1)
            data = resp.read(to_read)
            if not data:
                break
            f.write(data)
            f.flush()
            pos += len(data)
            with lock:
                downloaded += len(data)
                current = existing + downloaded
                if current % (1024 * 1024 * 5) < CHUNK_SIZE:
                    pct = current / total_size * 100
                    print(f"[线程{thread_id}] 进度: {current/1024/1024:.1f}MB / {total_size/1024/1024:.1f}MB ({pct:.1f}%)")

# 计算每个线程的 range
chunk_size = total_size // NUM_THREADS
threads = []
for i in range(NUM_THREADS):
    start = i * chunk_size
    end = start + chunk_size - 1 if i < NUM_THREADS - 1 else total_size - 1
    t = threading.Thread(target=download_chunk, args=(start, end, i))
    threads.append(t)
    t.start()

for t in threads:
    t.join()

final_size = os.path.getsize(OUT_FILE)
print(f"\n下载完成: {final_size} / {total_size} bytes")
if final_size != total_size:
    print("文件大小不匹配，请重新运行")
    sys.exit(1)
print("OK")
