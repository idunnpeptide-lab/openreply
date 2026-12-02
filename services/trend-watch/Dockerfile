FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg espeak-ng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Ensure FastAPI multipart/file routes import successfully during build.
RUN python -c "import app; print('FASTAPI_APP_IMPORT_OK')"

# Verify the no-API-key transcription fallback during each image build.
RUN python -m unittest -q test_analyzer_transcription test_outlier_history test_script_rewriter test_link_transcription test_upload_transcription test_transcription_limits

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8080}"]
