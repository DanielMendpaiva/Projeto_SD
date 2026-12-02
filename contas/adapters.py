from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.urls import reverse

from .models import Perfil


def cadastro_incompleto(usuario):
    """Passageiro sem CPF/telefone/nascimento (ex.: criado pelo login com Google)."""
    perfil = getattr(usuario, 'perfil', None)
    if perfil is None:
        return not (usuario.is_staff or usuario.is_superuser)
    return perfil.tipo == 'passageiro' and not (
        perfil.cpf and perfil.telefone and perfil.data_nascimento
    )


class RotaAltSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Integra o login com Google ao modelo Perfil do RotaAlt."""

    def save_user(self, request, sociallogin, form=None):
        # Cria o User (django.contrib.auth) com nome e e-mail vindos do Google
        usuario = super().save_user(request, sociallogin, form)
        Perfil.objects.get_or_create(usuario=usuario, defaults={'tipo': 'passageiro'})
        return usuario


class RotaAltAccountAdapter(DefaultAccountAdapter):
    """Após o login (inclusive pelo Google), pede os dados que faltam."""

    def get_login_redirect_url(self, request):
        if cadastro_incompleto(request.user):
            return reverse('contas:completar_cadastro')
        return super().get_login_redirect_url(request)
