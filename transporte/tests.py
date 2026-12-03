from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from contas.models import Perfil
from reservas.models import Avaliacao, Reserva
from .models import Gestor, Motorista, Operador, Parada, ParadaRota, Rota, Veiculo, Viagem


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


def criar_usuario(username, tipo, cpf):
    usuario = User.objects.create_user(username, password='senha123', first_name=username.title())
    perfil = Perfil.objects.create(usuario=usuario, tipo=tipo, cpf=cpf, telefone='(87) 99999-0000')
    return usuario, perfil


class GestorBaseTestCase(TestCase):
    """Cenário com duas cooperativas (A e B) e um gestor da cooperativa A."""

    @classmethod
    def setUpTestData(cls):
        cls.coop_a = Operador.objects.create(nome='COOPA - Cooperativa A', cnpj='00.000.000/0001-01')
        cls.coop_b = Operador.objects.create(nome='COOPB - Cooperativa B', cnpj='00.000.000/0001-02')

        cls.usuario_gestor, perfil_gestor = criar_usuario('gestor.a', 'gestor', '111.111.111-11')
        cls.gestor = Gestor.objects.create(perfil=perfil_gestor, operador=cls.coop_a)

        cls.viagem_a = cls._criar_viagem(cls.coop_a, 'motorista.a', '222.222.222-22', 'AAA1A11')
        cls.viagem_b = cls._criar_viagem(cls.coop_b, 'motorista.b', '333.333.333-33', 'BBB2B22')

        cls.passageiro, _ = criar_usuario('passageiro', 'passageiro', '444.444.444-44')
        Reserva.objects.create(viagem=cls.viagem_a, passageiro=cls.passageiro, quantidade_vagas=2)
        Reserva.objects.create(viagem=cls.viagem_b, passageiro=cls.passageiro, quantidade_vagas=3)
        Avaliacao.objects.create(viagem=cls.viagem_a, passageiro=cls.passageiro, nota=5, comentario='Ótima A')
        Avaliacao.objects.create(viagem=cls.viagem_b, passageiro=cls.passageiro, nota=1, comentario='Ruim B')

    @classmethod
    def _criar_viagem(cls, operador, username, cpf, placa):
        _, perfil = criar_usuario(username, 'motorista', cpf)
        motorista = Motorista.objects.create(perfil=perfil, operador=operador, cnh=cpf.replace('.', '')[:11])
        veiculo = Veiculo.objects.create(operador=operador, placa=placa, modelo='Van', capacidade=15)
        rota = Rota.objects.create(nome=f'Linha {operador.sigla}', operador=operador)
        return Viagem.objects.create(
            rota=rota, veiculo=veiculo, motorista=motorista,
            data_hora_saida=timezone.now() + timedelta(hours=2),
            vagas_disponiveis=10, preco=Decimal('25.00'),
        )

    def entrar_como_gestor(self):
        self.client.force_login(self.usuario_gestor)


class AreaGestorTests(GestorBaseTestCase):
    """Painel do gestor: acesso restrito e isolamento por cooperativa."""

    def test_login_redireciona_gestor_para_o_painel(self):
        resposta = self.client.post(reverse('contas:login'), {'username': 'gestor.a', 'password': 'senha123'})
        self.assertRedirects(resposta, reverse('transporte:painel_gestor'))

    def test_painel_mostra_apenas_viagens_da_propria_cooperativa(self):
        self.entrar_como_gestor()
        resposta = self.client.get(reverse('transporte:painel_gestor'), {'status': 'todas'})
        self.assertEqual(resposta.status_code, 200)
        ids = [item['viagem'].id for item in resposta.context['viagens']]
        self.assertEqual(ids, [self.viagem_a.id])
        # Receita do mês considera só a reserva da cooperativa A (2 x R$ 25)
        self.assertEqual(resposta.context['indicadores']['receita_mes'], Decimal('50.00'))

    def test_viagem_de_outra_cooperativa_retorna_404(self):
        self.entrar_como_gestor()
        url_a = reverse('transporte:viagem_gestor', args=[self.viagem_a.id])
        url_b = reverse('transporte:viagem_gestor', args=[self.viagem_b.id])
        self.assertEqual(self.client.get(url_a).status_code, 200)
        self.assertEqual(self.client.get(url_b).status_code, 404)

    def test_equipe_e_avaliacoes_isoladas(self):
        self.entrar_como_gestor()
        equipe = self.client.get(reverse('transporte:equipe_gestor'))
        self.assertEqual([m.perfil.usuario.username for m in equipe.context['motoristas']], ['motorista.a'])
        self.assertEqual([v.placa for v in equipe.context['veiculos']], ['AAA1A11'])

        avaliacoes = self.client.get(reverse('transporte:avaliacoes_gestor'))
        self.assertContains(avaliacoes, 'Ótima A')
        self.assertNotContains(avaliacoes, 'Ruim B')
        self.assertEqual(avaliacoes.context['resumo']['total'], 1)

    def test_filtro_por_motorista_de_outra_cooperativa_nao_vaza_dados(self):
        self.entrar_como_gestor()
        resposta = self.client.get(reverse('transporte:painel_gestor'), {
            'status': 'todas', 'motorista': self.viagem_b.motorista_id,
        })
        self.assertEqual(len(resposta.context['viagens']), 0)

    def test_gestor_nao_reserva_e_paginas_publicas_levam_ao_painel(self):
        self.entrar_como_gestor()
        painel = reverse('transporte:painel_gestor')
        self.assertRedirects(self.client.get(reverse('transporte:home')), painel)
        self.assertRedirects(
            self.client.get(reverse('reservas:reservar_viagem', args=[self.viagem_a.id])), painel
        )
        self.assertRedirects(self.client.get(reverse('reservas:minhas_reservas')), painel)

    def test_passageiro_e_anonimo_nao_acessam_area_do_gestor(self):
        url = reverse('transporte:painel_gestor')
        anonimo = self.client.get(url)
        self.assertRedirects(anonimo, f"{reverse('contas:login')}?next={url}")

        self.client.force_login(self.passageiro)
        self.assertRedirects(self.client.get(url), reverse('transporte:home'))

    def test_gestor_inativo_perde_acesso(self):
        self.gestor.ativo = False
        self.gestor.save()
        self.entrar_como_gestor()
        self.assertRedirects(self.client.get(reverse('transporte:painel_gestor')), reverse('transporte:home'))


