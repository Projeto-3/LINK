"""Avisa donos de projetos que estão há mais de 6 meses sem publicar relatório.

Agende para rodar uma vez por semana (cron, Render Cron Job, GitHub Actions...):
    python manage.py lembretes_relatorios
Não repete o aviso para o mesmo projeto em menos de 30 dias.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from link_app.models import Notificacao, Projeto
from link_app.notificacoes import notificar


class Command(BaseCommand):
    help = "Notifica donos de projetos com relatório semestral em atraso."

    def handle(self, *args, **opcoes):
        agora = timezone.now()
        limite = agora - timedelta(days=180)
        enviados = 0
        for p in Projeto.objects.filter(aprovado=True, criado_em__lt=limite).select_related("dono"):
            if p.relatorios.filter(criado_em__gte=limite).exists():
                continue
            texto = f"O projeto {p.nome} está há mais de 6 meses sem relatório. Publique o relatório semestral."
            if Notificacao.objects.filter(usuario=p.dono, texto=texto, criado_em__gte=agora - timedelta(days=30)).exists():
                continue
            notificar(p.dono, texto, f"/projetos/{p.pk}/relatorios/novo/")
            enviados += 1
        self.stdout.write(self.style.SUCCESS(f"{enviados} lembrete(s) enviado(s)."))
