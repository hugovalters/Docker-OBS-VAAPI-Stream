FROM python:3.11-slim

# ffprobe is used to read track and video length
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY valtersit_dj_v1.py .

CMD ["python", "-u", "valtersit_dj_v1.py"]
