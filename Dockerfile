# HassadOpt API (engine + FastAPI). Built by docker-compose.yml.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY engine engine
COPY sim sim
COPY api api
COPY data/scenarios data/scenarios
COPY data/climate data/climate
COPY data/calibration.json data/calibration.json
EXPOSE 8000
# load the demo data the first time only, then serve
CMD ["sh", "-c", "python -m api.seed --if-empty && uvicorn api.main:app --host 0.0.0.0 --port 8000"]
