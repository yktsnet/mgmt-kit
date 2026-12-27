# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app/board
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# board reads ladder.md (first version of the definition) and the usage data at their locations in the repo.
# The build context is board/, so copy the rest of the repo from the additional context "repo"
COPY --from=repo ladder/docs/ladder.md /app/ladder/docs/ladder.md
COPY --from=repo usage/tools/usage /app/usage/tools/usage
COPY . .

# Settings, review states, hiring stages, and records live in SQLite. Keep them in a volume so they survive when the container is recreated
ENV BOARD_DB=/data/board.db
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
