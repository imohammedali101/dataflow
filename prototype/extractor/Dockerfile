# THROWAWAY PROTOTYPE: extraction worker and test tools in one image.
FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng qpdf \
    libpango-1.0-0 libpangoft2-1.0-0 libraqm0 fonts-noto-core fonts-beng fonts-dejavu-core default-mysql-client curl \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
