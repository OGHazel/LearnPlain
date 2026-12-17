# Aussprache-Dienst. Standard: PyTorch für die CPU (läuft auf jedem Rechner).
# Mit NVIDIA-Karte baut docker-compose.gpu.yml dasselbe Image mit CUDA-PyTorch.
FROM python:3.14-slim
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url ${TORCH_INDEX}
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pron_server.py .
EXPOSE 8001
CMD ["python", "pron_server.py", "--host", "0.0.0.0", "--port", "8001", "--cpu"]
