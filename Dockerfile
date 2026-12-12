FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home relay
WORKDIR /app
COPY *.py ./
COPY sandbox/ sandbox/
COPY web/ web/
RUN mkdir /data && chown relay:relay /data
USER relay
ENV RELAY_HOST=0.0.0.0 RELAY_DATA=/data PYTHONDONTWRITEBYTECODE=1
VOLUME ["/data"]
EXPOSE 18875
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18875/health', timeout=3)"
CMD ["python","server.py"]
