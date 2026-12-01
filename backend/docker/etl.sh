#!/bin/sh
# ETL no Docker: a carga completa ao subir e, se ETL_INTERVALO_HORAS > 0, uma atualização a cada intervalo.
#
# A primeira carga usa o cache de data/raw (baixa só o que falta). As seguintes usam --atualizar-cache: baixam
# os arquivos de novo e o ingest compara o hash; o que não mudou na fonte é pulado sem tocar no banco.
# Uma carga com falha não derruba o agendamento: o erro fica no log e na tabela execucao_etl.
#
# Plano B: se alguma fonte estiver fora do ar na primeira carga, os indicadores que ficaram sem dados vêm do
# snapshot versionado em data/snapshot/ (manage.py snapshot). Com tudo carregado, ele não faz nada.

INTERVALO_HORAS="${ETL_INTERVALO_HORAS:-0}"

python manage.py ingest || echo "etl: a carga inicial terminou com falhas (ver logs/ingestao.log)"
python manage.py snapshot || echo "etl: não foi possível completar com o snapshot (ver logs/ingestao.log)"

if [ "$INTERVALO_HORAS" -le 0 ]; then
    echo "etl: sem agendamento (ETL_INTERVALO_HORAS=0)"
    exit 0
fi

while true; do
    echo "etl: próxima atualização em ${INTERVALO_HORAS}h"
    sleep "$((INTERVALO_HORAS * 3600))"
    python manage.py ingest --atualizar-cache || echo "etl: a atualização terminou com falhas (ver logs/ingestao.log)"
done
