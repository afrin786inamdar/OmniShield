FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY scripts scripts
ENV HF_HOME=/models
RUN python scripts/download_models.py
RUN useradd --create-home omni && mkdir /data && chown omni /data
USER omni
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
