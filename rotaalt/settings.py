"""
Configurações do Django para o projeto RotaAlt.
"""
import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Carrega variáveis de um arquivo .env local (ignorado pelo Git) se existir."""
    if not env_path.is_file():
        return
    with open(env_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, val = line.split('=', 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


_load_dotenv(BASE_DIR / '.env')


def _read_secret(env_var: str, default: str = '') -> str:
    """Lê um segredo montado em arquivo via Docker Secrets, se existir."""
    secret_path = os.environ.get(env_var, '').strip()
    if secret_path and os.path.isfile(secret_path):
        with open(secret_path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return default


# Detecta ambiente de produção (Docker Compose / Cloud VM) ou Cloud Run
IS_CLOUD_RUN = bool(os.environ.get('K_SERVICE'))
IS_PRODUCTION = os.environ.get('IS_PRODUCTION', 'False').lower() in ('1', 'true', 't', 'yes', 'y')
DOMAIN_NAME = os.environ.get('DOMAIN_NAME', '').strip()

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = (
    _read_secret('SECRET_KEY_FILE')
    or os.environ.get('DJANGO_SECRET_KEY')
    or 'django-insecure-r0t4alt-k3y-s3cr3t4-d3v-0nly-ch4ng3-1n-pr0duct10n'
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get(
    'DJANGO_DEBUG',
    'False' if (IS_PRODUCTION or IS_CLOUD_RUN) else 'True',
).lower() in ('1', 'true', 't', 'yes', 'y')

_default_allowed_hosts = (
    f'{DOMAIN_NAME},www.{DOMAIN_NAME},api.{DOMAIN_NAME},adm.{DOMAIN_NAME},status.{DOMAIN_NAME},localhost,127.0.0.1'
    if DOMAIN_NAME
    else '*'
)
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('DJANGO_ALLOWED_HOSTS', _default_allowed_hosts).split(',')
    if host.strip()
]

_default_csrf_origins = (
    f'https://{DOMAIN_NAME},https://www.{DOMAIN_NAME},https://api.{DOMAIN_NAME},https://status.{DOMAIN_NAME},https://*.run.app'
    if DOMAIN_NAME
    else 'https://*.run.app'
)
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', _default_csrf_origins).split(',')
    if origin.strip()
]

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    'django.contrib.humanize',
    # Login social (Google) via django-allauth e API REST
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    'rest_framework',
    # Apps do RotaAlt
    'contas',
    'transporte',
    'reservas',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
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
                'contas.acesso.area_conta',
            ],
        },
    },
]

WSGI_APPLICATION = 'rotaalt.wsgi.application'

# Database: usa DATABASE_URL, variáveis do container PostgreSQL ou SQLite local
if os.environ.get('DATABASE_URL'):
    import dj_database_url
    DATABASES = {
        'default': dj_database_url.config(conn_max_age=600),
    }
elif os.environ.get('PG_APP_USER') or os.environ.get('PG_HOST'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('POSTGRES_DB', 'rotaalt'),
            'USER': os.environ.get('PG_APP_USER', 'rotaalt'),
            'PASSWORD': _read_secret('PG_APP_PASSWORD_FILE') or os.environ.get('PG_APP_PASSWORD', ''),
            'HOST': os.environ.get('PG_HOST', 'rotaalt_db'),
            'PORT': os.environ.get('PG_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('SQLITE_PATH', str(BASE_DIR / 'db.sqlite3')),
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
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Configurações de Login e Autenticação
LOGIN_URL = 'contas:login'
LOGIN_REDIRECT_URL = 'transporte:home'
LOGOUT_REDIRECT_URL = 'transporte:home'

# Configuração de e-mail: usa SMTP se EMAIL_HOST estiver definido, senão exibe no terminal
if os.environ.get('EMAIL_HOST'):
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.environ['EMAIL_HOST']
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True').lower() in ('1', 'true', 't', 'yes', 'y')
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = _read_secret('EMAIL_HOST_PASSWORD_FILE') or os.environ.get('EMAIL_HOST_PASSWORD', '')
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@rotaalt.com')

# ==========================================
# Login com Google (django-allauth)
# ==========================================
SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

# As credenciais NÃO ficam no código: defina GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET no ambiente.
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

SOCIALACCOUNT_LOGIN_ON_GET = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_EMAIL_VERIFICATION = 'none'
ACCOUNT_LOGIN_METHODS = {'username', 'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'username*', 'password1*', 'password2*']
ACCOUNT_ADAPTER = 'contas.adapters.RotaAltAccountAdapter'
SOCIALACCOUNT_ADAPTER = 'contas.adapters.RotaAltSocialAccountAdapter'
