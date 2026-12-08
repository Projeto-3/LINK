"""Validação de e-mail."""
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


def validar_email(valor):
    """Validator do Django: levanta ValidationError com mensagem em português."""
    try:
        validate_email(valor)
    except ValidationError:
        raise ValidationError("Informe um e-mail válido.", code="email_invalido")
