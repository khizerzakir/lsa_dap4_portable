FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends wget cdo ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements*.txt .
RUN pip install --no-cache-dir -r requirements-icechunk.txt
COPY . .
ENTRYPOINT ["python", "pilot.py"]
