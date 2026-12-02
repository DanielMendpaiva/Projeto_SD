import unicodedata
from datetime import datetime, timedelta

from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404
from django.utils import timezone

from .models import Viagem, Rota

DIAS_SEMANA = ['seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.', 'dom.']
MESES_CURTOS = ['jan.', 'fev.', 'mar.', 'abr.', 'mai.', 'jun.', 'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.']


def normalizar_texto(texto):
    """Remove acentos e coloca em minúsculas para comparar buscas sem erro de digitação."""
    if not texto:
        return ''
    sem_acento = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('ASCII')
    return ' '.join(sem_acento.lower().split())


def coletar_locais_sugeridos():
    """Extrai os nomes limpos de cidades e distritos das rotas para autocompletar na busca."""
    locais = set()
    for rota in Rota.objects.filter(ativa=True):
        partes = rota.nome.split('→') if '→' in rota.nome else [rota.nome]
        for parte in partes:
            for item in parte.split('/'):
                # Remove "(PE)" ou "(BA)" para a sugestão ficar limpa
                nome_limpo = item.split('(')[0].strip()
                if nome_limpo:
                    locais.add(nome_limpo)
    return sorted(locais)


def filtrar_rotas_ids(origem_q, destino_q):
    """Retorna os IDs das rotas ativas que respeitam o sentido Origem -> Destino."""
    orig = normalizar_texto(origem_q)
    dest = normalizar_texto(destino_q)
    rotas = Rota.objects.filter(ativa=True).prefetch_related('paradas_ordenadas__parada')

    if not orig and not dest:
        return [r.id for r in rotas]

    ids_validos = []
    for rota in rotas:
        nome_norm = normalizar_texto(rota.nome)

        # Caso o usuário tenha clicado direto em um card "Cidade A -> Cidade B" da Home
        if '→' in origem_q and not dest:
            if orig in nome_norm:
                ids_validos.append(rota.id)
            continue

        if '→' in rota.nome:
            lado_a, lado_b = [normalizar_texto(p) for p in rota.nome.split('→', 1)]
        else:
            lado_a = lado_b = nome_norm

        paradas = list(rota.paradas_ordenadas.all().order_by('ordem'))
        pontos = [(0, lado_a)]
        for p in paradas:
            pontos.append((p.ordem, normalizar_texto(p.parada.nome)))
        pontos.append((999, lado_b))

        if orig and dest:
            if orig == dest:
                continue
            pos_orig = [pos for pos, nome in pontos if orig in nome]
            pos_dest = [pos for pos, nome in pontos if dest in nome]
            # Garante que a origem aparece antes do destino no trajeto da linha
            if pos_orig and pos_dest and min(pos_orig) < max(pos_dest):
                ids_validos.append(rota.id)
        elif orig:
            if orig in lado_a or (orig not in lado_b and any(orig in nome for _, nome in pontos[1:-2])):
                ids_validos.append(rota.id)
        elif dest:
            if dest in lado_b or (dest not in lado_a and any(dest in nome for _, nome in pontos[2:-1])):
                ids_validos.append(rota.id)

    return ids_validos


def montar_faixa_datas(data_str):
    """Monta 7 dias seguidos para troca rápida de data no estilo Buson."""
    data_selecionada = None
    if data_str:
        try:
            data_selecionada = datetime.strptime(data_str, '%Y-%m-%d').date()
        except ValueError:
            data_selecionada = None

    hoje = timezone.localdate()
    inicio = (data_selecionada - timedelta(days=2)) if data_selecionada else hoje

    faixa = []
    for i in range(7):
        dia = inicio + timedelta(days=i)
        faixa.append({
            'data_iso': dia.strftime('%Y-%m-%d'),
            'dia_semana': DIAS_SEMANA[dia.weekday()],
            'dia_mes': dia.day,
            'mes': MESES_CURTOS[dia.month - 1],
            'ativa': (data_selecionada == dia),
        })
    return faixa


def home(request):
    """Pagina inicial: mostra o formulario de busca e as proximas viagens."""
    viagens = Viagem.objects.filter(status='agendada').select_related(
        'rota__operador', 'veiculo'
    ).order_by('data_hora_saida')[:6]
    rotas = Rota.objects.filter(ativa=True).select_related('operador')

    return render(request, 'transporte/home.html', {
        'viagens': viagens,
        'rotas': rotas,
        'locais_sugeridos': coletar_locais_sugeridos(),
    })


def lista_viagens(request):
    """Lista as viagens com busca direcional (origem -> destino), data de ida e volta opcional."""
    origem = request.GET.get('origem', '').strip()
    destino = request.GET.get('destino', '').strip()
    data = request.GET.get('data', '').strip()
    data_volta = request.GET.get('data_volta', '').strip()

    rotas_ida_ids = filtrar_rotas_ids(origem, destino)
    viagens = Viagem.objects.filter(
        status='agendada',
        rota_id__in=rotas_ida_ids,
    ).select_related('rota__operador', 'veiculo').order_by('data_hora_saida')

    if data:
        viagens = viagens.filter(data_hora_saida__date=data)

    # Paginação simples de 12 viagens por página
    paginator = Paginator(viagens, 12)
    viagens_paginadas = paginator.get_page(request.GET.get('page'))

    # Se o passageiro preencheu data de volta (opcional), busca o sentido inverso
    viagens_volta = None
    if data_volta:
        rotas_volta_ids = filtrar_rotas_ids(destino, origem)
        viagens_volta = Viagem.objects.filter(
            status='agendada',
            rota_id__in=rotas_volta_ids,
            data_hora_saida__date=data_volta,
        ).select_related('rota__operador', 'veiculo').order_by('data_hora_saida')

    return render(request, 'transporte/lista_viagens.html', {
        'viagens': viagens_paginadas,
        'viagens_volta': viagens_volta,
        'origem': origem,
        'destino': destino,
        'data': data,
        'data_volta': data_volta,
        'faixa_datas': montar_faixa_datas(data),
        'locais_sugeridos': coletar_locais_sugeridos(),
    })


def detalhe_viagem(request, viagem_id):
    """Exibe todos os dados de uma viagem e suas paradas."""
    viagem = get_object_or_404(Viagem, id=viagem_id)
    # busca as paradas ordenadas pela sequencia da rota
    paradas = viagem.rota.paradas_ordenadas.all().order_by('ordem')

    return render(request, 'transporte/detalhe_viagem.html', {
        'viagem': viagem,
        'paradas': paradas,
    })
