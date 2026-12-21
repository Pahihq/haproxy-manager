FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home --home-dir /var/lib/haproxy-manager manager
WORKDIR /app
COPY requirements-auth.txt ./
RUN pip install --no-cache-dir -r requirements-auth.txt
COPY *.py ./
COPY static/ static/
COPY scripts/install_agent.py scripts/install_agent.py
ENV CONTROL_BIND=0.0.0.0 CONTROL_DATA=/var/lib/haproxy-manager
USER manager
EXPOSE 8790
CMD ["python", "server.py"]
