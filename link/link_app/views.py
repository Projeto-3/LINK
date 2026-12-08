from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (CadastroForm, DemandaForm, DoacaoForm, PerfilForm, ProjetoForm,
                    RelatorioForm, VoluntariadoForm)
from .models import (AreaDeAtuacao, CustomUser, Doacao, Projeto, TipoDoUsuario, Voluntariado)
from .permissoes import permissao_necessaria, pode


def _projeto_do_dono(request, pk):
    """Projeto que o usuário logado pode gerenciar (dono ou superusuário)."""
    projeto = get_object_or_404(Projeto, pk=pk)
    if projeto.dono_id != request.user.id and not request.user.is_superuser:
        raise PermissionDenied
    return projeto


# ---------- páginas públicas ----------

def home(request):
    destaques = Projeto.objects.filter(aprovado=True)[:3]
    contexto = {
        "destaques": destaques,
        "total_projetos": Projeto.objects.filter(aprovado=True).count(),
        "total_voluntarios": CustomUser.objects.filter(tipo=TipoDoUsuario.VOLUNTARIO).count(),
        "total_doado": Doacao.objects.aggregate(t=Sum("valor"))["t"] or 0,
    }
    return render(request, "home.html", contexto)


def cadastro(request):
    if request.user.is_authenticated:
        return redirect("painel")
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)
        messages.success(request, "Conta criada! Bem-vindo(a) ao LINK Community.")
        return redirect("painel")
    return render(request, "cadastro.html", {"form": form})


def projetos(request):
    lista = Projeto.objects.filter(aprovado=True)
    q = request.GET.get("q", "").strip()
    cidade = request.GET.get("cidade", "").strip()
    area = request.GET.get("area", "").strip()
    if q:
        lista = lista.filter(Q(nome__icontains=q) | Q(descricao__icontains=q))
    if cidade:
        lista = lista.filter(cidade__icontains=cidade)
    if area:
        lista = lista.filter(area_atuacao=area)
    return render(request, "projetos_lista.html", {
        "projetos": lista, "q": q, "cidade": cidade, "area": area,
        "areas": AreaDeAtuacao.choices,
    })


def projeto_detalhe(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk)
    eh_gestor = request.user.is_authenticated and (
        projeto.dono_id == request.user.id or pode(request.user, "permitir_projeto"))
    if not projeto.aprovado and not eh_gestor:
        raise PermissionDenied
    voluntariado = None
    if request.user.is_authenticated:
        voluntariado = projeto.voluntarios.filter(voluntario=request.user).first()
    return render(request, "projeto_detalhe.html", {
        "projeto": projeto,
        "demandas": projeto.demandas.filter(ativa=True),
        "relatorios": projeto.relatorios.all(),
        "eh_dono": request.user.is_authenticated and (
            projeto.dono_id == request.user.id or request.user.is_superuser),
        "voluntariado": voluntariado,
        "pode_voluntariar": pode(request.user, "voluntariar"),
        "pode_doar": pode(request.user, "fazer_doacao"),
        "total_voluntarios": projeto.voluntarios.filter(status=Voluntariado.Status.APROVADO).count(),
    })


def embaixadores(request):
    lista = CustomUser.objects.filter(tipo=TipoDoUsuario.EMBAIXADOR, is_active=True)
    cidade = request.GET.get("cidade", "").strip()
    if cidade:
        lista = lista.filter(cidade__icontains=cidade)
    return render(request, "embaixadores.html", {"embaixadores": lista, "cidade": cidade})


# ---------- área logada ----------

@login_required
def painel(request):
    usuario = request.user
    contexto = {}
    if pode(usuario, "cadastrar_projetos"):
        meus = usuario.projetos.annotate(
            pendentes=Count("voluntarios", filter=Q(voluntarios__status=Voluntariado.Status.PENDENTE)))
        contexto["meus_projetos"] = meus
        contexto["pedidos"] = Voluntariado.objects.filter(
            projeto__dono=usuario, status=Voluntariado.Status.PENDENTE).select_related("voluntario", "projeto")
    if pode(usuario, "permitir_projeto"):
        contexto["projetos_pendentes"] = Projeto.objects.filter(aprovado=False).select_related("dono")
    contexto["meus_voluntariados"] = usuario.voluntariados.select_related("projeto")
    contexto["minhas_doacoes"] = usuario.doacoes.select_related("projeto")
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
    form = ProjetoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        projeto = form.save(commit=False)
        projeto.dono = request.user
        projeto.save()
        messages.success(request, "Projeto enviado! Ele aparecerá no site depois de aprovado pela gestão.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": "Cadastrar projeto",
                                         "botao": "Enviar para aprovação"})


@permissao_necessaria("atualizar_dados_meu_projeto")
def projeto_editar(request, pk):
    projeto = _projeto_do_dono(request, pk)
    form = ProjetoForm(request.POST or None, instance=projeto)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Projeto atualizado.")
        return redirect("projeto_detalhe", pk=projeto.pk)
    return render(request, "form.html", {"form": form, "titulo": f"Editar {projeto.nome}",
                                         "botao": "Salvar", "voltar": projeto})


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
        messages.success(request, "Doação registrada. Obrigado por apoiar este projeto!")
        return redirect("projeto_detalhe", pk=pk)
    return render(request, "form.html", {
        "form": form, "titulo": f"Doar para {projeto.nome}", "botao": "Registrar doação",
        "voltar": projeto,
        "aviso": "Este registro informa o responsável pelo projeto sobre a sua doação. "
                 "O pagamento é combinado diretamente com o projeto, pelos contatos da página dele.",
    })


@require_POST
@permissao_necessaria("aprovar_voluntarios")
def voluntariado_decidir(request, pk, acao):
    v = get_object_or_404(Voluntariado, pk=pk)
    _projeto_do_dono(request, v.projeto_id)
    if acao not in ("aprovar", "recusar"):
        raise PermissionDenied
    v.status = Voluntariado.Status.APROVADO if acao == "aprovar" else Voluntariado.Status.RECUSADO
    v.save(update_fields=["status"])
    messages.success(request, f"Candidatura de {v.voluntario.nome_completo} {v.get_status_display().lower()}.")
    return redirect("painel")


@require_POST
@permissao_necessaria("permitir_projeto")
def projeto_aprovar(request, pk):
    projeto = get_object_or_404(Projeto, pk=pk)
    projeto.aprovado = request.POST.get("aprovar") == "1"
    projeto.save(update_fields=["aprovado"])
    messages.success(request, f"Projeto {'aprovado' if projeto.aprovado else 'retirado do ar'}.")
    return redirect("painel")


def erro_403(request, exception=None):
    return render(request, "403.html", status=403)
