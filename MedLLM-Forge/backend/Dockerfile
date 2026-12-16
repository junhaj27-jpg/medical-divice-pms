FROM python:3.11.12-slim
WORKDIR /app
COPY requirements.txt .
COPY requirements-v2.txt .
COPY requirements-v3.txt .
COPY requirements-v4.txt .
RUN pip install --no-cache-dir -r requirements-v4.txt
COPY . .
CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8000"]
