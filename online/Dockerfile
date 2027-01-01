# The web app, the worker and the daily backup all run from this. Build it from the main folder.
# It starts from the database's own image, so the backup programs are always of the same version.
FROM postgres:17
COPY --from=astral/uv:0.14.0 /uv /usr/local/bin/uv
WORKDIR /tool/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN UV_PYTHON_INSTALL_DIR=/tool/python uv sync --frozen --no-install-project --no-cache --python 3.13 --managed-python
COPY backend/app app
COPY frontend ../frontend
RUN useradd --system tool && mkdir -p /saved/files /saved/backups && chown -R tool /saved
USER tool
ENV PATH=/tool/backend/.venv/bin:$PATH FILES_FOLDER=/saved/files BACKUPS_FOLDER=/saved/backups TZ=Asia/Kolkata
ENTRYPOINT []
