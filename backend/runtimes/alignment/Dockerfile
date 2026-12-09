FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "whisperx>=3.3" "fastapi>=0.115" "uvicorn[standard]>=0.32" "python-multipart>=0.0.18"

WORKDIR /runtime
COPY server.py ./
RUN useradd --system --uid 10001 synora
USER synora
EXPOSE 8300
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8300"]
