FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PORT=8000
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Shell form so Railway/Render $PORT expands
CMD sh -c "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"
