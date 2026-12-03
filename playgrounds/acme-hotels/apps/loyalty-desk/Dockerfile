FROM python:3.15-slim-bookworm@sha256:498829c717b1e59fc42f0e7865eafe4e04ca0f70a3769d4ae70ba218df54507c

WORKDIR /app
RUN pip install --no-cache-dir boto3==1.42.97
COPY loyalty.py register.py .
COPY tests ./tests
USER nobody

EXPOSE 8080 8090
CMD ["python", "loyalty.py"]
