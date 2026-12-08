FROM python:3.11-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libexpat1 >/dev/null && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
WORKDIR /repo
