FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
# Runtime only needs fastapi/uvicorn/pydantic; install those (test deps are harmless).
RUN pip install --no-cache-dir fastapi==0.115.6 "uvicorn[standard]==0.34.0" pydantic==2.10.4
COPY . .
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
