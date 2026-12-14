# Imagen minimalista (Alpine), usuario no-root, sin credenciales embebidas.
FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN addgroup -S app && adduser -S -G app -H -s /sbin/nologin app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
USER app
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:5000/health || exit 1
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "2", "--worker-tmp-dir", "/dev/shm", "app:app"]
