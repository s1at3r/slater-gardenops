FROM python:3.12-slim
RUN pip install --no-cache-dir "paho-mqtt>=2.1"
COPY simulate.py /simulate.py
ENTRYPOINT ["python", "-u", "/simulate.py"]
