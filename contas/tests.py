from datetime import date
from urllib.parse import parse_qs, urlparse

from allauth.socialaccount.adapter import get_adapter as get_social_adapter
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .adapters import cadastro_incompleto
from .models import Perfil

GOOGLE_TESTE = {
    'google': {
        'APP': {'client_id': 'id-de-teste', 'secret': 'segredo-de-teste'},
        'SCOPE': ['profile', 'email'],
    }
}


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_TESTE)
class LoginGoogleTests(TestCase):
    def criar_usuario_google(self):
        """Simula o cadastro automático feito pelo allauth após o retorno do Google."""
        request = RequestFactory().get('/')
        request.session = SessionStore()
        usuario = User(email='maria.google@gmail.com', first_name='Maria', last_name='Souza')
        conta = SocialAccount(provider='google', uid='123456')
        sociallogin = SocialLogin(user=usuario, account=conta, email_addresses=[])
        return get_social_adapter().save_user(request, sociallogin)

    def test_pagina_de_login_mostra_botao_do_google(self):
        resposta = self.client.get(reverse('contas:login'))
        self.assertContains(resposta, 'Entrar com Google')
        self.assertContains(resposta, '/accounts/google/login/')

    def test_botao_redireciona_para_o_google_com_callback_correto(self):
        resposta = self.client.get('/accounts/google/login/')
        self.assertEqual(resposta.status_code, 302)
        destino = urlparse(resposta['Location'])
        self.assertEqual(destino.netloc, 'accounts.google.com')
        parametros = parse_qs(destino.query)
        self.assertEqual(parametros['client_id'], ['id-de-teste'])
        self.assertEqual(
            parametros['redirect_uri'],
            ['http://testserver/accounts/google/login/callback/'],
        )

    def test_usuario_do_google_ganha_perfil_de_passageiro(self):
        usuario = self.criar_usuario_google()
        self.assertEqual(usuario.perfil.tipo, 'passageiro')
        self.assertTrue(cadastro_incompleto(usuario))
        self.assertFalse(usuario.has_usable_password())

    def test_reserva_exige_cadastro_completo(self):
        usuario = self.criar_usuario_google()
        self.client.force_login(usuario, backend='django.contrib.auth.backends.ModelBackend')
        url_reserva = reverse('reservas:reservar_viagem', args=[1])
        resposta = self.client.get(url_reserva)
        self.assertRedirects(
            resposta,
            f"{reverse('contas:completar_cadastro')}?next={url_reserva}",
            fetch_redirect_response=False,
        )

    def test_completar_cadastro(self):
        usuario = self.criar_usuario_google()
        self.client.force_login(usuario, backend='django.contrib.auth.backends.ModelBackend')

        resposta = self.client.get(reverse('contas:completar_cadastro'))
        self.assertContains(resposta, 'Complete seu Cadastro')

        resposta = self.client.post(reverse('contas:completar_cadastro'), {
            'first_name': 'Maria',
            'last_name': 'Souza',
            'telefone': '(79) 99999-0000',
            'cpf': '529.982.247-25',
            'data_nascimento': '2000-01-15',
        })
        self.assertRedirects(resposta, reverse('transporte:home'))

        perfil = Perfil.objects.get(usuario=usuario)
        self.assertEqual(perfil.cpf, '529.982.247-25')
        self.assertEqual(perfil.data_nascimento, date(2000, 1, 15))
        self.assertFalse(cadastro_incompleto(User.objects.get(pk=usuario.pk)))

    def test_completar_cadastro_rejeita_cpf_duplicado(self):
        outro = User.objects.create_user('joao', password='x')
        Perfil.objects.create(usuario=outro, cpf='529.982.247-25')
        usuario = self.criar_usuario_google()
        self.client.force_login(usuario, backend='django.contrib.auth.backends.ModelBackend')

        resposta = self.client.post(reverse('contas:completar_cadastro'), {
            'first_name': 'Maria', 'last_name': 'Souza', 'telefone': '123',
            'cpf': '52998224725', 'data_nascimento': '2000-01-15',
        })
        self.assertContains(resposta, 'Este CPF já está cadastrado.')
