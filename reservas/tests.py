from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from contas.models import Perfil
from transporte.models import Motorista, Operador, Rota, Veiculo, Viagem
from .models import Avaliacao, Reserva


class ReservasFluxoTests(TestCase):
    def setUp(self):
        operador = Operador.objects.create(nome='COOTRANSVALE', cnpj='22.222.222/0001-22')
        veiculo = Veiculo.objects.create(
            operador=operador, placa='XYZ-9876', modelo='Ducato', tipo='van', capacidade=10
        )
        user_mot = User.objects.create_user(username='mot.res', password='123')
        perfil_mot = Perfil.objects.create(usuario=user_mot, tipo='motorista')
        motorista = Motorista.objects.create(perfil=perfil_mot, operador=operador, cnh='12312312312')
        rota = Rota.objects.create(nome='Petrolina → Lagoa Grande', operador=operador)

        self.viagem = Viagem.objects.create(
            rota=rota,
            veiculo=veiculo,
            motorista=motorista,
            data_hora_saida=timezone.now() + timedelta(days=1),
            status='agendada',
            vagas_disponiveis=5,
            preco=Decimal('20.00'),
        )
        self.passageiro = User.objects.create_user(username='pass.res', password='123')
        Perfil.objects.create(
            usuario=self.passageiro,
            tipo='passageiro',
            cpf='529.982.247-25',
            telefone='(87) 98888-7777',
            data_nascimento='1998-05-10',
        )
        self.client.force_login(self.passageiro)

    def test_reservar_validar_vagas_cancelar_e_avaliar(self):
        # Bloqueia acima das vagas disponíveis
        resp_excesso = self.client.post(
            reverse('reservas:reservar_viagem', args=[self.viagem.id]),
            {'quantidade_vagas': 9},
        )
        self.assertEqual(resp_excesso.status_code, 200)
        self.viagem.refresh_from_db()
        self.assertEqual(self.viagem.vagas_disponiveis, 5)

        # Reserva válida de 2 vagas
        resp_ok = self.client.post(
            reverse('reservas:reservar_viagem', args=[self.viagem.id]),
            {'quantidade_vagas': 2},
        )
        self.assertRedirects(resp_ok, reverse('reservas:minhas_reservas'))
        self.viagem.refresh_from_db()
        self.assertEqual(self.viagem.vagas_disponiveis, 3)

        reserva = Reserva.objects.get(viagem=self.viagem, passageiro=self.passageiro)

        # Cancelamento devolve as vagas
        self.client.get(reverse('reservas:cancelar_reserva', args=[reserva.id]))
        reserva.refresh_from_db()
        self.viagem.refresh_from_db()
        self.assertEqual(reserva.status, 'cancelada')
        self.assertEqual(self.viagem.vagas_disponiveis, 5)

        # Avaliação registra nota 5
        self.client.post(reverse('reservas:avaliar_viagem', args=[reserva.id]), {
            'nota': 5,
            'comentario': 'Excelente viagem!',
        })
        self.assertEqual(Avaliacao.objects.filter(viagem=self.viagem, passageiro=self.passageiro).count(), 1)
