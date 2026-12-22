FROM python:3.12-slim

WORKDIR /app
RUN mkdir -p /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python -c "from pathlib import Path; from urllib.request import urlopen; data=urlopen('https://raw.githubusercontent.com/jedisct1/libsodium.js/0.8.4/dist/browsers/sodium.js', timeout=30).read(); assert len(data)==1166499, f'Unexpected libsodium file size: {len(data)}'; p=Path('web/player/vendor/sodium.js'); p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)"

ENV PORT=8000
ENV PYTHONUNBUFFERED=1
# Mount a Railway volume at /data and set DATA_DIR=/data to persist live games
ENV DATA_DIR=/data
EXPOSE 8000

# Python reads PORT from env — no shell variable expansion required
CMD ["python", "run.py"]
