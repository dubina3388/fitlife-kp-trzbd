# pg_dump/pg_restore той же версии, что и сервер СУБД
FROM postgres:16
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* && python3 -m venv /venv
COPY requirements.txt /srv/requirements.txt
RUN /venv/bin/pip install --no-cache-dir -r /srv/requirements.txt
COPY main.py /srv/main.py
WORKDIR /srv
RUN mkdir -p /backups /logs && chown -R postgres:postgres /backups /logs
USER postgres
EXPOSE 8001
ENTRYPOINT []
CMD ["/venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
