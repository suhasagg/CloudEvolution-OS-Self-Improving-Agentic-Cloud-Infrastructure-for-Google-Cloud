FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml ./
COPY cloudevolution ./cloudevolution
ARG EXTRAS=api
RUN pip install --no-cache-dir ".[${EXTRAS}]" && useradd --uid 10001 --create-home app && mkdir /data && chown app /data
USER 10001
ENV CLOUDEVOLUTION_DB=/data/evidence.db
EXPOSE 8080
CMD ["uvicorn","cloudevolution.api:app","--host","0.0.0.0","--port","8080"]
