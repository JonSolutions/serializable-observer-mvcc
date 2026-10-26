FROM python:3.12-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_DEFAULT_TIMEOUT=600 PIP_RETRIES=20
RUN pip install --no-cache-dir pytest==8.4.1
WORKDIR /app
COPY app /app
RUN chmod -R a+rX /app
