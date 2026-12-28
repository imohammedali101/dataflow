# Importer, readers and language models. Contains no secrets and needs no network at run time.
FROM python@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY importer/requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV PYTHONUTF8=1 ORT_DISABLE_TELEMETRY=1
COPY gateway/schema.sql gateway/e5-small.mean.json importer/*.py importer/en-bn.pieces.txt /app/
RUN python -m compileall -q /app
RUN mkdir -p /data /originals /run/kg && chown 65532:65532 /data /originals /run/kg
WORKDIR /app
USER 65532:65532
