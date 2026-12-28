FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt requirements-piper.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Piper (GPL) nur auf Wunsch: docker compose build --build-arg WITH_PIPER=1 backend
ARG WITH_PIPER=0
RUN if [ "$WITH_PIPER" = "1" ]; then pip install --no-cache-dir -r requirements-piper.txt; fi
COPY . .
EXPOSE 8000
CMD ["sh", "entrypoint.sh"]
