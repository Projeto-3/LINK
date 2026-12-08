from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import pix
from .forms import (AvaliacaoForm, CadastroForm, DemandaForm, DoacaoForm, FotoProjetoForm,
                    HoraVoluntariaForm, PerfilForm, ProjetoForm, RelatorioForm, VoluntariadoForm)
from .models import (AreaDeAtuacao, Avaliacao, CustomUser, Demanda, Depoimento, Doacao, FotoProjeto,
                     HoraVoluntaria, Projeto, TipoDoUsuario, Voluntariado)
from .notificacoes import enviar_confirmacao_email, notificar
from .permissoes import permissao_necessaria, pode
from .selos import horas_totais, selos

POR_PAGINA = 9


def _projeto_do_dono(request, pk):
    """Projeto que o usuário logado pode gerenciar (dono ou superusuário)."""
    projeto = get_object_or_404(Projeto, pk=pk)
    if projeto.dono_id != request.user.id and not request.user.is_superuser:
        raise PermissionDenied
    return projeto


# ---------- páginas públicas ----------

def home(request):
    aprovados = Projeto.objects.filter(aprovado=True)
    contexto = {
        "destaques": aprovados.exclude(capa="")[:3] or aprovados[:3],
        "depoimentos": Depoimento.objects.filter(ativo=True)[:3],
        "total_projetos": aprovados.count(),
        "total_voluntarios": CustomUser.objects.filter(
            tipo__in=[TipoDoUsuario.VOLUNTARIO, TipoDoUsuario.EMBAIXADOR]).count(),
        "total_horas": int(HoraVoluntaria.objects.aggregate(t=Sum("horas"))["t"] or 0),
        "total_doado": Doacao.objects.filter(status=Doacao.Status.CONFIRMADA).aggregate(
            t=Sum("valor"))["t"] or 0,
        "total_cidades": aprovados.values("cidade").distinct().count(),
    }
    return render(request, "home.html", contexto)


def cadastro(request):
    if request.user.is_authenticated:
        return redirect("painel")
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)
        enviar_confirmacao_email(usuario)
        messages.success(request, "Conta criada! Enviamos um e-mail para confirmar o seu endereço.")
        return redirect("painel")
    return render(request, "cadastro.html", {"form": form})


ORDENACOES = {
    "recentes": ("-criado_em", "Mais recentes"),
    "nome": ("nome", "Nome (A–Z)"),
    "voluntarios": ("-n_voluntarios", "Mais voluntários"),
    "avaliacao": ("-nota", "Melhor avaliados"),
}


def projetos(request):
    lista = Projeto.objects.filter(aprovado=True).annotate(
        n_voluntarios=Count("voluntarios", filter=Q(voluntarios__status="aprovado"), distinct=True),
        nota=Avg("avaliacoes__nota", filter=Q(avaliacoes__visivel=True)))
    q = request.GET.get("q", "").strip()
    cidade = request.GET.get("cidade", "").strip()
    area = request.GET.get("area", "").strip()
    ordem = request.GET.get("ordem", "recentes")
    if ordem not in ORDENACOES:
        ordem = "recentes"
    if q:
        lista = lista.filter(Q(nome__icontains=q) | Q(descricao__icontains=q))
    if cidade:
        lista = lista.filter(cidade__icontains=cidade)
    if area:
        lista = lista.filter(area_atuacao=area)
    lista = lista.order_by(ORDENACOES[ordem][0], "-criado_em")
    pagina = Paginator(lista, POR_PAGINA).get_page(request.GET.get("pagina"))
    return render(request, "projetos_lista.html", {
        "pagina": pagina, "q": q, "cidade": cidade, "area": area, "ordem": ordem,
        "areas": AreaDeAtuacao.choices,
        "ordenacoes": [(k, v[1]) for k, v in ORDENACOES.items()],
    })


def _pode_avaliar(usuario, projeto):
    """Quem participou de verdade (voluntário aprovado ou doador confirmado), exceto o dono."""
    if not usuario.is_authenticated or projeto.dono_id == usuario.id:
        return False
    return (projeto.voluntarios.filter(voluntario=usuario, status=Voluntariado.Status.APROVADO).exists()
            or projeto.doacoes.filter(doador=usuario, status=Doacao.Status.CONFIRMADA).exists())


