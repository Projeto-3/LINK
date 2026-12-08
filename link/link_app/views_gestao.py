"""Painel da gestão: números, gráficos e exportação em CSV."""
import csv
from datetime import timedelta
from collections import OrderedDict

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .models import (CandidaturaEmbaixador, CustomUser, Doacao, HoraVoluntaria, Projeto,
                     TipoDoUsuario, Voluntariado)
from .permissoes import permissao_necessaria, pode


@permissao_necessaria("permitir_projeto")
def gestao(request):
    hoje = timezone.now()
    doacoes_mes = OrderedDict()
    inicio = (hoje.replace(day=1) - timedelta(days=330)).replace(day=1)
    for linha in (Doacao.objects.filter(status=Doacao.Status.CONFIRMADA, criado_em__gte=inicio)
                  .annotate(m=TruncMonth("criado_em")).values("m").annotate(t=Sum("valor")).order_by("m")):
        doacoes_mes[linha["m"].strftime("%m/%Y")] = float(linha["t"])

    tipos = dict(TipoDoUsuario.choices)
    por_tipo = {tipos[l["tipo"]]: l["n"] for l in CustomUser.objects.values("tipo").annotate(n=Count("id"))}
    por_cidade = {l["cidade"]: l["n"] for l in Projeto.objects.filter(aprovado=True).values("cidade")
                  .annotate(n=Count("id")).order_by("-n")[:8]}

    contexto = {
        "kpis": {
            "usuarios": CustomUser.objects.filter(is_active=True).count(),
            "projetos": Projeto.objects.filter(aprovado=True).count(),
            "pendentes": Projeto.objects.filter(aprovado=False).count(),
            "voluntarios": Voluntariado.objects.filter(status="aprovado").count(),
            "horas": int(HoraVoluntaria.objects.aggregate(t=Sum("horas"))["t"] or 0),
            "doado": Doacao.objects.filter(status=Doacao.Status.CONFIRMADA).aggregate(t=Sum("valor"))["t"] or 0,
        },
        "graficos": {"doacoes_mes": doacoes_mes, "por_tipo": por_tipo, "por_cidade": por_cidade},
        "candidaturas": CandidaturaEmbaixador.objects.filter(
            status=CandidaturaEmbaixador.Status.PENDENTE).select_related("usuario"),
        "pendentes": Projeto.objects.filter(aprovado=False).select_related("dono"),
    }
    return render(request, "gestao.html", contexto)


def _seguro(valor):
    """Evita injeção de fórmulas em planilhas (células que começam com = + - @)."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@") else texto


EXPORTACOES = {
    "projetos": ("visualizar_projetos", ["id", "nome", "cidade", "área", "responsável", "aprovado", "criado em"]),
    "doacoes": ("visualizar_doacoes", ["id", "projeto", "doador", "valor", "status", "data"]),
    "voluntarios": ("visualizar_voluntarios", ["id", "projeto", "voluntário", "cidade", "status", "horas"]),
}


@login_required
def exportar_csv(request, tipo):
    if tipo not in EXPORTACOES:
        raise Http404
    permissao, cabecalho = EXPORTACOES[tipo]
    if not pode(request.user, permissao):
        raise PermissionDenied
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f'attachment; filename="link-{tipo}.csv"'
    resposta.write("\ufeff")  # BOM: o Excel abre acentos corretamente
    w = csv.writer(resposta, delimiter=";")
    w.writerow(cabecalho)
    if tipo == "projetos":
        for p in Projeto.objects.select_related("dono"):
            w.writerow(map(_seguro, [p.pk, p.nome, p.cidade, p.get_area_atuacao_display(),
                                     p.dono.nome_completo, "sim" if p.aprovado else "não",
                                     p.criado_em.strftime("%d/%m/%Y")]))
    elif tipo == "doacoes":
        for d in Doacao.objects.select_related("projeto", "doador"):
            w.writerow(map(_seguro, [d.pk, d.projeto.nome, d.doador.nome_completo, d.valor,
                                     d.get_status_display(), d.criado_em.strftime("%d/%m/%Y %H:%M")]))
    else:
        for v in Voluntariado.objects.select_related("projeto", "voluntario").annotate(h=Sum("horas__horas")):
            w.writerow(map(_seguro, [v.pk, v.projeto.nome, v.voluntario.nome_completo, v.voluntario.cidade,
                                     v.get_status_display(), v.h or 0]))
    return resposta
