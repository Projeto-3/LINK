"""API REST pública e somente leitura (projetos aprovados e números gerais).

Dados de contato e informações pessoais não são expostos.
"""
from django.db.models import Q, Sum
from rest_framework import serializers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Demanda, Doacao, HoraVoluntaria, Projeto, Relatorio


class DemandaSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source="get_status_display")

    class Meta:
        model = Demanda
        fields = ("id", "nome", "descricao", "status", "prazo")


class RelatorioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Relatorio
        fields = ("id", "titulo", "descricao", "criado_em")


class ProjetoListaSerializer(serializers.ModelSerializer):
    area_atuacao = serializers.CharField(source="get_area_atuacao_display")
    responsavel = serializers.CharField(source="dono.nome_completo")
    capa = serializers.SerializerMethodField()

    class Meta:
        model = Projeto
        fields = ("id", "nome", "descricao", "area_atuacao", "cidade", "responsavel", "capa",
                  "latitude", "longitude")

    def get_capa(self, obj):
        request = self.context.get("request")
        return request.build_absolute_uri(obj.capa.url) if obj.capa and request else None


class ProjetoDetalheSerializer(ProjetoListaSerializer):
    demandas = DemandaSerializer(many=True)
    relatorios = RelatorioSerializer(many=True)
    total_doado = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_voluntarios = serializers.IntegerField(source="total_voluntarios_aprovados")
    nota_media = serializers.FloatField()

    class Meta(ProjetoListaSerializer.Meta):
        fields = ProjetoListaSerializer.Meta.fields + (
            "demandas", "relatorios", "total_doado", "total_voluntarios", "nota_media")


class ProjetoViewSet(viewsets.ReadOnlyModelViewSet):
    """Lista e detalha projetos. Filtros: ?q=, ?cidade=, ?area=."""

    def get_queryset(self):
        qs = Projeto.objects.filter(aprovado=True).select_related("dono")
        p = self.request.query_params
        if p.get("q"):
            qs = qs.filter(Q(nome__icontains=p["q"]) | Q(descricao__icontains=p["q"]))
        if p.get("cidade"):
            qs = qs.filter(cidade__icontains=p["cidade"])
        if p.get("area"):
            qs = qs.filter(area_atuacao=p["area"])
        return qs

    def get_serializer_class(self):
        return ProjetoDetalheSerializer if self.action == "retrieve" else ProjetoListaSerializer


class EstatisticasView(APIView):
    """Números gerais do LINK."""

    def get(self, request):
        return Response({
            "projetos": Projeto.objects.filter(aprovado=True).count(),
            "cidades": Projeto.objects.filter(aprovado=True).values("cidade").distinct().count(),
            "horas_voluntarias": float(HoraVoluntaria.objects.aggregate(t=Sum("horas"))["t"] or 0),
            "total_doado": float(Doacao.objects.filter(status="confirmada").aggregate(t=Sum("valor"))["t"] or 0),
        })
