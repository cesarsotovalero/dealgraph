FROM node:26-trixie-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build -- --outDir /built

FROM python:3.13-slim-trixie
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
# The dependencies on their own first, so that a source change does not install them again.
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
COPY --from=web /built ./src/dealgraph/web
RUN uv sync --locked --no-dev --no-editable
# Writable, because decisions about names and answers to questions are stored next to the documents.
COPY --chown=nobody example/tallmora /data/tallmora
COPY --chown=nobody example/tallmora.db /data/
RUN chown nobody /data
USER nobody
VOLUME /data
EXPOSE 8080
ENTRYPOINT ["/app/.venv/bin/dealgraph"]
CMD ["serve", "/data/tallmora", "--host", "0.0.0.0"]
