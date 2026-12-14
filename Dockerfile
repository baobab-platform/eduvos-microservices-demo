ARG SERVICE=orders
FROM python:3.13-slim AS common
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/common.py /app/common.py
RUN mkdir /data && chown 10001:10001 /data

FROM common AS orders-assets
COPY services/webui.py /app/webui.py
COPY services/web /app/web
COPY docs/openapi.yaml /app/web/openapi.yaml

FROM common AS inventory-assets

FROM ${SERVICE}-assets AS runtime
ARG SERVICE
COPY services/${SERVICE}.py /app/service.py
USER 10001:10001
ENV DB_PATH=/data/state.sqlite
CMD ["python", "/app/service.py"]
