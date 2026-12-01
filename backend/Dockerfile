# Imagem do backend: a mesma serve a API (gunicorn) e o ETL (manage.py ingest), muda só o comando.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_RAW_DIR=/app/data/raw \
    LOG_DIR=/app/logs

WORKDIR /app/backend

# dependências antes do código: mudar um .py não reinstala tudo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# a chave aqui só serve para o collectstatic rodar no build; a de verdade vem do ambiente
RUN DJANGO_SECRET_KEY=build DATABASE_URL=sqlite:// python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "docker/api.sh"]
