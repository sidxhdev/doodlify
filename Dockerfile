# Doodlify backend (FastAPI) for AWS EC2 (see deploy/aws), Render or any Docker host.
# The app runs as a normal user (uid 1000) rather than root.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 app \
    && mkdir /app && chown app /app
WORKDIR /app

COPY requirements.txt ./requirements.txt
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Run as a normal user. --chown sets owners while copying (a separate chown would copy everything twice).
USER app
COPY --chown=app engine ./engine
COPY --chown=app backend ./backend

# The list of who made videos lives here (a Docker volume on the server, so it survives updates).
RUN mkdir -p /app/data
ENV DATA_DIR=/app/data

# Bake the models into the image so the server is ready as soon as it starts.
ENV DOODLIFY_MODELS=/app/models
RUN python -c "from engine.models import ensure_all; ensure_all()"

ENV PORT=8000 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT}"]