class AcoesGestorTests(GestorBaseTestCase):
    """Fase 2: agendar, editar e cancelar viagens; ativar/desativar recursos."""

    def dados_viagem(self, **extra):
        saida = timezone.localtime(timezone.now() + timedelta(days=3)).replace(hour=9, minute=0, second=0)
        dados = {
            'rota': self.viagem_a.rota_id,
            'veiculo': self.viagem_a.veiculo_id,
            'motorista': self.viagem_a.motorista_id,
            'data_hora_saida': saida.strftime('%Y-%m-%dT%H:%M'),
            'preco': '30.00',
            'observacoes': 'Saída pelo terminal',
        }
        dados.update(extra)
        return dados

    def saida_atual(self):
        return timezone.localtime(self.viagem_a.data_hora_saida).strftime('%Y-%m-%dT%H:%M')

    def test_agendar_viagem_cria_com_todas_as_vagas(self):
        self.entrar_como_gestor()
        resposta = self.client.post(reverse('transporte:agendar_viagem_gestor'), self.dados_viagem())
        nova = Viagem.objects.latest('id')
        self.assertRedirects(resposta, reverse('transporte:viagem_gestor', args=[nova.id]))
        self.assertEqual(nova.status, 'agendada')
        self.assertEqual(nova.vagas_disponiveis, nova.veiculo.capacidade)

    def test_agendar_nao_aceita_recursos_de_outra_cooperativa(self):
        self.entrar_como_gestor()
        resposta = self.client.post(reverse('transporte:agendar_viagem_gestor'), self.dados_viagem(
            rota=self.viagem_b.rota_id, veiculo=self.viagem_b.veiculo_id, motorista=self.viagem_b.motorista_id,
        ))
        self.assertEqual(resposta.status_code, 200)
        erros = resposta.context['form'].errors
        self.assertIn('rota', erros)
        self.assertIn('veiculo', erros)
        self.assertIn('motorista', erros)
        self.assertEqual(Viagem.objects.count(), 2)

    def test_agendar_bloqueia_conflito_de_horario_e_saida_no_passado(self):
        self.entrar_como_gestor()
        conflito = timezone.localtime(self.viagem_a.data_hora_saida + timedelta(minutes=30))
        resposta = self.client.post(reverse('transporte:agendar_viagem_gestor'), self.dados_viagem(
            data_hora_saida=conflito.strftime('%Y-%m-%dT%H:%M'),
        ))
        erros = resposta.context['form'].errors
        self.assertIn('motorista', erros)
        self.assertIn('veiculo', erros)

        passado = timezone.localtime(timezone.now() - timedelta(days=1))
        resposta = self.client.post(reverse('transporte:agendar_viagem_gestor'), self.dados_viagem(
            data_hora_saida=passado.strftime('%Y-%m-%dT%H:%M'),
        ))
        self.assertIn('data_hora_saida', resposta.context['form'].errors)

    def test_editar_viagem_com_reservas_trava_rota_e_preco_e_ajusta_vagas(self):
        self.entrar_como_gestor()
        maior = Veiculo.objects.create(operador=self.coop_a, placa='CCC3C33', modelo='Micro', capacidade=28)
        ocupadas = self.viagem_a.veiculo.capacidade - self.viagem_a.vagas_disponiveis
        url = reverse('transporte:editar_viagem_gestor', args=[self.viagem_a.id])
        resposta = self.client.post(url, self.dados_viagem(
            veiculo=maior.id, preco='99.00', data_hora_saida=self.saida_atual(),
        ))
        self.assertRedirects(resposta, reverse('transporte:viagem_gestor', args=[self.viagem_a.id]))
        self.viagem_a.refresh_from_db()
        self.assertEqual(self.viagem_a.veiculo, maior)
        self.assertEqual(self.viagem_a.preco, Decimal('25.00'))  # tarifa travada por haver reservas
        self.assertEqual(self.viagem_a.vagas_disponiveis, 28 - ocupadas)

    def test_editar_rejeita_veiculo_menor_que_as_reservas(self):
        self.entrar_como_gestor()
        pequeno = Veiculo.objects.create(operador=self.coop_a, placa='DDD4D44', modelo='Carro', capacidade=1)
        url = reverse('transporte:editar_viagem_gestor', args=[self.viagem_a.id])
        resposta = self.client.post(url, self.dados_viagem(veiculo=pequeno.id, data_hora_saida=self.saida_atual()))
        self.assertIn('veiculo', resposta.context['form'].errors)

    def test_cancelar_viagem_cancela_reservas_e_registra_motivo(self):
        self.entrar_como_gestor()
        url = reverse('transporte:cancelar_viagem_gestor', args=[self.viagem_a.id])
        self.client.post(url, {'motivo': ''})  # sem motivo não cancela
        self.viagem_a.refresh_from_db()
        self.assertEqual(self.viagem_a.status, 'agendada')

        self.client.post(url, {'motivo': 'Manutenção do veículo'})
        self.viagem_a.refresh_from_db()
        self.assertEqual(self.viagem_a.status, 'cancelada')
        self.assertIn('Manutenção do veículo', self.viagem_a.observacoes)
        self.assertEqual(self.viagem_a.vagas_disponiveis, 12)  # 10 livres + 2 devolvidas
        reserva = Reserva.objects.get(viagem=self.viagem_a)
        self.assertEqual(reserva.status, 'cancelada')
        self.assertIsNotNone(reserva.data_cancelamento)

    def test_acoes_em_outra_cooperativa_retornam_404(self):
        self.entrar_como_gestor()
        self.assertEqual(
            self.client.get(reverse('transporte:editar_viagem_gestor', args=[self.viagem_b.id])).status_code, 404
        )
        posts = [
            (reverse('transporte:cancelar_viagem_gestor', args=[self.viagem_b.id]), {'motivo': 'x'}),
            (reverse('transporte:alternar_motorista_gestor', args=[self.viagem_b.motorista_id]), {}),
            (reverse('transporte:alternar_veiculo_gestor', args=[self.viagem_b.veiculo_id]), {}),
        ]
        for url, dados in posts:
            self.assertEqual(self.client.post(url, dados).status_code, 404)
        self.viagem_b.refresh_from_db()
        self.assertEqual(self.viagem_b.status, 'agendada')
        self.assertTrue(self.viagem_b.motorista.ativo)

    def test_desativar_motorista_e_veiculo_exige_reescala(self):
        self.entrar_como_gestor()
        motorista, veiculo = self.viagem_a.motorista, self.viagem_a.veiculo
        url_m = reverse('transporte:alternar_motorista_gestor', args=[motorista.id])
        url_v = reverse('transporte:alternar_veiculo_gestor', args=[veiculo.id])

        # Com viagem agendada no futuro, não desativa
        self.client.post(url_m)
        self.client.post(url_v)
        motorista.refresh_from_db()
        veiculo.refresh_from_db()
        self.assertTrue(motorista.ativo)
        self.assertTrue(veiculo.ativo)

        # Sem escalas futuras, desativa e reativa normalmente
        self.viagem_a.status = 'concluida'
        self.viagem_a.save()
        self.client.post(url_m)
        self.client.post(url_v)
        motorista.refresh_from_db()
        veiculo.refresh_from_db()
        self.assertFalse(motorista.ativo)
        self.assertFalse(veiculo.ativo)
        self.client.post(url_m)
        motorista.refresh_from_db()
        self.assertTrue(motorista.ativo)

    def test_acoes_exigem_post(self):
        self.entrar_como_gestor()
        url = reverse('transporte:cancelar_viagem_gestor', args=[self.viagem_a.id])
        self.assertEqual(self.client.get(url).status_code, 405)
