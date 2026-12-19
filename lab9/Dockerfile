FROM python:3.12-slim-trixie
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libgl1 libglib2.0-0t64 libgomp1 libsm6 libxext6 libxrender1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY pdf/ pdf/
COPY gold/ gold/
ENV PYTHONUNBUFFERED=1 OMP_THREAD_LIMIT=1
CMD ["sh","-c","python main.py && python verify.py"]
