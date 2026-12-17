FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
WORKDIR /home/app
RUN pip install --no-cache-dir streamlit==1.44.1 requests==2.32.3
COPY frontend ./frontend
USER app
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3)"
CMD ["streamlit","run","frontend/app.py","--server.address=0.0.0.0","--server.port=8501","--server.headless=true"]
