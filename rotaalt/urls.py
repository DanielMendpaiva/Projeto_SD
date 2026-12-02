"""
Configuração de URLs do projeto RotaAlt.
"""
from django.contrib import admin
from django.urls import include, path

# Customização do painel administrativo
admin.site.site_header = 'RotaAlt - Administração'
admin.site.site_title = 'RotaAlt Admin'
admin.site.index_title = 'Painel de Gestão'

urlpatterns = [
    path('api/v1/', include('transporte.api_urls')),
    path('', include('transporte.urls')),
    path('', include('contas.urls')),
    path('', include('reservas.urls')),
    path('accounts/', include('allauth.urls')),  # Login com Google (allauth)
    path('admin/', admin.site.urls),
]
