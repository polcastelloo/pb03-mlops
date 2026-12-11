# =========================================================
# Imagen única: API + agente + RAG (corpus e índice dentro)
# =========================================================
FROM python:3.12-slim

# Evita .pyc y buffers; logs en claro.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencias primero (mejor cacheo de capas)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código + corpus + índice del RAG (ya construido en output/)
COPY . .

# Render inyecta PORT; en local por defecto 8000.
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
