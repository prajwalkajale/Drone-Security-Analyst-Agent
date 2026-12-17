FROM python:3.11-slim

WORKDIR /app
COPY src/ /app/src/
COPY data/ /app/data/
COPY web/ /app/web/

ENV PYTHONPATH=/app/src
ENV HOST=0.0.0.0
ENV PORT=8000

EXPOSE 8000
CMD ["python", "-m", "drone_analyst.web"]