def projeto_detalhe(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk)
    logado = request.user.is_authenticated
    eh_dono = logado and (projeto.dono_id == request.user.id or request.user.is_superuser)
    eh_gestor = logado and pode(request.user, "permitir_projeto")
    if not projeto.aprovado and not (eh_dono or eh_gestor):
        raise PermissionDenied
    voluntariado = projeto.voluntarios.filter(voluntario=request.user).first() if logado else None
    avaliacoes = projeto.avaliacoes.filter(visivel=True).select_related("usuario")
    if eh_gestor:
        avaliacoes = projeto.avaliacoes.select_related("usuario")
    return render(request, "projeto_detalhe.html", {
        "projeto": projeto,
        "demandas": projeto.demandas.all(),
        "relatorios": projeto.relatorios.all(),
        "fotos": projeto.fotos.all(),
        "avaliacoes": avaliacoes,
        "nota_media": projeto.nota_media,
        "eh_dono": eh_dono,
        "eh_gestor": eh_gestor,
        "voluntariado": voluntariado,
        "equipe": projeto.voluntarios.filter(status=Voluntariado.Status.APROVADO).select_related(
            "voluntario") if eh_dono else None,
        "pode_voluntariar": pode(request.user, "voluntariar"),
        "pode_doar": pode(request.user, "fazer_doacao"),
        "pode_avaliar": _pode_avaliar(request.user, projeto),
        "total_voluntarios": projeto.total_voluntarios_aprovados,
    })


def embaixadores(request):
    lista = CustomUser.objects.filter(tipo=TipoDoUsuario.EMBAIXADOR, is_active=True)
    cidade = request.GET.get("cidade", "").strip()
    if cidade:
        lista = lista.filter(cidade__icontains=cidade)
    return render(request, "embaixadores.html", {"embaixadores": lista, "cidade": cidade})


def mapa(request):
    return render(request, "mapa.html", {"areas": AreaDeAtuacao.choices})


def mapa_dados(request):
    itens = []
    for p in Projeto.objects.filter(aprovado=True, latitude__isnull=False):
        itens.append({
            "id": p.pk, "nome": p.nome, "cidade": p.cidade, "area": p.area_atuacao,
            "area_nome": p.get_area_atuacao_display(), "lat": p.latitude, "lng": p.longitude,
            "url": f"/projetos/{p.pk}/", "resumo": p.descricao[:110],
        })
    return JsonResponse({"projetos": itens})


# ---------- área logada ----------

@login_required
def painel(request):
    usuario = request.user
    contexto = {"horas": horas_totais(usuario), "selos": selos(usuario),
                "ultimas_notificacoes": usuario.notificacoes.filter(lida=False)[:5]}
    if pode(usuario, "cadastrar_projetos"):
        meus = usuario.projetos.annotate(
            pendentes=Count("voluntarios", filter=Q(voluntarios__status=Voluntariado.Status.PENDENTE)))
        contexto["meus_projetos"] = meus
        contexto["pedidos"] = Voluntariado.objects.filter(
            projeto__dono=usuario, status=Voluntariado.Status.PENDENTE).select_related("voluntario", "projeto")
        contexto["doacoes_pendentes"] = Doacao.objects.filter(
            projeto__dono=usuario, status=Doacao.Status.PENDENTE).select_related("doador", "projeto")
        limite = timezone.now() - timedelta(days=180)
        contexto["relatorios_atrasados"] = [
            p for p in meus.filter(aprovado=True, criado_em__lt=limite)
            if not p.relatorios.filter(criado_em__gte=limite).exists()]
    if pode(usuario, "permitir_projeto"):
        contexto["projetos_pendentes"] = Projeto.objects.filter(aprovado=False).select_related("dono")
    contexto["meus_voluntariados"] = usuario.voluntariados.select_related("projeto").annotate(
        total_horas=Sum("horas__horas"))
    contexto["minhas_doacoes"] = usuario.doacoes.select_related("projeto")
    contexto["candidatura_embaixador"] = usuario.candidaturas_embaixador.filter(status="pendente").first()
    return render(request, "painel.html", contexto)


@login_required
def perfil(request):
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dados atualizados.")
        return redirect("perfil")
    return render(request, "perfil.html", {"form": form})


@permissao_necessaria("cadastrar_projetos")
def projeto_novo(request):
    form = ProjetoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        projeto = form.save(commit=False)
        projeto.dono = request.user
        projeto.save()
        messages.success(request, "Projeto enviado! Ele aparecerá no site depois de aprovado pela gestão.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Cadastrar projeto",
                                         "botao": "Enviar para aprovação", "multipart": True})


