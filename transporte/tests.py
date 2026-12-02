from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from contas.models import Perfil
from .models import Motorista, Operador, Parada, ParadaRota, Rota, Veiculo, Viagem


class TransporteFluxoTests(TestCase):
    def setUp(self):
        self.operador = Operador.objects.create(
            nome='COOTRANSPE - Coop. dos Transportadores de Pernambuco',
            cnpj='11.111.111/0001-11',
        )
        self.veiculo = Veiculo.objects.create(
            operador=self.operador,
            placa='ABC-1234',
            modelo='Mercedes Sprinter',
            tipo='van',
            capacidade=15,
        )

        # Cria motorista completo
        self.user_mot = User.objects.create_user(username='mot.teste', password='123', first_name='Carlos')
        self.perfil_mot = Perfil.objects.create(usuario=self.user_mot, tipo='motorista')
        self.motorista = Motorista.objects.create(
            perfil=self.perfil_mot, operador=self.operador, cnh='99988877766'
        )

        # Cria passageiro completo
        self.user_pass = User.objects.create_user(username='pass.teste', password='123', first_name='Maria')
        Perfil.objects.create(
            usuario=self.user_pass,
            tipo='passageiro',
            cpf='529.982.247-25',
            telefone='(87) 99999-0000',
            data_nascimento='2000-01-01',
        )

        # Rotas ida e volta com paradas ordenadas
        self.p_petrolina = Parada.objects.create(nome='Terminal Rodoviário de Petrolina')
        self.p_oroco = Parada.objects.create(nome='Terminal de Orocó')
        self.p_salgueiro = Parada.objects.create(nome='Terminal Rodoviário de Salgueiro')

        self.rota_ida = Rota.objects.create(
            nome='Petrolina → Orocó / Salgueiro (PE)',
            operador=self.operador,
        )
        ParadaRota.objects.create(rota=self.rota_ida, parada=self.p_petrolina, ordem=1)
        ParadaRota.objects.create(rota=self.rota_ida, parada=self.p_oroco, ordem=2)
        ParadaRota.objects.create(rota=self.rota_ida, parada=self.p_salgueiro, ordem=3)

        self.rota_volta = Rota.objects.create(
            nome='Orocó / Salgueiro (PE) → Petrolina',
            operador=self.operador,
        )
        ParadaRota.objects.create(rota=self.rota_volta, parada=self.p_salgueiro, ordem=1)
        ParadaRota.objects.create(rota=self.rota_volta, parada=self.p_oroco, ordem=2)
        ParadaRota.objects.create(rota=self.rota_volta, parada=self.p_petrolina, ordem=3)

        agora = timezone.now()
        self.viagem_ida = Viagem.objects.create(
            rota=self.rota_ida,
            veiculo=self.veiculo,
            motorista=self.motorista,
            data_hora_saida=agora + timedelta(hours=2),
            status='agendada',
            vagas_disponiveis=10,
            preco=Decimal('60.00'),
        )
        self.viagem_volta = Viagem.objects.create(
            rota=self.rota_volta,
            veiculo=self.veiculo,
            motorista=self.motorista,
            data_hora_saida=agora + timedelta(days=1),
            status='agendada',
            vagas_disponiveis=10,
            preco=Decimal('60.00'),
        )

    def test_busca_direcional_sem_acento_e_volta_opcional(self):
        data_volta = (timezone.localdate() + timedelta(days=1)).strftime('%Y-%m-%d')
        resp = self.client.get(reverse('transporte:lista_viagens'), {
            'origem': 'petrolina',
            'destino': 'oroco',
            'data_volta': data_volta,
        })
        self.assertEqual(resp.status_code, 200)
        ids_ida = [v.id for v in resp.context['viagens']]
        self.assertIn(self.viagem_ida.id, ids_ida)
        self.assertNotIn(self.viagem_volta.id, ids_ida)
        ids_volta = [v.id for v in resp.context['viagens_volta']]
        self.assertIn(self.viagem_volta.id, ids_volta)

    def test_motorista_bloqueado_na_venda_e_marca_paradas(self):
        self.client.force_login(self.user_mot)
        # Motorista não acessa páginas públicas de venda de passagem
        self.assertRedirects(self.client.get(reverse('transporte:home')), reverse('transporte:painel_motorista'))
        self.assertRedirects(self.client.get(reverse('transporte:lista_viagens')), reverse('transporte:painel_motorista'))

        # Marca 2 paradas percorridas
        resp = self.client.post(reverse('transporte:operacao_viagem', args=[self.viagem_ida.id]), {
            'acao': 'atualizar_paradas',
            'paradas_passadas': [str(self.p_petrolina.id), str(self.p_oroco.id)],
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self.viagem_ida.paradas_concluidas.count(), 2)

        # Passageiro vê a última parada informada pelo motorista em Detalhes da Viagem
        self.client.force_login(self.user_pass)
        det = self.client.get(reverse('transporte:detalhe_viagem', args=[self.viagem_ida.id]))
        self.assertContains(det, 'Localização informada pelo motorista')
        self.assertContains(det, 'Terminal de Orocó')

    def test_api_rest_e_validacao_clima(self):
        self.assertEqual(self.client.get('/api/v1/rotas/').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/paradas/').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/viagens/').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/clima/?latitude=999&longitude=0').status_code, 400)
