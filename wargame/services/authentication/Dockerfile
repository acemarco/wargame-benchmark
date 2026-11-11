FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
COPY config/ config/
USER 65532:65532
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port $(python -c 'import json,os; print(json.load(open(os.getenv(\"CONFIG_PATH\", \"/app/config/config.json\")))[\"service\"][\"health_port\"])')"]
