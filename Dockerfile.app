FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/receipt-inbox
RUN groupadd --system --gid 10001 receipt && useradd --system --uid 10001 --gid receipt --home-dir /home/receipt receipt \
    && mkdir -p /var/lib/receipt-inbox/media \
    && chown -R 10001:10001 /var/lib/receipt-inbox
COPY pyproject.toml ./
COPY application ./application
RUN pip install --no-cache-dir .
EXPOSE 8000
USER 10001:10001
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).read()"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
