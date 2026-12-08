#!/usr/bin/env bash
# Script de build usado pelo Render (ou qualquer PaaS): instala, junta os estáticos e migra o banco.
set -o errexit
pip install -r requirements.txt
cd link
python manage.py collectstatic --no-input
python manage.py migrate --no-input
