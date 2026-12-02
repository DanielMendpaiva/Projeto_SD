from django.urls import path
from . import views

app_name = 'transporte'

urlpatterns = [
    path('', views.home, name='home'),
    path('viagens/', views.lista_viagens, name='lista_viagens'),
    path('viagens/<int:viagem_id>/', views.detalhe_viagem, name='detalhe_viagem'),
    # Área do Motorista
    path('motorista/', views.painel_motorista, name='painel_motorista'),
    path('motorista/viagem/<int:viagem_id>/', views.operacao_viagem, name='operacao_viagem'),
    path('motorista/avaliacoes/', views.avaliacoes_motorista, name='avaliacoes_motorista'),
]
