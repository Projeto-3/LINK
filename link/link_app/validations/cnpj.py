"""Validação de CNPJ (algoritmo oficial dos dois dígitos verificadores)."""
import re

from django.core.exceptions import ValidationError

PESOS_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
PESOS_2 = [6] + PESOS_1


def limpar(valor):
    """Remove pontuação e devolve só os dígitos."""
    return re.sub(r"[.\-/\s]", "", valor or "")


def _digito(base, pesos):
    soma = sum(int(n) * p for n, p in zip(base, pesos))
    resto = soma % 11
    return str(0 if resto < 2 else 11 - resto)


def validate(cnpj):
    """Retorna True se o CNPJ for válido, False caso contrário."""
    cnpj = limpar(cnpj)
    if not cnpj.isdigit() or len(cnpj) != 14 or len(set(cnpj)) == 1:
        return False
    primeiro = _digito(cnpj[:12], PESOS_1)
    segundo = _digito(cnpj[:12] + primeiro, PESOS_2)
    return cnpj[12:] == primeiro + segundo


def validar_cnpj(valor):
    """Validator do Django: levanta ValidationError se o CNPJ for inválido."""
    if not validate(valor):
        raise ValidationError("CNPJ inválido.", code="cnpj_invalido")
