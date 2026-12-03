"""Formulários da área do Gestor (Fase 2: ações operacionais da cooperativa)."""
from datetime import timedelta

from django import forms
from django.db.models import Q, Sum
from django.utils import timezone

from .models import Motorista, Rota, Veiculo, Viagem

# Intervalo mínimo entre duas saídas do mesmo motorista ou veículo
JANELA_CONFLITO = timedelta(hours=2)
STATUS_EM_ESCALA = ['agendada', 'em_andamento']


def vagas_reservadas(viagem):
    """Vagas de reservas ativas (confirmadas ou já utilizadas) da viagem."""
    total = viagem.reservas.filter(status__in=['confirmada', 'utilizada']).aggregate(
        total=Sum('quantidade_vagas')
    )['total']
    return total or 0


class ViagemGestorForm(forms.ModelForm):
    """Agenda ou edita uma viagem usando somente rotas, veículos e motoristas da cooperativa."""

    class Meta:
        model = Viagem
        fields = ['rota', 'veiculo', 'motorista', 'data_hora_saida', 'preco', 'observacoes']
        widgets = {
            'data_hora_saida': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'
            ),
            'observacoes': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {
            'data_hora_saida': 'Data e hora de saída',
            'observacoes': 'Aviso aos passageiros',
        }
        help_texts = {
            'observacoes': 'Opcional. Aparece para os passageiros na página da viagem.',
        }

    def __init__(self, *args, operador, **kwargs):
        super().__init__(*args, **kwargs)
        self.operador = operador
        editando = self.instance.pk is not None
        self.reservado = vagas_reservadas(self.instance) if editando else 0

        # Só recursos ativos da própria cooperativa (mantendo o atual na edição, mesmo se inativo)
        rotas = Rota.objects.filter(operador=operador, ativa=True)
        veiculos = Veiculo.objects.filter(operador=operador, ativo=True)
        motoristas = Motorista.objects.filter(operador=operador, ativo=True)
        if editando:
            rotas = Rota.objects.filter(Q(pk__in=rotas) | Q(pk=self.instance.rota_id))
            veiculos = Veiculo.objects.filter(Q(pk__in=veiculos) | Q(pk=self.instance.veiculo_id))
            motoristas = Motorista.objects.filter(Q(pk__in=motoristas) | Q(pk=self.instance.motorista_id))
        self.fields['rota'].queryset = rotas.order_by('nome')
        self.fields['veiculo'].queryset = veiculos.order_by('placa')
        self.fields['motorista'].queryset = motoristas.select_related('perfil__usuario').order_by(
            'perfil__usuario__first_name'
        )
        self.fields['motorista'].label_from_instance = (
            lambda m: m.perfil.usuario.get_full_name() or m.perfil.usuario.username
        )
        self.fields['veiculo'].label_from_instance = (
            lambda v: f'{v.placa} · {v.modelo} ({v.capacidade} lugares)'
        )

        # Com passageiros já reservados, a linha e a tarifa ficam travadas
        if self.reservado:
            for campo in ('rota', 'preco'):
                self.fields[campo].disabled = True
                self.fields[campo].help_text = 'Não pode ser alterado: a viagem já possui reservas.'

        for nome, campo in self.fields.items():
            classe = 'form-select' if nome in ('rota', 'veiculo', 'motorista') else 'form-control'
            campo.widget.attrs.setdefault('class', classe)

    def clean_data_hora_saida(self):
        saida = self.cleaned_data['data_hora_saida']
        if saida <= timezone.now():
            raise forms.ValidationError('A saída precisa ser em uma data e hora futuras.')
        return saida

    def clean_preco(self):
        preco = self.cleaned_data['preco']
        if preco is not None and preco <= 0:
            raise forms.ValidationError('Informe uma tarifa maior que zero.')
        return preco

    def _conflitos(self, campo, valor, saida):
        outras = Viagem.objects.filter(
            **{campo: valor},
            status__in=STATUS_EM_ESCALA,
            data_hora_saida__gt=saida - JANELA_CONFLITO,
            data_hora_saida__lt=saida + JANELA_CONFLITO,
        )
        if self.instance.pk:
            outras = outras.exclude(pk=self.instance.pk)
        return outras.select_related('rota').first()

    def clean(self):
        dados = super().clean()
        saida = dados.get('data_hora_saida')
        veiculo = dados.get('veiculo')
        motorista = dados.get('motorista')

        if saida and motorista:
            conflito = self._conflitos('motorista', motorista, saida)
            if conflito:
                self.add_error('motorista', (
                    f'Motorista já escalado em {conflito.rota.nome} às '
                    f'{timezone.localtime(conflito.data_hora_saida):%d/%m %H:%M} (intervalo mínimo de 2h).'
                ))
        if saida and veiculo:
            conflito = self._conflitos('veiculo', veiculo, saida)
            if conflito:
                self.add_error('veiculo', (
                    f'Veículo já escalado em {conflito.rota.nome} às '
                    f'{timezone.localtime(conflito.data_hora_saida):%d/%m %H:%M} (intervalo mínimo de 2h).'
                ))
        if veiculo and veiculo.capacidade < self.reservado:
            self.add_error('veiculo', (
                f'Capacidade insuficiente: a viagem já tem {self.reservado} vaga(s) reservada(s).'
            ))
        return dados

    def save(self, commit=True):
        viagem = super().save(commit=False)
        if viagem.pk is None:
            viagem.status = 'agendada'
            viagem.vagas_disponiveis = viagem.veiculo.capacidade
        elif 'veiculo' in self.changed_data:
            # Mantém as vagas já ocupadas (reservas + avulsos) ao trocar de veículo
            anterior = Viagem.objects.select_related('veiculo').get(pk=viagem.pk)
            ocupadas = max(anterior.veiculo.capacidade - anterior.vagas_disponiveis, self.reservado)
            viagem.vagas_disponiveis = max(viagem.veiculo.capacidade - ocupadas, 0)
        if commit:
            viagem.save()
        return viagem


class CancelarViagemForm(forms.Form):
    motivo = forms.CharField(
        label='Motivo do cancelamento',
        max_length=300,
        widget=forms.Textarea(attrs={
            'rows': 2, 'class': 'form-control',
            'placeholder': 'Ex: manutenção do veículo, interdição da rodovia...',
        }),
        help_text='Será exibido aos passageiros na página da viagem.',
    )
