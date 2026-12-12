# Doodlify backend (FastAPI) for Hugging Face Spaces, Render or any Docker host.
# (Hugging Face Spaces runs containers as user id 1000, hence the fixed uid below.)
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

# Bake the models into the image so the server is ready as soon as it starts.
ENV DOODLIFY_MODELS=/app/models
RUN python -c "from engine.models import ensure_all; ensure_all()"

ENV PORT=8000 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT}"]
