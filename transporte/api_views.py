"""Endpoints de consulta da API REST e integração de clima."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .api_serializers import ParadaSerializer, RotaSerializer, ViagemSerializer
from .models import Parada, Rota, Viagem


class PublicReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    """Disponibiliza apenas GET, sem exigir autenticação."""
    permission_classes = (AllowAny,)


class ParadaViewSet(PublicReadOnlyViewSet):
    queryset = Parada.objects.filter(ativa=True)
    serializer_class = ParadaSerializer


class RotaViewSet(PublicReadOnlyViewSet):
    queryset = Rota.objects.filter(ativa=True).select_related('operador').prefetch_related(
        'paradas_ordenadas__parada'
    )
    serializer_class = RotaSerializer


class ViagemViewSet(PublicReadOnlyViewSet):
    queryset = Viagem.objects.filter(status='agendada').select_related(
        'rota__operador', 'veiculo', 'motorista__perfil__usuario'
    ).prefetch_related('rota__paradas_ordenadas__parada')
    serializer_class = ViagemSerializer


@require_GET
def clima_atual(request):
    """Consulta o clima atual no Open-Meteo usando latitude e longitude."""
    try:
        latitude = float(request.GET['latitude'])
        longitude = float(request.GET['longitude'])
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'erro': 'Informe latitude (-90 a 90) e longitude (-180 a 180) válidas.'},
            status=400,
        )

    params = urlencode({
        'latitude': latitude,
        'longitude': longitude,
        'current': 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m',
        'timezone': 'auto',
    })
    url = f'https://api.open-meteo.com/v1/forecast?{params}'

    try:
        with urlopen(url, timeout=5) as response:
            dados = json.loads(response.read().decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return JsonResponse(
            {'erro': 'Não foi possível consultar o serviço de clima agora.'},
            status=502,
        )

    return JsonResponse({
        'latitude': dados.get('latitude'),
        'longitude': dados.get('longitude'),
        'timezone': dados.get('timezone'),
        'unidades': dados.get('current_units', {}),
        'atual': dados.get('current', {}),
        'fonte': 'Open-Meteo',
    })
