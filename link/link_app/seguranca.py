"""Proteção contra tentativas repetidas de login (força bruta), usando o cache do Django."""
import logging

from django.core.cache import cache

logger = logging.getLogger("link")
MAX_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 15 * 60


def _chave(request, usuario):
    ip = request.META.get("REMOTE_ADDR", "?")
    return f"login-falhas:{ip}:{(usuario or '').lower()[:60]}"


def bloqueado(request, usuario):
    return cache.get(_chave(request, usuario), 0) >= MAX_TENTATIVAS


def registrar_falha(request, usuario):
    chave = _chave(request, usuario)
    try:
        falhas = cache.incr(chave)
    except ValueError:
        cache.set(chave, 1, BLOQUEIO_SEGUNDOS)
        falhas = 1
    if falhas == MAX_TENTATIVAS:
        logger.warning("Login bloqueado por excesso de tentativas: usuario=%s", usuario)
    return falhas


def limpar(request, usuario):
    cache.delete(_chave(request, usuario))
