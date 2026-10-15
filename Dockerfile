# Imagen de la consola. Se fija la etiqueta de Debian para que las compilaciones sean repetibles.
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/tmp

# Usuario sin privilegios (uid 10001). Sin shell ni directorio home escribible.
RUN groupadd --system --gid 10001 consola \
 && useradd --system --uid 10001 --gid consola --no-create-home \
        --home-dir /nonexistent --shell /usr/sbin/nologin consola

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Solo lo necesario para ejecutar: nada de tests, dev, datos ni secretos.
COPY main.py ./
COPY consola/ ./consola/
COPY reglas/ ./reglas/
COPY sql/ ./sql/
COPY .streamlit/ ./.streamlit/

USER 10001:10001

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).status == 200 else 1)"

CMD ["streamlit", "run", "main.py", "--server.address=0.0.0.0"]