@permissao_necessaria("atualizar_dados_meu_projeto")
def projeto_editar(request, pk):
    projeto = _projeto_do_dono(request, pk)
    form = ProjetoForm(request.POST or None, request.FILES or None, instance=projeto)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Projeto atualizado.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": f"Editar {projeto.nome}",
                                         "botao": "Salvar", "voltar": projeto, "multipart": True})


@permissao_necessaria("atualizar_dados_meu_projeto")
def foto_nova(request, pk):
    projeto = _projeto_do_dono(request, pk)
    form = FotoProjetoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        foto = form.save(commit=False)
        foto.projeto = projeto
        foto.save()
        messages.success(request, "Foto adicionada à galeria.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Adicionar foto à galeria",
                                         "botao": "Enviar foto", "voltar": projeto, "multipart": True})


@require_POST
@permissao_necessaria("atualizar_dados_meu_projeto")
def foto_excluir(request, pk):
    foto = get_object_or_404(FotoProjeto, pk=pk)
    _projeto_do_dono(request, foto.projeto_id)
    foto.imagem.delete(save=False)
    foto.delete()
    messages.success(request, "Foto removida.")
    return redirect("projeto_detalhe", pk=foto.projeto_id)


@permissao_necessaria("atualizar_dados_meu_projeto")
def demanda_nova(request, pk):
    projeto = _projeto_do_dono(request, pk)
    form = DemandaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        demanda = form.save(commit=False)
        demanda.projeto = projeto
        demanda.save()
        messages.success(request, "Demanda publicada.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Nova demanda",
                                         "botao": "Publicar", "voltar": projeto})


@permissao_necessaria("atualizar_dados_meu_projeto")
def demanda_editar(request, pk):
    demanda = get_object_or_404(Demanda, pk=pk)
    projeto = _projeto_do_dono(request, demanda.projeto_id)
    form = DemandaForm(request.POST or None, instance=demanda)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Demanda atualizada.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Editar demanda",
                                         "botao": "Salvar", "voltar": projeto})


@permissao_necessaria("enviar_relatorios_semestrais")
def relatorio_novo(request, pk):
    projeto = _projeto_do_dono(request, pk)
    form = RelatorioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        relatorio = form.save(commit=False)
        relatorio.projeto = projeto
        relatorio.save()
        messages.success(request, "Relatório publicado.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Novo relatório",
                                         "botao": "Publicar", "voltar": projeto})


@permissao_necessaria("voluntariar")
def voluntariar(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk, aprovado=True)
    if projeto.voluntarios.filter(voluntario=request.user).exists():
        messages.info(request, "Você já se candidatou a este projeto.")
        return redirect("projeto_detalhe", pk=pk)
    form = VoluntariadoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        v = form.save(commit=False)
        v.voluntario, v.projeto = request.user, projeto
        v.save()
        notificar(projeto.dono, f"{request.user.nome_completo} quer ser voluntário(a) em {projeto.nome}.",
                  "/painel/")
        messages.success(request, "Candidatura enviada! O responsável pelo projeto vai analisar.")
        return redirect("projeto_detalhe", pk=pk)
    return render(request, "form.html", {"form": form, "titulo": f"Voluntariar em {projeto.nome}",
                                         "botao": "Quero ajudar", "voltar": projeto})


@permissao_necessaria("fazer_doacao")
def doar(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk, aprovado=True)
    form = DoacaoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.save(commit=False)
        d.doador, d.projeto = request.user, projeto
        d.save()
        notificar(projeto.dono, f"{request.user.nome_completo} registrou uma doação de R$ {d.valor} "
                  f"para {projeto.nome}. Confirme quando receber.", "/painel/")
        return redirect("doacao_detalhe", pk=d.pk)
    return render(request, "form.html", {
        "form": form, "titulo": f"Doar para {projeto.nome}", "botao": "Continuar", "voltar": projeto,
        "aviso": ("Você será levado(a) a um QR Code Pix que envia o valor direto para o projeto."
                  if projeto.chave_pix else
                  "Este projeto ainda não cadastrou uma chave Pix. Registre a doação e combine o "
                  "pagamento pelos contatos da página do projeto."),
    })


