from django.urls import path
from . import views, views_gestor

app_name = 'transporte'

urlpatterns = [
    path('', views.home, name='home'),
    path('viagens/', views.lista_viagens, name='lista_viagens'),
    path('viagens/<int:viagem_id>/', views.detalhe_viagem, name='detalhe_viagem'),
    # Área do Motorista
    path('motorista/', views.painel_motorista, name='painel_motorista'),
    path('motorista/viagem/<int:viagem_id>/', views.operacao_viagem, name='operacao_viagem'),
    path('motorista/avaliacoes/', views.avaliacoes_motorista, name='avaliacoes_motorista'),
    # Área do Gestor de cooperativa
    path('gestor/', views_gestor.painel_gestor, name='painel_gestor'),
    path('gestor/viagem/<int:viagem_id>/', views_gestor.viagem_gestor, name='viagem_gestor'),
    path('gestor/equipe/', views_gestor.equipe_gestor, name='equipe_gestor'),
    path('gestor/avaliacoes/', views_gestor.avaliacoes_gestor, name='avaliacoes_gestor'),
    path('gestor/viagem/nova/', views_gestor.agendar_viagem_gestor, name='agendar_viagem_gestor'),
    path('gestor/viagem/<int:viagem_id>/editar/', views_gestor.editar_viagem_gestor, name='editar_viagem_gestor'),
    path('gestor/viagem/<int:viagem_id>/cancelar/', views_gestor.cancelar_viagem_gestor,
         name='cancelar_viagem_gestor'),
    path('gestor/motorista/<int:motorista_id>/alternar/', views_gestor.alternar_motorista_gestor,
         name='alternar_motorista_gestor'),
    path('gestor/veiculo/<int:veiculo_id>/alternar/', views_gestor.alternar_veiculo_gestor,
         name='alternar_veiculo_gestor'),
]
