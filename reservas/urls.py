from django.urls import path
from . import views

app_name = 'reservas'

urlpatterns = [
    path('viagens/<int:viagem_id>/reservar/', views.reservar_viagem, name='reservar_viagem'),
    path('minhas-reservas/', views.minhas_reservas, name='minhas_reservas'),
    path('reservas/<int:reserva_id>/cancelar/', views.cancelar_reserva, name='cancelar_reserva'),
    path('reservas/<int:reserva_id>/avaliar/', views.avaliar_viagem, name='avaliar_viagem'),
]
