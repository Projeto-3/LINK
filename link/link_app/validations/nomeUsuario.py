"""Validação do nome de usuário: sem caracteres especiais."""
import re

from django.core.exceptions import ValidationError

PADRAO = re.compile(r"^\w{3,30}$")


def validar_nome_usuario(valor):
    """Aceita letras, números e _ (3 a 30 caracteres). Rejeita @ . - + e espaços."""
    if not PADRAO.match(valor or ""):
        raise ValidationError(
            "Use de 3 a 30 caracteres: apenas letras, números e _ "
            "(os símbolos @ . - + e espaços não são permitidos).",
            code="usuario_invalido",
        )
