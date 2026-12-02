import unicodedata
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Sum
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone

from reservas.models import Avaliacao, Reserva
from .models import Motorista, Parada, Viagem, Rota, Veiculo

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


def _parse_data_iso(valor):
    """Converte string YYYY-MM-DD em date, retornando None se vier inválida."""
    if not valor:
        return None
    try:
        return datetime.strptime(valor, '%Y-%m-%d').date()
    except ValueError:
        return None


def montar_faixa_datas(data_str):
    """Monta 7 dias seguidos para troca rápida de data no estilo Buson."""
    data_selecionada = _parse_data_iso(data_str)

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
    if request.user.is_authenticated and _obter_motorista(request):
        return redirect('transporte:painel_motorista')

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
    if request.user.is_authenticated and _obter_motorista(request):
        return redirect('transporte:painel_motorista')

    origem = request.GET.get('origem', '').strip()
    destino = request.GET.get('destino', '').strip()
    data = request.GET.get('data', '').strip()
    data_volta = request.GET.get('data_volta', '').strip()

    rotas_ida_ids = filtrar_rotas_ids(origem, destino)
    viagens = Viagem.objects.filter(
        status='agendada',
        rota_id__in=rotas_ida_ids,
    ).select_related('rota__operador', 'veiculo').order_by('data_hora_saida')

    data_ida = _parse_data_iso(data)
    if data_ida:
        viagens = viagens.filter(data_hora_saida__date=data_ida)
    else:
        data = ''

    # Paginação simples de 12 viagens por página
    paginator = Paginator(viagens, 12)
    viagens_paginadas = paginator.get_page(request.GET.get('page'))

    # Se o passageiro preencheu data de volta (opcional), busca o sentido inverso
    viagens_volta = None
    data_volta_obj = _parse_data_iso(data_volta)
    if data_volta_obj:
        rotas_volta_ids = filtrar_rotas_ids(destino, origem)
        viagens_volta = Viagem.objects.filter(
            status='agendada',
            rota_id__in=rotas_volta_ids,
            data_hora_saida__date=data_volta_obj,
        ).select_related('rota__operador', 'veiculo').order_by('data_hora_saida')
    else:
        data_volta = ''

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
    """Exibe todos os dados de uma viagem, paradas e onde o motorista já passou."""
    if request.user.is_authenticated and _obter_motorista(request):
        return redirect('transporte:painel_motorista')

    viagem = get_object_or_404(Viagem, id=viagem_id)
    paradas = list(viagem.rota.paradas_ordenadas.select_related('parada').order_by('ordem'))
    paradas_concluidas_ids = list(viagem.paradas_concluidas.values_list('id', flat=True))

    # Descobre qual foi a última parada já percorrida pelo motorista na ordem da rota
    paradas_passadas = [pr for pr in paradas if pr.parada_id in paradas_concluidas_ids]
    ultima_parada_passada = paradas_passadas[-1] if paradas_passadas else None

    return render(request, 'transporte/detalhe_viagem.html', {
        'viagem': viagem,
        'paradas': paradas,
        'paradas_concluidas_ids': paradas_concluidas_ids,
        'ultima_parada_passada': ultima_parada_passada,
        'total_paradas_passadas': len(paradas_passadas),
    })


# ============================================================
# Área Operacional do Motorista
# ============================================================

def _obter_motorista(request):
    """Retorna o vínculo Motorista do usuário logado ou None."""
    perfil = getattr(request.user, 'perfil', None)
    if not perfil or perfil.tipo != 'motorista':
        return None
    return getattr(perfil, 'motorista', None)


