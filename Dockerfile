# Sanabil: engine + API + web app in one image. Started by docker-compose.yml (with PostgreSQL).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY engine engine
COPY sim sim
COPY api api
COPY web web
COPY data/scenarios data/scenarios
COPY data/climate data/climate
COPY data/calibration.json data/calibration.json
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=4)"
# waits for the database, loads the demo data the first time, then serves the API and the web app
CMD ["python", "-m", "api.start"]
