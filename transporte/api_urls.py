"""Rotas versionadas da API pública do RotaAlt."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .api_views import ParadaViewSet, RotaViewSet, ViagemViewSet, clima_atual

router = DefaultRouter()
router.register('paradas', ParadaViewSet, basename='api-parada')
router.register('rotas', RotaViewSet, basename='api-rota')
router.register('viagens', ViagemViewSet, basename='api-viagem')

urlpatterns = [
    path('', include(router.urls)),
    path('clima/', clima_atual, name='api-clima'),
]