@login_required
def painel_motorista(request):
    """Painel inicial do motorista: começa por Hoje e dias da semana (03/12, 04/12...)."""
    motorista = _obter_motorista(request)
    if not motorista:
        messages.warning(request, 'Esta área é exclusiva para contas de motorista.')
        return redirect('transporte:home')

    hoje = timezone.localdate()
    hoje_iso = hoje.strftime('%Y-%m-%d')
    data_filtro = request.GET.get('data', '').strip()
    status_filtro = request.GET.get('status', '').strip()

    # Se não escolheu filtro nem data, abre direto nas viagens de Hoje
    if not data_filtro and not status_filtro:
        data_filtro = hoje_iso
        status_filtro = 'hoje'

    todas_viagens = Viagem.objects.filter(motorista=motorista).select_related(
        'rota__operador', 'veiculo'
    )

    # Destaca no topo a viagem em andamento agora ou a próxima saída de hoje/escala
    viagem_destaque = (
        todas_viagens.filter(status='em_andamento').order_by('data_hora_saida').first()
        or todas_viagens.filter(status='agendada', data_hora_saida__date=hoje).order_by('data_hora_saida').first()
        or todas_viagens.filter(status='agendada', data_hora_saida__date__gte=hoje).order_by('data_hora_saida').first()
    )

    viagens = todas_viagens
    data_obj = _parse_data_iso(data_filtro)
    if data_obj:
        viagens = viagens.filter(data_hora_saida__date=data_obj).order_by('data_hora_saida')
    elif status_filtro == 'concluida':
        data_filtro = ''
        viagens = viagens.filter(status='concluida').order_by('-data_hora_saida')
    else:
        data_filtro = ''
        status_filtro = 'todas'
        viagens = viagens.order_by('-data_hora_saida')

    # Botões rápidos da semana: Hoje, 03/12, 04/12...
    faixa_dias_semana = []
    for i in range(7):
        dia = hoje + timedelta(days=i)
        dia_iso = dia.strftime('%Y-%m-%d')
        rotulo = 'Hoje' if i == 0 else dia.strftime('%d/%m')
        faixa_dias_semana.append({
            'data_iso': dia_iso,
            'rotulo': rotulo,
            'ativa': (data_filtro == dia_iso),
        })

    # Calcula resumo rápido de passageiros e receita para cada viagem listada
    viagens_lista = []
    for v in viagens:
        reservas_ativas = v.reservas.filter(status__in=['confirmada', 'utilizada'])
        vagas_reservadas = sum(r.quantidade_vagas for r in reservas_ativas)
        vagas_embarcadas = sum(r.quantidade_vagas for r in reservas_ativas if r.status == 'utilizada')
        viagens_lista.append({
            'viagem': v,
            'vagas_reservadas': vagas_reservadas,
            'vagas_embarcadas': vagas_embarcadas,
            'faturamento_previsto': vagas_reservadas * v.preco,
        })

    paginator = Paginator(viagens_lista, 8)
    viagens_paginadas = paginator.get_page(request.GET.get('page'))

    # Métricas gerais do motorista (sem card de Agendadas)
    qtd_hoje = todas_viagens.filter(data_hora_saida__date=hoje, status__in=['agendada', 'em_andamento']).count()
    qtd_concluidas = todas_viagens.filter(status='concluida').count()
    media_nota = Avaliacao.objects.filter(viagem__motorista=motorista).aggregate(media=Avg('nota'))['media']

    return render(request, 'transporte/motorista_painel.html', {
        'motorista': motorista,
        'viagem_destaque': viagem_destaque,
        'viagens': viagens_paginadas,
        'faixa_dias_semana': faixa_dias_semana,
        'data_filtro': data_filtro,
        'status_filtro': status_filtro,
        'qtd_hoje': qtd_hoje,
        'qtd_concluidas': qtd_concluidas,
        'media_nota': media_nota,
    })


