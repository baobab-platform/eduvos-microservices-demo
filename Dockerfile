FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/common.py /app/common.py
ARG SERVICE
COPY services/${SERVICE}.py /app/service.py
COPY services/dashboard.html services/api.html services/architecture.html /app/
RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001
ENV DB_PATH=/data/state.sqlite
CMD ["python", "/app/service.py"]
