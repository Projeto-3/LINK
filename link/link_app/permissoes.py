from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from rolepermissions.checkers import has_permission


def pode(usuario, permissao):
    """Superusuário pode tudo; os demais dependem do papel (roles.py)."""
    return usuario.is_authenticated and (usuario.is_superuser or has_permission(usuario, permissao))


def permissao_necessaria(permissao):
    """Exige login e a permissão; sem ela, responde 403."""

    def decorador(view):
        @wraps(view)
        @login_required
        def interna(request, *args, **kwargs):
            if not pode(request.user, permissao):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return interna

    return decorador
