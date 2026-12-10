# Container image for the Trade Document Checker: the API, the built web app
# and the test cases, served by one uvicorn process on port 8080.
#
# It runs anywhere Docker runs:
#     docker build -t tradedocchecker .
#     docker run -p 8080:8080 --env-file .env tradedocchecker     -> http://localhost:8080
#
# On AWS Lambda, the Lambda Web Adapter (copied in below) turns Lambda's
# events into ordinary HTTP requests for uvicorn, so the app needs no
# Lambda-specific code. Outside Lambda the adapter does nothing.

# --- Stage 1: build the React frontend ----------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# --- Stage 2: the Python app ----------------------------------------------------------
FROM python:3.13-slim

COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.0.1 /lambda-adapter /opt/extensions/lambda-adapter

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    AWS_LWA_READINESS_CHECK_PATH=/api/health \
    HOME=/tmp
# HOME=/tmp: Lambda's file system is read-only except /tmp.

WORKDIR /app

# Exact versions (see the comments in that file). --no-deps keeps the
# headless OpenCV swap from being undone.
COPY deploy/requirements.txt deploy/requirements.txt
RUN pip install --no-cache-dir --no-deps -r deploy/requirements.txt

COPY checker/ checker/
COPY data/cases/ data/cases/
COPY --from=frontend /frontend/dist frontend/dist

EXPOSE 8080
CMD ["uvicorn", "checker.api:app", "--host", "0.0.0.0", "--port", "8080"]
