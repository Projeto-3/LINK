"""Conta do usuário: e-mail, notificações, LGPD, embaixador, certificado e login protegido."""
import json
import logging

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rolepermissions.roles import assign_role, clear_roles

from . import seguranca
from .certificado import gerar_certificado
from .forms import CandidaturaEmbaixadorForm, ExcluirContaForm, LoginForm
from .models import CandidaturaEmbaixador, CustomUser, HoraVoluntaria, TipoDoUsuario, Voluntariado
from .notificacoes import enviar_confirmacao_email, ler_token_email, notificar
from .permissoes import permissao_necessaria

logger = logging.getLogger("link")


class LoginProtegido(LoginView):
    """Login com bloqueio temporário após várias tentativas erradas."""

    template_name = "login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        usuario = request.POST.get("username", "")
        if seguranca.bloqueado(request, usuario):
            form = self.get_form()
            form.add_error(None, "Muitas tentativas incorretas. Aguarde 15 minutos e tente novamente.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        seguranca.registrar_falha(self.request, self.request.POST.get("username", ""))
        return super().form_invalid(form)

    def form_valid(self, form):
        seguranca.limpar(self.request, self.request.POST.get("username", ""))
        return super().form_valid(form)


# ---------- e-mail ----------

def confirmar_email(request, token):
    uid = ler_token_email(token)
    usuario = CustomUser.objects.filter(pk=uid).first() if uid else None
    if not usuario:
        messages.error(request, "Link inválido ou expirado. Peça um novo no seu painel.")
        return redirect("home")
    usuario.email_verificado = True
    usuario.save(update_fields=["email_verificado"])
    messages.success(request, "E-mail confirmado. Obrigado!")
    return redirect("painel" if request.user.is_authenticated else "login")


@require_POST
@login_required
def reenviar_confirmacao(request):
    if request.user.email_verificado:
        messages.info(request, "Seu e-mail já está confirmado.")
    else:
        enviar_confirmacao_email(request.user)
        messages.success(request, "Enviamos um novo link de confirmação.")
    return redirect("painel")


# ---------- notificações ----------

@login_required
def notificacoes(request):
    itens = list(request.user.notificacoes.all()[:50])
    ids_novas = [n.pk for n in itens if not n.lida]
    resposta = render(request, "notificacoes.html", {"notificacoes": itens})
    if ids_novas:
        request.user.notificacoes.filter(pk__in=ids_novas).update(lida=True)
    return resposta


# ---------- LGPD ----------

@login_required
def exportar_dados(request):
    u = request.user
    dados = {
        "conta": {
            "usuario": u.username, "nome": u.first_name, "sobrenome": u.last_name, "email": u.email,
            "cpf": u.cpf, "cnpj": u.cnpj, "cidade": u.cidade,
            "data_nascimento": u.data_nascimento.isoformat() if u.data_nascimento else None,
            "tipo": u.tipo, "cadastro_em": u.date_joined.isoformat(),
            "aceitou_termos_em": u.aceitou_termos_em.isoformat() if u.aceitou_termos_em else None,
        },
        "projetos": [{"nome": p.nome, "cidade": p.cidade, "aprovado": p.aprovado}
                     for p in u.projetos.all()],
        "voluntariados": [{"projeto": v.projeto.nome, "status": v.status,
                           "horas": float(v.horas.aggregate(t=Sum("horas"))["t"] or 0)}
                          for v in u.voluntariados.select_related("projeto")],
        "doacoes": [{"projeto": d.projeto.nome, "valor": float(d.valor), "status": d.status,
                     "data": d.criado_em.isoformat()} for d in u.doacoes.select_related("projeto")],
        "avaliacoes": [{"projeto": a.projeto.nome, "nota": a.nota, "comentario": a.comentario}
                       for a in u.avaliacoes.select_related("projeto")],
    }
    resposta = HttpResponse(json.dumps(dados, ensure_ascii=False, indent=2),
                            content_type="application/json; charset=utf-8")
    resposta["Content-Disposition"] = 'attachment; filename="meus-dados-link.json"'
    return resposta


@login_required
def excluir_conta(request):
    """Anonimiza a conta (mantém registros de doações para fins contábeis) e tira os projetos do ar."""
    form = ExcluirContaForm(request.POST or None, usuario=request.user)
    if request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST" and form.is_valid():
        u = request.user
        logger.info("Conta excluída: id=%s", u.pk)
        u.projetos.update(aprovado=False)
        u.avaliacoes.all().delete()
        u.notificacoes.all().delete()
        u.candidaturas_embaixador.all().delete()
        clear_roles(u)
        u.username = f"excluido_{u.pk}"
        u.first_name, u.last_name, u.email = "Usuário", "removido", f"removido-{u.pk}@invalido.local"
        u.cpf = u.cnpj = None
        u.cidade = ""
        u.data_nascimento = None
        u.is_active = False
        u.set_unusable_password()
        u.save()
        logout(request)
        messages.success(request, "Sua conta foi excluída e seus dados pessoais, removidos.")
        return redirect("home")
    return render(request, "excluir_conta.html", {"form": form})


# ---------- embaixador ----------

@permissao_necessaria("candidatar_embaixador")
def candidatar_embaixador(request):
    if request.user.candidaturas_embaixador.filter(status=CandidaturaEmbaixador.Status.PENDENTE).exists():
        messages.info(request, "Você já tem uma candidatura em análise.")
        return redirect("painel")
    form = CandidaturaEmbaixadorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        c.usuario = request.user
        c.save()
        messages.success(request, "Candidatura enviada! A gestão vai analisar.")
        return redirect("painel")
    return render(request, "form.html", {"form": form, "titulo": "Quero ser embaixador",
                                         "botao": "Enviar candidatura",
                                         "aviso": "Embaixadores divulgam projetos e aproximam pessoas na sua cidade."})


@require_POST
@permissao_necessaria("permitir_embaixador")
def candidatura_decidir(request, pk, acao):
    c = get_object_or_404(CandidaturaEmbaixador.objects.select_related("usuario"), pk=pk)
    if acao not in ("aprovar", "recusar"):
        raise PermissionDenied
    if acao == "aprovar":
        c.status = CandidaturaEmbaixador.Status.APROVADA
        usuario = c.usuario
        usuario.tipo = TipoDoUsuario.EMBAIXADOR
        usuario.save(update_fields=["tipo"])
        clear_roles(usuario)
        assign_role(usuario, TipoDoUsuario.EMBAIXADOR)
    else:
        c.status = CandidaturaEmbaixador.Status.RECUSADA
    c.save(update_fields=["status"])
    notificar(c.usuario, f"Sua candidatura a embaixador foi {c.get_status_display().lower()}.", "/painel/")
    messages.success(request, f"Candidatura {c.get_status_display().lower()}.")
    return redirect("gestao")


# ---------- certificado ----------

@login_required
def certificado(request, pk):
    v = get_object_or_404(Voluntariado.objects.select_related("voluntario", "projeto__dono"), pk=pk)
    if request.user not in (v.voluntario, v.projeto.dono) and not request.user.is_superuser:
        raise PermissionDenied
    horas = HoraVoluntaria.objects.filter(voluntariado=v).aggregate(t=Sum("horas"))["t"] or 0
    if v.status != Voluntariado.Status.APROVADO or horas <= 0:
        raise Http404("Ainda não há horas registradas para emitir o certificado.")
    desde = v.horas.order_by("data").first().data
    pdf = gerar_certificado(v.voluntario, v.projeto, float(horas), desde)
    resposta = HttpResponse(pdf, content_type="application/pdf")
    resposta["Content-Disposition"] = f'inline; filename="certificado-voluntariado-{v.projeto_id}.pdf"'
    return resposta
