FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    nginx \
    supervisor \
    pdns-server \
    pdns-backend-sqlite3 \
    sqlite3 \
    python3 \
    python3-venv \
    python3-pip \
    curl \
    && rm -rf /var/lib/apt/lists/*

# App
WORKDIR /opt/redrockbox
COPY app /opt/redrockbox/app
COPY requirements.txt /opt/redrockbox/requirements.txt

RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r /opt/redrockbox/requirements.txt

# Config
COPY docker/nginx.conf /etc/nginx/nginx.conf
COPY docker/supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY docker/pdns.conf /etc/powerdns/pdns.conf

# Data directories
RUN mkdir -p /data /data/logs /data/run \
    && chown -R www-data:www-data /data

EXPOSE 8080 53/udp 53/tcp

CMD ["/usr/bin/supervisord","-n","-c","/etc/supervisor/supervisord.conf"]
