FROM python:3.15-slim-bookworm@sha256:703fe652e2a2e47adbeaad9e7513221004a80f013c7c2e01a5ddccf2854c43cc

WORKDIR /app
COPY desk.py .
COPY tests ./tests
USER nobody

EXPOSE 8088 8089
CMD ["python", "desk.py"]
