FROM python:3.11-slim

WORKDIR /app

# システム依存パッケージ
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# MCPサーバーの依存関係をインストール
COPY mlit-geospatial-mcp/requirements.txt ./mcp-requirements.txt
RUN pip install --no-cache-dir -r mcp-requirements.txt

# Streamlitアプリの依存関係をインストール
COPY disaster-risk-report/requirements.txt ./app-requirements.txt
RUN pip install --no-cache-dir -r app-requirements.txt

# ソースコードをコピー
COPY mlit-geospatial-mcp/ ./mlit-geospatial-mcp/
COPY disaster-risk-report/ ./disaster-risk-report/

# Streamlitのポート
EXPOSE 8501

# ヘルスチェック
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Streamlit起動
CMD ["streamlit", "run", "disaster-risk-report/app.py", \
     "--server.headless", "true", \
     "--server.port", "8501", \
     "--server.address", "0.0.0.0", \
     "--browser.gatherUsageStats", "false"]
