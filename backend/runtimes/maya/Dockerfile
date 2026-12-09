FROM nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3.12 python3.12-venv git libsndfile1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python3.12 -m venv /opt/venv

ARG MAYA_REF=main
RUN git clone --depth 1 --branch ${MAYA_REF} https://github.com/MayaResearch/maya2-native /opt/maya2-native \
    && pip install --no-cache-dir -e "/opt/maya2-native" --extra-index-url https://download.pytorch.org/whl/cu128 \
    && pip install --no-cache-dir "fastapi>=0.115" "uvicorn[standard]>=0.32" "python-multipart>=0.0.18" soundfile

WORKDIR /runtime
COPY server.py voices.py ./
RUN useradd --system --uid 10001 synora
USER synora
EXPOSE 8200
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8200"]
