FROM python:3.12-slim

WORKDIR /app

COPY main.py ./

RUN pip install --no-cache-dir "mcp<2" httpx

EXPOSE 8000

CMD ["python", "main.py"]
