FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
WORKDIR /app
COPY server.py calls.json index.html app.js app.css ./
COPY tests/*.py ./tests/
RUN useradd --system --uid 10001 --no-create-home app \
 && pip uninstall -y pip
USER app
ENV HTTP_PORT=8080 CALLS_FILE=/app/calls.json
EXPOSE 8080
CMD ["python", "server.py"]
