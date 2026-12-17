FROM python:3.15-slim-bookworm@sha256:703fe652e2a2e47adbeaad9e7513221004a80f013c7c2e01a5ddccf2854c43cc

WORKDIR /app
RUN pip install --no-cache-dir boto3==1.42.97
COPY loyalty.py register.py .
COPY tests ./tests
USER nobody

EXPOSE 8080 8090
CMD ["python", "loyalty.py"]
