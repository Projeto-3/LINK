"""Selos de reconhecimento do voluntário (calculados a partir da atividade real)."""
from django.db.models import Sum

from .models import Doacao, HoraVoluntaria, TipoDoUsuario, Voluntariado


def horas_totais(usuario):
    return HoraVoluntaria.objects.filter(
        voluntariado__voluntario=usuario).aggregate(t=Sum("horas"))["t"] or 0


def selos(usuario):
    """Lista de dicts {nome, descricao, icone, conquistado}."""
    horas = horas_totais(usuario)
    projetos = Voluntariado.objects.filter(voluntario=usuario, status=Voluntariado.Status.APROVADO).count()
    doacoes = Doacao.objects.filter(doador=usuario, status=Doacao.Status.CONFIRMADA).count()
    return [
        {"nome": "Primeiro passo", "descricao": "Teve uma candidatura aprovada.",
         "icone": "bi-flag", "conquistado": projetos >= 1},
        {"nome": "10 horas", "descricao": "10 horas de voluntariado registradas.",
         "icone": "bi-clock-history", "conquistado": horas >= 10},
        {"nome": "50 horas", "descricao": "50 horas de voluntariado registradas.",
         "icone": "bi-award", "conquistado": horas >= 50},
        {"nome": "Multiplicador", "descricao": "Voluntário em 3 projetos diferentes.",
         "icone": "bi-diagram-3", "conquistado": projetos >= 3},
        {"nome": "Apoiador", "descricao": "Teve uma doação confirmada.",
         "icone": "bi-heart", "conquistado": doacoes >= 1},
        {"nome": "Embaixador", "descricao": "Faz parte da rede de embaixadores.",
         "icone": "bi-megaphone", "conquistado": usuario.tipo == TipoDoUsuario.EMBAIXADOR},
    ]
