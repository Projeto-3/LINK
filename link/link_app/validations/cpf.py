"""Validação de CPF (algoritmo oficial dos dois dígitos verificadores)."""
import re

from django.core.exceptions import ValidationError


def limpar(valor):
    """Remove pontuação e devolve só os dígitos."""
    return re.sub(r"[.\-/\s]", "", valor or "")


def _digito(base):
    peso = len(base) + 1
    soma = sum(int(n) * (peso - i) for i, n in enumerate(base))
    resto = (soma * 10) % 11
    return str(0 if resto == 10 else resto)


def validate(cpf):
    """Retorna True se o CPF for válido, False caso contrário."""
    cpf = limpar(cpf)
    if not cpf.isdigit() or len(cpf) != 11 or len(set(cpf)) == 1:
        return False
    primeiro = _digito(cpf[:9])
    segundo = _digito(cpf[:9] + primeiro)
    return cpf[9:] == primeiro + segundo


def validar_cpf(valor):
    """Validator do Django: levanta ValidationError se o CPF for inválido."""
    if not validate(valor):
        raise ValidationError("CPF inválido.", code="cpf_invalido")
