FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
# Pre-install heavy dependencies to leverage caching
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch==2.4.0+cpu \
      --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 trilink
ENV HF_HOME=/home/trilink/.cache/huggingface PYTHONUNBUFFERED=1
USER trilink

# Ship the embedding and re-ranking models in the image so that starting up does
# not depend on Hugging Face. Build with --build-arg PRELOAD_MODELS=false to skip.
ARG PRELOAD_MODELS=true
RUN if [ "$PRELOAD_MODELS" = "true" ]; then \
      python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('all-MiniLM-L6-v2'); CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"; \
    fi

COPY . .

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
