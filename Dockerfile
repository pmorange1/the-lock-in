FROM python:3.12-slim

WORKDIR /app
RUN mkdir -p /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .


ENV PORT=8000
ENV PYTHONUNBUFFERED=1
# Mount a Railway volume at /data and set DATA_DIR=/data to persist live games
ENV DATA_DIR=/data
EXPOSE 8000

# Python reads PORT from env — no shell variable expansion required
CMD ["python", "run.py"]
