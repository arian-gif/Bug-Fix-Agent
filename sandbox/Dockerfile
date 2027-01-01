# The build context is the repo being tested, not this project.
# Installing needs the network, so it happens here. Tests run later without it.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /work

COPY . /work
RUN pip install --no-cache-dir pytest==8.4.2 && pip install --no-cache-dir -e .

RUN useradd --uid 1000 --create-home runner
USER runner
