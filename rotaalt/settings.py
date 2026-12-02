"""
Configurações do Django para o projeto RotaAlt.
"""
import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-r0t4alt-k3y-s3cr3t4-d3v-0nly-ch4ng3-1n-pr0duct10n'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['*']

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    # Login social (Google) via django-allauth
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    # Apps do RotaAlt
    'contas',
    'transporte',
    'reservas',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'rotaalt.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'rotaalt.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validation (vazio para permitir senhas simples nos testes)
AUTH_PASSWORD_VALIDATORS = []

# Internationalization
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
# Pasta onde colocamos nossos arquivos css e imagens do projeto
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Configurações de Login e Autenticação
LOGIN_URL = 'contas:login'
LOGIN_REDIRECT_URL = 'transporte:home'
LOGOUT_REDIRECT_URL = 'transporte:home'

# Configuração de e-mail para desenvolvimento (exibe no terminal)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'noreply@rotaalt.com'

# ==========================================
# Login com Google (django-allauth)
# ==========================================
SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    # Login tradicional (usuário e senha) usado pela view contas:login
    'django.contrib.auth.backends.ModelBackend',
    # Login social do allauth
    'allauth.account.auth_backends.AuthenticationBackend',
]

# As credenciais NÃO ficam no código: defina as variáveis de ambiente
# GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET antes de rodar o servidor.
SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'APP': {
            'client_id': os.environ.get('GOOGLE_CLIENT_ID', ''),
            'secret': os.environ.get('GOOGLE_CLIENT_SECRET', ''),
        },
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online', 'prompt': 'select_account'},
    }
}

# Vai direto para o Google ao clicar no botão (sem tela intermediária)
SOCIALACCOUNT_LOGIN_ON_GET = True
# Se já existir um usuário com o mesmo e-mail, conecta a conta Google a ele
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
# Cria o usuário automaticamente com os dados do Google (sem formulário do allauth)
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_EMAIL_VERIFICATION = 'none'
ACCOUNT_LOGIN_METHODS = {'username', 'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'username*', 'password1*', 'password2*']
# Garante o Perfil e manda para "completar cadastro" quando faltar CPF etc.
ACCOUNT_ADAPTER = 'contas.adapters.RotaAltAccountAdapter'
SOCIALACCOUNT_ADAPTER = 'contas.adapters.RotaAltSocialAccountAdapter'