@login_required
def operacao_viagem(request, viagem_id):
    """Tela operacional da viagem: iniciar/finalizar, lista de passageiros, check-in e avulsos."""
    motorista = _obter_motorista(request)
    if not motorista:
        messages.warning(request, 'Esta área é exclusiva para contas de motorista.')
        return redirect('transporte:home')

    viagem = get_object_or_404(
        Viagem.objects.select_related('rota__operador', 'veiculo'),
        id=viagem_id,
        motorista=motorista,
    )

    if request.method == 'POST':
        acao = request.POST.get('acao', '')

        if acao == 'iniciar_viagem':
            if viagem.status == 'agendada':
                viagem.status = 'em_andamento'
                viagem.save()
                messages.success(request, 'Viagem iniciada! Bom trajeto e condução segura.')
            else:
                messages.warning(request, 'Esta viagem não está no status Agendada.')

        elif acao == 'finalizar_viagem':
            if viagem.status in ('agendada', 'em_andamento'):
                viagem.status = 'concluida'
                viagem.data_hora_chegada = timezone.now()
                viagem.save()
                # Passageiros ainda marcados como 'confirmada' sem cancelar não alteramos forçado, apenas notificamos
                messages.success(request, 'Viagem finalizada com sucesso!')
            else:
                messages.warning(request, 'Esta viagem já foi encerrada.')

        elif acao == 'confirmar_embarque':
            reserva_id = request.POST.get('reserva_id')
            reserva = get_object_or_404(Reserva, id=reserva_id, viagem=viagem)
            if reserva.status == 'confirmada':
                reserva.status = 'utilizada'
                reserva.save()
                messages.success(
                    request,
                    f'Embarque confirmado para {reserva.passageiro.get_full_name() or reserva.passageiro.username}.'
                )

        elif acao == 'desfazer_embarque':
            reserva_id = request.POST.get('reserva_id')
            reserva = get_object_or_404(Reserva, id=reserva_id, viagem=viagem)
            if reserva.status == 'utilizada':
                reserva.status = 'confirmada'
                reserva.save()
                messages.info(request, 'Check-in desfeito; passageiro voltou para Confirmada.')

        elif acao == 'registrar_avulso':
            if viagem.vagas_disponiveis > 0:
                viagem.vagas_disponiveis -= 1
                viagem.save()
                messages.success(request, 'Passageiro avulso registrado (-1 vaga disponível).')
            else:
                messages.warning(request, 'Não há vagas disponíveis para registrar passageiro avulso.')

        elif acao == 'liberar_avulso':
            if viagem.vagas_disponiveis < viagem.veiculo.capacidade:
                viagem.vagas_disponiveis += 1
                viagem.save()
                messages.info(request, '1 vaga liberada no veículo.')

        elif acao == 'salvar_observacao':
            viagem.observacoes = request.POST.get('observacoes', '').strip()
            viagem.save()
            messages.success(request, 'Aviso da viagem atualizado para os passageiros.')

        elif acao == 'atualizar_paradas':
            # Marca quais pontos de parada da rota o motorista já percorreu nesta viagem
            ids_marcados = request.POST.getlist('paradas_passadas')
            paradas_validas = Parada.objects.filter(id__in=ids_marcados, rotas=viagem.rota)
            viagem.paradas_concluidas.set(paradas_validas)
            messages.success(request, 'Pontos de parada atualizados! O passageiro já consegue acompanhar seu progresso.')

        return redirect('transporte:operacao_viagem', viagem_id=viagem.id)

    reservas_ativas = Reserva.objects.filter(
        viagem=viagem,
        status__in=['confirmada', 'utilizada'],
    ).select_related('passageiro', 'passageiro__perfil').order_by('status', 'passageiro__first_name')

    reservas_canceladas = Reserva.objects.filter(
        viagem=viagem,
        status='cancelada',
    ).select_related('passageiro', 'passageiro__perfil').order_by('-data_cancelamento')

    paradas = viagem.rota.paradas_ordenadas.select_related('parada').order_by('ordem')
    paradas_concluidas_ids = list(viagem.paradas_concluidas.values_list('id', flat=True))

    total_vagas_reservadas = sum(r.quantidade_vagas for r in reservas_ativas)
    total_embarcados = sum(r.quantidade_vagas for r in reservas_ativas if r.status == 'utilizada')
    total_receita = sum(r.valor_total for r in reservas_ativas)
    capacidade = viagem.veiculo.capacidade or 1
    ocupacao_percentual = min(100, round(((capacidade - viagem.vagas_disponiveis) / capacidade) * 100))

    return render(request, 'transporte/motorista_viagem.html', {
        'motorista': motorista,
        'viagem': viagem,
        'reservas_ativas': reservas_ativas,
        'reservas_canceladas': reservas_canceladas,
        'paradas': paradas,
        'paradas_concluidas_ids': paradas_concluidas_ids,
        'total_vagas_reservadas': total_vagas_reservadas,
        'total_embarcados': total_embarcados,
        'total_receita': total_receita,
        'ocupacao_percentual': ocupacao_percentual,
    })


@login_required
def avaliacoes_motorista(request):
    """Exibe nota média, feedbacks dos passageiros e dados da CNH/cooperativa do motorista."""
    motorista = _obter_motorista(request)
    if not motorista:
        messages.warning(request, 'Esta área é exclusiva para contas de motorista.')
        return redirect('transporte:home')

    avaliacoes_qs = Avaliacao.objects.filter(
        viagem__motorista=motorista
    ).select_related('passageiro', 'viagem__rota').order_by('-criada_em')

    media_nota = avaliacoes_qs.aggregate(media=Avg('nota'))['media']
    total_avaliacoes = avaliacoes_qs.count()
    veiculos_coop = Veiculo.objects.filter(operador=motorista.operador, ativo=True).order_by('placa')

    paginator = Paginator(avaliacoes_qs, 10)
    avaliacoes = paginator.get_page(request.GET.get('page'))

    return render(request, 'transporte/motorista_avaliacoes.html', {
        'motorista': motorista,
        'avaliacoes': avaliacoes,
        'media_nota': media_nota,
        'total_avaliacoes': total_avaliacoes,
        'veiculos_coop': veiculos_coop,
    })
