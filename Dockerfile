# Two images from one file (Priyanka's PR #1, extended for the demo; see docs/docker_changes_for_priyanka.md).
#   docker build -t taxonomy .                 -> "pipeline" (the last stage): her image, runs the tests by default
#   docker compose up --build                  -> "demo": the API on http://localhost:8000 (docker-compose.yml)
# No secrets, no data and no posting text in either image (.dockerignore is an allowlist). Free: no paid calls.

FROM python:3.11-slim AS base
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt config/docker_constraints.txt ./
RUN pip install -r requirements.txt pytest -c docker_constraints.txt

# ---- demo: the FastAPI backend, offline at run time ----
FROM base AS demo
# the embedding model (bge-small, pinned revision in src/task_taxonomy/embed.py) is downloaded here, at build time
ENV HF_HOME=/opt/hf
COPY src/task_taxonomy/embed.py /tmp/embed.py
RUN python -c "import runpy; m, r = runpy.run_path('/tmp/embed.py')['MODELS']['bge']; \
from sentence_transformers import SentenceTransformer; SentenceTransformer(m, revision=r, device='cpu'); print('model', m, r)" \
 && rm /tmp/embed.py
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
COPY . .
RUN sed -i 's/\r$//' scripts/docker_entrypoint.sh
# serving DB: mounted read-only from the host (it holds masked posting quotes, so it is never in the image)
# app state + session secret: on the named volume at /state, so they survive a restart
ENV SERVING_DB=/app/data/serving/serving_v1.sqlite \
    APP_STATE_DB=/state/app_state_v1.sqlite \
    APP_SESSION_SECRET_FILE=/state/session_secret.txt
EXPOSE 8000
ENTRYPOINT ["sh", "scripts/docker_entrypoint.sh"]

# ---- pipeline: Priyanka's original image (default target) ----
FROM base AS pipeline
ENV TAXONOMY_ENV_FILE=/secrets/taxonomy.env
RUN mkdir -p /secrets && touch /secrets/taxonomy.env
COPY . .
CMD ["python", "-m", "pytest", "-q", "tests"]
