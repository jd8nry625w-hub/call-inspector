FROM python:3.11-slim

# 避免交互式配置提示
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CALL_INSPECTOR_DATA_DIR=/app/data \
    HOME=/app

WORKDIR /app

# 安装依赖（先复制 requirements 以利用构建缓存）
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY app.py core.py theme.py ./
COPY scripts/ ./scripts/
COPY .streamlit/ ./.streamlit/

# 创建数据目录并降低权限（非 root 运行更安全）
RUN mkdir -p /app/data && \
    groupadd -r app && \
    useradd -r -g app -d /app app && \
    chown -R app:app /app

USER app

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py"]
