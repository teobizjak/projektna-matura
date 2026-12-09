# Slika za streznik (deluje tudi na ARM, npr. Oracle Ampere)
FROM python:3.11-slim

# ffmpeg za montazo, pisava za kartice in podnapise
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-liberation fontconfig \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Podatki in AI model ostanejo v mapi /data (volumen) tudi po ponovni gradnji
ENV DATA_DIR=/data \
    HF_HOME=/data/hf \
    PYTHONUNBUFFERED=1

VOLUME /data
EXPOSE 8000

# En delavec z vec nitmi (vrsta montaz je v tem procesu)
CMD ["gunicorn", "-w", "1", "--threads", "4", "-b", "0.0.0.0:8000", "--timeout", "120", "app:app"]