@login_required
def doacao_detalhe(request, pk):
    d = get_object_or_404(Doacao.objects.select_related("projeto", "doador"), pk=pk)
    if request.user not in (d.doador, d.projeto.dono) and not request.user.is_superuser:
        raise PermissionDenied
    codigo = qr = None
    if d.projeto.chave_pix:
        codigo = pix.payload_pix(d.projeto.chave_pix, d.projeto.nome, d.projeto.cidade,
                                 valor=d.valor, txid=f"LINK{d.pk}")
        qr = pix.qr_svg(codigo)
    return render(request, "doacao.html", {"doacao": d, "codigo_pix": codigo, "qr": qr,
                                           "eh_dono": d.projeto.dono_id == request.user.id or request.user.is_superuser})


@require_POST
@permissao_necessaria("receber_not_doacoes")
def doacao_confirmar(request, pk):
    d = get_object_or_404(Doacao.objects.select_related("projeto", "doador"), pk=pk)
    _projeto_do_dono(request, d.projeto_id)
    d.status = Doacao.Status.CONFIRMADA
    d.save(update_fields=["status"])
    notificar(d.doador, f"Sua doação de R$ {d.valor} para {d.projeto.nome} foi confirmada. Obrigado!",
              f"/projetos/{d.projeto_id}/")
    messages.success(request, "Doação confirmada.")
    return redirect("painel")


@require_POST
@permissao_necessaria("aprovar_voluntarios")
def voluntariado_decidir(request, pk, acao):
    v = get_object_or_404(Voluntariado.objects.select_related("voluntario", "projeto"), pk=pk)
    _projeto_do_dono(request, v.projeto_id)
    if acao not in ("aprovar", "recusar"):
        raise PermissionDenied
    v.status = Voluntariado.Status.APROVADO if acao == "aprovar" else Voluntariado.Status.RECUSADO
    v.save(update_fields=["status"])
    notificar(v.voluntario, f"Sua candidatura em {v.projeto.nome} foi {v.get_status_display().lower()}.",
              f"/projetos/{v.projeto_id}/")
    messages.success(request, f"Candidatura de {v.voluntario.nome_completo} {v.get_status_display().lower()}.")
    return redirect("painel")


@permissao_necessaria("aprovar_voluntarios")
def horas_registrar(request, pk):
    v = get_object_or_404(Voluntariado.objects.select_related("voluntario", "projeto"), pk=pk,
                          status=Voluntariado.Status.APROVADO)
    _projeto_do_dono(request, v.projeto_id)
    form = HoraVoluntariaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        h = form.save(commit=False)
        h.voluntariado = v
        h.save()
        notificar(v.voluntario, f"{h.horas:g}h de voluntariado registradas em {v.projeto.nome}.",
                  "/painel/", email=False)
        messages.success(request, "Horas registradas.")
        return redirect("projeto_detalhe", pk=v.projeto_id)
    return render(request, "form.html", {"form": form, "voltar": v.projeto, "botao": "Registrar horas",
                                         "titulo": f"Registrar horas de {v.voluntario.nome_completo}"})


@require_POST
@permissao_necessaria("permitir_projeto")
def projeto_aprovar(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk)
    projeto.aprovado = request.POST.get("aprovar") == "1"
    projeto.save(update_fields=["aprovado"])
    if projeto.aprovado:
        notificar(projeto.dono, f"Seu projeto {projeto.nome} foi aprovado e já está no ar!",
                  f"/projetos/{projeto.pk}/")
    messages.success(request, f"Projeto {'aprovado' if projeto.aprovado else 'retirado do ar'}.")
    return redirect("painel")


# ---------- avaliações ----------

@login_required
def avaliar(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk, aprovado=True)
    if not _pode_avaliar(request.user, projeto):
        raise PermissionDenied
    existente = Avaliacao.objects.filter(projeto=projeto, usuario=request.user).first()
    form = AvaliacaoForm(request.POST or None, instance=existente)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.projeto, a.usuario = projeto, request.user
        a.save()
        messages.success(request, "Obrigado pela avaliação!")
        return redirect("projeto_detalhe", pk=pk)
    return render(request, "form.html", {"form": form, "titulo": f"Avaliar {projeto.nome}",
                                         "botao": "Publicar avaliação", "voltar": projeto})


@require_POST
@permissao_necessaria("permitir_projeto")
def avaliacao_moderar(request, pk):
    a = get_object_or_404(Avaliacao, pk=pk)
    a.visivel = not a.visivel
    a.save(update_fields=["visivel"])
    messages.success(request, "Avaliação exibida." if a.visivel else "Avaliação ocultada.")
    return redirect("projeto_detalhe", pk=a.projeto_id)


def erro_403(request, exception=None):
    return render(request, "403.html", status=403)
