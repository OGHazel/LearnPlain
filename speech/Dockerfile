# Aussprache-Dienst. PyTorch mit CUDA kommt aus dem Basis-Image.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pron_server.py .
EXPOSE 8001
CMD ["python", "pron_server.py", "--host", "0.0.0.0", "--port", "8001"]
