FROM python:3.11-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install -r requirements.txt pytest 

ENV TAXONOMY_ENV_FILE=/secrets/taxonomy.env
RUN mkdir -p /secrets && touch /secrets/taxonomy.env


COPY . .

CMD ["python", "-m", "pytest", "-q", "tests"]


