"""Notificações dentro do site + e-mails transacionais."""
import logging

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.urls import reverse

from .models import Notificacao

logger = logging.getLogger("link")
SALT_EMAIL = "link.confirmar-email"
VALIDADE_TOKEN = 60 * 60 * 24 * 3  # 3 dias


def url_absoluta(caminho):
    return settings.SITE_URL.rstrip("/") + caminho


def enviar_email(destino, assunto, corpo):
    """Nunca derruba a requisição por falha de e-mail; apenas registra no log."""
    if not destino:
        return False
    try:
        send_mail(f"[LINK] {assunto}", corpo, settings.DEFAULT_FROM_EMAIL, [destino], fail_silently=False)
        return True
    except Exception:  # noqa: BLE001
        logger.exception("Falha ao enviar e-mail '%s'", assunto)
        return False


def notificar(usuario, texto, url="", email=True):
    """Cria a notificação no site e, se `email`, também envia por e-mail."""
    Notificacao.objects.create(usuario=usuario, texto=texto[:200], url=url)
    if email:
        link = f"\n\nAbrir: {url_absoluta(url)}" if url else ""
        enviar_email(usuario.email, texto[:80], f"Olá, {usuario.first_name or usuario.username}!\n\n{texto}{link}\n\nEquipe LINK Community")


def enviar_confirmacao_email(usuario):
    token = signing.dumps({"uid": usuario.pk}, salt=SALT_EMAIL)
    link = url_absoluta(reverse("confirmar_email", args=[token]))
    return enviar_email(
        usuario.email, "Confirme seu e-mail",
        f"Olá, {usuario.first_name or usuario.username}!\n\nBem-vindo(a) ao LINK Community. "
        f"Confirme seu e-mail pelo link (vale por 3 dias):\n{link}\n\nSe não foi você, ignore esta mensagem.")


def ler_token_email(token):
    """Devolve o id do usuário ou None se o token for inválido/expirado."""
    try:
        return signing.loads(token, salt=SALT_EMAIL, max_age=VALIDADE_TOKEN)["uid"]
    except (signing.BadSignature, KeyError):
        return None


def contexto_global(request):
    """Disponibiliza o contador de notificações e a URL do site para todos os templates."""
    contexto = {"SITE_URL": settings.SITE_URL}
    usuario = getattr(request, "user", None)
    if usuario is not None and usuario.is_authenticated:
        contexto["n_notificacoes"] = usuario.notificacoes.filter(lida=False).count()
        from .permissoes import pode
        contexto["pode_gestao"] = pode(usuario, "permitir_projeto")
    return contexto
