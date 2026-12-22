FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY audit.py .
CMD ["python", "audit.py", "--inventory", "inventory.yaml"]
