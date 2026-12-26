# Backend container — Python 3.11 + Manim + ffmpeg.
# Multi-stage isn't worth it here: Manim's runtime deps (cairo, pango, ffmpeg)
# are the same in build and runtime, and we want them in the final image.

FROM python:3.11-slim

# System deps. pycairo ships no Linux wheel, so pip compiles it (g++, pkg-config,
# *-dev). The math scenes use MathTex, which shells out to latex + dvisvgm.
RUN apt-get update && apt-get install -y --no-install-recommends \
        g++ \
        pkg-config \
        libcairo2-dev \
        libpango1.0-dev \
        ffmpeg \
        texlive-latex-extra \
        texlive-fonts-recommended \
        dvisvgm \
        ca-certificates \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Cache layer for pip deps — copy requirements first so a code change doesn't
# bust the dep install layer.
COPY backend/requirements.txt backend/requirements.lock /app/
RUN pip install --no-cache-dir -r /app/requirements.txt -c /app/requirements.lock

COPY backend /app/backend
WORKDIR /app/backend

# Render output lives here. Mounted as a volume in docker-compose so the
# frontend container (or a CDN sidecar) can serve it.
RUN mkdir -p /app/backend/media
ENV PYTHONPATH=/app/backend
# On the media volume, or a redeploy wipes shares and quiz history.
ENV LUMEN_DATA_DIR=/app/backend/media/data

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -fsS http://localhost:5000/health || exit 1

# One process, many threads: rate limits, collab rooms and file locks live in
# memory, so a second process would have its own copy. Renders are subprocesses.
# shortcut: one process per deployment, move that state to Redis to scale past it.
# `--access-logfile -` streams Gunicorn access logs to container stdout so
# `fly logs` / `docker logs` show traffic.
CMD ["gunicorn", "-w", "1", "--threads", "32", "-b", "0.0.0.0:5000", \
     "--timeout", "180", \
     "--access-logfile", "-", \
     "app:create_app()"]
