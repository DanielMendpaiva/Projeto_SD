"""Representações públicas e somente leitura dos recursos de transporte."""
from rest_framework import serializers

from .models import Parada, ParadaRota, Rota, Veiculo, Viagem


class ParadaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parada
        fields = ('id', 'nome', 'endereco', 'latitude', 'longitude', 'referencia')


class ParadaRotaSerializer(serializers.ModelSerializer):
    parada = ParadaSerializer(read_only=True)

    class Meta:
        model = ParadaRota
        fields = ('ordem', 'tempo_estimado', 'parada')


class RotaSerializer(serializers.ModelSerializer):
    operador = serializers.StringRelatedField()
    paradas_ordenadas = ParadaRotaSerializer(many=True, read_only=True)

    class Meta:
        model = Rota
        fields = ('id', 'nome', 'descricao', 'operador', 'ativa', 'paradas_ordenadas')


class VeiculoResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Veiculo
        fields = ('modelo', 'tipo', 'capacidade')


class ViagemSerializer(serializers.ModelSerializer):
    rota = RotaSerializer(read_only=True)
    veiculo = VeiculoResumoSerializer(read_only=True)
    motorista = serializers.SerializerMethodField()

    class Meta:
        model = Viagem
        fields = (
            'id', 'rota', 'veiculo', 'motorista', 'data_hora_saida',
            'data_hora_chegada', 'status', 'vagas_disponiveis', 'preco',
            'observacoes',
        )

    def get_motorista(self, viagem):
        usuario = viagem.motorista.perfil.usuario
        return usuario.get_full_name() or usuario.first_name or 'Motorista'
