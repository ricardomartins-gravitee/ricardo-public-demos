FROM python:3.15-slim-bookworm@sha256:d774b04182cb28e408cc2857045ca7de23fcd4e813e901ea7c7038c0f43c8017

WORKDIR /app
COPY desk.py .
COPY tests ./tests
USER nobody

EXPOSE 8088 8089
CMD ["python", "desk.py"]
