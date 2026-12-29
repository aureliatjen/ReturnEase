FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . /app/backend/
RUN python backend/encoder_setup.py
ENV HOME=/tmp OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
USER 10001
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
