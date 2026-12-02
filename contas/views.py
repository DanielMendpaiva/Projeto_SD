from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .adapters import cadastro_incompleto
from .forms import CadastroPassageiroForm, CompletarCadastroForm
from .models import Perfil


def cadastro_passageiro(request):
    if request.method == 'POST':
        form = CadastroPassageiroForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Cadastro realizado com sucesso! Faça login para continuar.')
            return redirect('contas:login')
        messages.error(request, 'Não foi possível concluir o cadastro. Confira os campos destacados.')
    else:
        form = CadastroPassageiroForm()

    return render(request, 'contas/cadastro.html', {'form': form})


def login_usuario(request):
    # Se o usuário já estiver logado, redireciona direto para seu painel
    if request.user.is_authenticated:
        perfil = getattr(request.user, 'perfil', None)
        if perfil and perfil.tipo == 'motorista' and hasattr(perfil, 'motorista'):
            return redirect('transporte:painel_motorista')
        return redirect('transporte:home')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            usuario = form.get_user()
            login(request, usuario)
            messages.success(request, f'Bem-vindo(a), {usuario.first_name or usuario.username}!')

            # Redireciona para o destino original (next), painel do motorista ou home
            proxima = request.GET.get('next')
            if proxima:
                return redirect(proxima)
            perfil = getattr(usuario, 'perfil', None)
            if perfil and perfil.tipo == 'motorista' and hasattr(perfil, 'motorista'):
                return redirect('transporte:painel_motorista')
            return redirect('transporte:home')
        else:
            messages.error(request, 'Usuário ou senha inválidos. Confira os dados informados.')
    else:
        form = AuthenticationForm()

    google_app = settings.SOCIALACCOUNT_PROVIDERS.get('google', {}).get('APP', {})
    google_configurado = bool(google_app.get('client_id') and google_app.get('secret'))

    return render(request, 'contas/login.html', {
        'form': form,
        'google_configurado': google_configurado,
    })


def logout_usuario(request):
    logout(request)
    messages.info(request, 'Você encerrou sua sessão com sucesso.')
    return redirect('transporte:home')


@login_required
def completar_cadastro(request):
    """Coleta CPF, telefone e nascimento de quem entrou pelo Google."""
    perfil, _ = Perfil.objects.get_or_create(
        usuario=request.user, defaults={'tipo': 'passageiro'}
    )
    if not cadastro_incompleto(request.user):
        return redirect('transporte:home')

    # Destino após completar (ex.: a reserva que o usuário tentou fazer)
    proxima = request.POST.get('next') or request.GET.get('next') or ''
    if not url_has_allowed_host_and_scheme(proxima, allowed_hosts={request.get_host()}):
        proxima = ''

    if request.method == 'POST':
        form = CompletarCadastroForm(request.POST, instance=perfil)
        if form.is_valid():
            form.save()
            messages.success(request, 'Cadastro concluído! Agora você já pode reservar suas viagens.')
            return redirect(proxima or 'transporte:home')
        messages.error(request, 'Não foi possível salvar. Confira os campos destacados.')
    else:
        form = CompletarCadastroForm(instance=perfil)

    return render(request, 'contas/completar_cadastro.html', {'form': form, 'next': proxima})
