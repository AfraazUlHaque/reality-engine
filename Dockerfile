# One image: the built interface and the API, served by one process.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
# One numerical thread each: small hosts have a fraction of a processor and little memory.
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MALLOC_ARENA_MAX=2 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY backend/requirements.txt backend/
# The CPU build of PyTorch; the default Linux wheel carries several gigabytes of GPU libraries.
RUN pip install torch==2.14.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r backend/requirements.txt
COPY backend/app backend/app
COPY research/results research/results
COPY --from=web /web/dist frontend/dist
RUN python -m compileall -q backend/app \
    && useradd --create-home --uid 1000 app && mkdir data && chown app data
USER app
# A container is reached from outside, and there are no accounts: the public-demo limits are on by default.
ENV RE_PUBLIC_DEMO=1 RE_DATA_DIR=/app/data RE_MAX_UNIVERSES=4 RE_HOST=0.0.0.0
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
