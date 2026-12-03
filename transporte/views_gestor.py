"""Área do Gestor de cooperativa, restrita ao próprio Operador (consulta e ações operacionais)."""
from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from reservas.models import Avaliacao, Reserva
from .forms import CancelarViagemForm, ViagemGestorForm
from .models import Motorista, Veiculo, Viagem

STATUS_ATIVOS = ['confirmada', 'utilizada']


def obter_gestor(usuario):
    """Retorna o vínculo Gestor ativo do usuário ou None."""
    perfil = getattr(usuario, 'perfil', None)
    if not perfil or perfil.tipo != 'gestor':
        return None
    gestor = getattr(perfil, 'gestor', None)
    if gestor is None or not gestor.ativo:
        return None
    return gestor


def gestor_required(view):
    """Libera a view apenas para gestores, injetando o vínculo em request.gestor."""
    @login_required
    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        gestor = obter_gestor(request.user)
        if gestor is None:
            messages.warning(request, 'Esta área é exclusiva para gestores de cooperativa.')
            return redirect('transporte:home')
        request.gestor = gestor
        return view(request, *args, **kwargs)
    return _wrapped


def _viagens_da_cooperativa(operador):
    """Todas as viagens das linhas da cooperativa, com ocupação já calculada no banco."""
    return Viagem.objects.filter(rota__operador=operador).select_related(
        'rota', 'veiculo', 'motorista__perfil__usuario'
    ).annotate(
        vagas_reservadas=Coalesce(
            Sum('reservas__quantidade_vagas', filter=Q(reservas__status__in=STATUS_ATIVOS)), 0
        ),
    )


def _receita(reservas_qs):
    """Soma quantidade_vagas x preço da viagem das reservas informadas."""
    valor = ExpressionWrapper(
        F('quantidade_vagas') * F('viagem__preco'),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    return reservas_qs.aggregate(total=Sum(valor))['total'] or 0


def _filtros_sem_pagina(request):
    """Query string atual sem o parâmetro page, para montar os links da paginação."""
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()


def _ocupacao_percentual(viagem):
    capacidade = viagem.veiculo.capacidade or 1
    return min(100, round(((capacidade - viagem.vagas_disponiveis) / capacidade) * 100))


@gestor_required
def painel_gestor(request):
    """Visão geral da operação da cooperativa: indicadores e agenda de viagens."""
    gestor = request.gestor
    operador = gestor.operador
    agora = timezone.now()
    hoje = timezone.localdate()
    hoje_iso = hoje.strftime('%Y-%m-%d')

    data_filtro = request.GET.get('data', '').strip()
    status_filtro = request.GET.get('status', '').strip()
    motorista_filtro = request.GET.get('motorista', '').strip()
    if not data_filtro and not status_filtro:
        data_filtro = hoje_iso

    todas = _viagens_da_cooperativa(operador)
    viagens = todas
    if data_filtro:
        viagens = viagens.filter(data_hora_saida__date=data_filtro).order_by('data_hora_saida')
    elif status_filtro in ('agendada', 'em_andamento', 'concluida', 'cancelada'):
        ordem = 'data_hora_saida' if status_filtro in ('agendada', 'em_andamento') else '-data_hora_saida'
        viagens = viagens.filter(status=status_filtro).order_by(ordem)
    else:
        status_filtro = 'todas'
        viagens = viagens.order_by('-data_hora_saida')

    motoristas_coop = Motorista.objects.filter(operador=operador).select_related('perfil__usuario')
    if motorista_filtro.isdigit():
        viagens = viagens.filter(motorista_id=int(motorista_filtro))

    viagens_lista = [
        {
            'viagem': v,
            'ocupacao': _ocupacao_percentual(v),
            'receita_prevista': v.vagas_reservadas * v.preco,
        }
        for v in viagens
    ]
    paginator = Paginator(viagens_lista, 10)
    viagens_paginadas = paginator.get_page(request.GET.get('page'))

    # Faixa rápida: Hoje + próximos 6 dias
    faixa_dias = []
    for i in range(7):
        dia = hoje + timedelta(days=i)
        dia_iso = dia.strftime('%Y-%m-%d')
        faixa_dias.append({
            'data_iso': dia_iso,
            'rotulo': 'Hoje' if i == 0 else dia.strftime('%d/%m'),
            'ativa': data_filtro == dia_iso,
        })

    # Indicadores
    proximas = todas.filter(status='agendada', data_hora_saida__gte=agora, data_hora_saida__lt=agora + timedelta(days=7))
    ocupacoes = [_ocupacao_percentual(v) for v in proximas]
    reservas_coop = Reserva.objects.filter(viagem__rota__operador=operador, status__in=STATUS_ATIVOS)
    inicio_mes = hoje.replace(day=1)

    indicadores = {
        'viagens_hoje': todas.filter(data_hora_saida__date=hoje).exclude(status='cancelada').count(),
        'em_andamento': todas.filter(status='em_andamento').count(),
        'proximas_7_dias': len(ocupacoes),
        'ocupacao_media': round(sum(ocupacoes) / len(ocupacoes)) if ocupacoes else None,
        'receita_mes': _receita(reservas_coop.filter(viagem__data_hora_saida__date__gte=inicio_mes)),
        'nota_media': Avaliacao.objects.filter(viagem__rota__operador=operador).aggregate(m=Avg('nota'))['m'],
        'motoristas_ativos': motoristas_coop.filter(ativo=True).count(),
        'veiculos_ativos': Veiculo.objects.filter(operador=operador, ativo=True).count(),
    }

    return render(request, 'transporte/gestor_painel.html', {
        'gestor': gestor,
        'operador': operador,
        'indicadores': indicadores,
        'viagens': viagens_paginadas,
        'faixa_dias': faixa_dias,
        'data_filtro': data_filtro,
        'status_filtro': status_filtro,
        'motorista_filtro': motorista_filtro,
        'motoristas_coop': motoristas_coop.order_by('perfil__usuario__first_name'),
        'filtros_qs': _filtros_sem_pagina(request),
    })


@gestor_required
def viagem_gestor(request, viagem_id):
    """Detalhe de uma viagem da cooperativa: ocupação, passageiros, paradas e avaliações."""
    operador = request.gestor.operador
    # Viagens de outras cooperativas retornam 404
    viagem = get_object_or_404(
        Viagem.objects.select_related('rota', 'veiculo', 'motorista__perfil__usuario'),
        id=viagem_id,
        rota__operador=operador,
    )

    reservas = Reserva.objects.filter(viagem=viagem).select_related('passageiro', 'passageiro__perfil')
    reservas_ativas = reservas.filter(status__in=STATUS_ATIVOS).order_by('status', 'passageiro__first_name')
    reservas_canceladas = reservas.filter(status='cancelada').order_by('-data_cancelamento')

    total_reservado = sum(r.quantidade_vagas for r in reservas_ativas)
    total_embarcado = sum(r.quantidade_vagas for r in reservas_ativas if r.status == 'utilizada')
    paradas = viagem.rota.paradas_ordenadas.select_related('parada').order_by('ordem')
    paradas_concluidas_ids = set(viagem.paradas_concluidas.values_list('id', flat=True))
    avaliacoes = viagem.avaliacoes.select_related('passageiro').order_by('-criada_em')

    return render(request, 'transporte/gestor_viagem.html', {
        'gestor': request.gestor,
        'operador': operador,
        'viagem': viagem,
        'reservas_ativas': reservas_ativas,
        'reservas_canceladas': reservas_canceladas,
        'total_reservado': total_reservado,
        'total_embarcado': total_embarcado,
        'receita': _receita(reservas_ativas),
        'ocupacao': _ocupacao_percentual(viagem),
        'paradas': paradas,
        'paradas_concluidas_ids': paradas_concluidas_ids,
        'avaliacoes': avaliacoes,
        'media_viagem': avaliacoes.aggregate(m=Avg('nota'))['m'],
        'cancelar_form': CancelarViagemForm(),
    })


@gestor_required
def equipe_gestor(request):
    """Motoristas e frota da cooperativa com desempenho de cada um."""
    operador = request.gestor.operador
    agora = timezone.now()

    motoristas = Motorista.objects.filter(operador=operador).select_related('perfil__usuario').annotate(
        total_viagens=Count('viagens', filter=Q(viagens__rota__operador=operador), distinct=True),
        concluidas=Count(
            'viagens', filter=Q(viagens__rota__operador=operador, viagens__status='concluida'), distinct=True
        ),
        proximas=Count(
            'viagens',
            filter=Q(viagens__rota__operador=operador, viagens__status='agendada', viagens__data_hora_saida__gte=agora),
            distinct=True,
        ),
        media_nota=Avg('viagens__avaliacoes__nota', filter=Q(viagens__rota__operador=operador)),
        total_avaliacoes=Count(
            'viagens__avaliacoes', filter=Q(viagens__rota__operador=operador), distinct=True
        ),
    ).order_by('-ativo', 'perfil__usuario__first_name')

    veiculos = Veiculo.objects.filter(operador=operador).annotate(
        total_viagens=Count('viagens', filter=Q(viagens__rota__operador=operador), distinct=True),
        proximas=Count(
            'viagens',
            filter=Q(viagens__rota__operador=operador, viagens__status='agendada', viagens__data_hora_saida__gte=agora),
            distinct=True,
        ),
    ).order_by('-ativo', 'placa')

    return render(request, 'transporte/gestor_equipe.html', {
        'gestor': request.gestor,
        'operador': operador,
        'motoristas': motoristas,
        'veiculos': veiculos,
        'capacidade_total': sum(v.capacidade for v in veiculos if v.ativo),
    })


@gestor_required
def avaliacoes_gestor(request):
    """Avaliações dos passageiros nas viagens da cooperativa, com filtro por motorista e nota."""
    operador = request.gestor.operador
    avaliacoes_qs = Avaliacao.objects.filter(viagem__rota__operador=operador).select_related(
        'passageiro', 'viagem__rota', 'viagem__motorista__perfil__usuario'
    ).order_by('-criada_em')

    resumo = avaliacoes_qs.aggregate(media=Avg('nota'), total=Count('id'))
    distribuicao = []
    for nota in range(5, 0, -1):
        qtd = avaliacoes_qs.filter(nota=nota).count()
        distribuicao.append({
            'nota': nota,
            'qtd': qtd,
            'percentual': round(qtd * 100 / resumo['total']) if resumo['total'] else 0,
        })

    motorista_filtro = request.GET.get('motorista', '').strip()
    nota_filtro = request.GET.get('nota', '').strip()
    if motorista_filtro.isdigit():
        avaliacoes_qs = avaliacoes_qs.filter(viagem__motorista_id=int(motorista_filtro))
    if nota_filtro in ('1', '2', '3', '4', '5'):
        avaliacoes_qs = avaliacoes_qs.filter(nota=int(nota_filtro))

    paginator = Paginator(avaliacoes_qs, 10)

    return render(request, 'transporte/gestor_avaliacoes.html', {
        'gestor': request.gestor,
        'operador': operador,
        'avaliacoes': paginator.get_page(request.GET.get('page')),
        'resumo': resumo,
        'distribuicao': distribuicao,
        'motoristas_coop': Motorista.objects.filter(operador=operador).select_related('perfil__usuario')
        .order_by('perfil__usuario__first_name'),
        'motorista_filtro': motorista_filtro,
        'nota_filtro': nota_filtro,
        'filtros_qs': _filtros_sem_pagina(request),
    })


# ============================================================
# Fase 2: ações operacionais do gestor
# ============================================================

def _viagem_da_cooperativa(request, viagem_id):
    """Busca a viagem garantindo que pertence à cooperativa do gestor (senão 404)."""
    return get_object_or_404(
        Viagem.objects.select_related('rota', 'veiculo', 'motorista__perfil__usuario'),
        id=viagem_id,
        rota__operador=request.gestor.operador,
    )


@gestor_required
def agendar_viagem_gestor(request):
    """Agenda uma nova viagem em uma linha da cooperativa."""
    operador = request.gestor.operador
    form = ViagemGestorForm(request.POST or None, operador=operador)
    if request.method == 'POST':
        if form.is_valid():
            viagem = form.save()
            messages.success(request, f'Viagem {viagem.rota.nome} agendada com {viagem.vagas_disponiveis} vagas.')
            return redirect('transporte:viagem_gestor', viagem_id=viagem.id)
        messages.error(request, 'Não foi possível agendar. Confira os campos destacados.')

    return render(request, 'transporte/gestor_viagem_form.html', {
        'gestor': request.gestor,
        'operador': operador,
        'form': form,
        'viagem': None,
    })


@gestor_required
def editar_viagem_gestor(request, viagem_id):
    """Reescala motorista/veículo, horário e aviso de uma viagem ainda agendada."""
    viagem = _viagem_da_cooperativa(request, viagem_id)
    if viagem.status != 'agendada':
        messages.warning(request, 'Somente viagens agendadas podem ser editadas.')
        return redirect('transporte:viagem_gestor', viagem_id=viagem.id)

    form = ViagemGestorForm(request.POST or None, instance=viagem, operador=request.gestor.operador)
    if request.method == 'POST':
        if form.is_valid():
            if form.has_changed():
                form.save()
                messages.success(request, 'Viagem atualizada com sucesso.')
            else:
                messages.info(request, 'Nenhuma alteração foi feita.')
            return redirect('transporte:viagem_gestor', viagem_id=viagem.id)
        messages.error(request, 'Não foi possível salvar. Confira os campos destacados.')

    return render(request, 'transporte/gestor_viagem_form.html', {
        'gestor': request.gestor,
        'operador': request.gestor.operador,
        'form': form,
        'viagem': viagem,
    })


@require_POST
@gestor_required
def cancelar_viagem_gestor(request, viagem_id):
    """Cancela a viagem, cancela as reservas confirmadas e registra o motivo para os passageiros."""
    viagem = _viagem_da_cooperativa(request, viagem_id)
    if viagem.status != 'agendada':
        messages.warning(request, 'Somente viagens agendadas podem ser canceladas.')
        return redirect('transporte:viagem_gestor', viagem_id=viagem.id)

    form = CancelarViagemForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Informe o motivo do cancelamento.')
        return redirect('transporte:viagem_gestor', viagem_id=viagem.id)

    with transaction.atomic():
        reservas = list(Reserva.objects.select_for_update().filter(viagem=viagem, status='confirmada'))
        vagas_devolvidas = sum(r.quantidade_vagas for r in reservas)
        Reserva.objects.filter(pk__in=[r.pk for r in reservas]).update(
            status='cancelada', data_cancelamento=timezone.now()
        )

        viagem.status = 'cancelada'
        viagem.vagas_disponiveis = min(viagem.vagas_disponiveis + vagas_devolvidas, viagem.veiculo.capacidade)
        viagem.observacoes = f"Viagem cancelada pela cooperativa: {form.cleaned_data['motivo'].strip()}"
        viagem.save()

    messages.success(
        request,
        f'Viagem cancelada. {len(reservas)} reserva(s) de passageiros foram canceladas automaticamente.',
    )
    return redirect('transporte:viagem_gestor', viagem_id=viagem.id)


def _escalas_futuras(**filtro):
    return Viagem.objects.filter(status='agendada', data_hora_saida__gte=timezone.now(), **filtro).count()


@require_POST
@gestor_required
def alternar_motorista_gestor(request, motorista_id):
    """Ativa ou desativa um motorista da cooperativa."""
    motorista = get_object_or_404(Motorista, id=motorista_id, operador=request.gestor.operador)
    nome = motorista.perfil.usuario.get_full_name() or motorista.perfil.usuario.username

    if motorista.ativo:
        pendentes = _escalas_futuras(motorista=motorista)
        if pendentes:
            messages.error(
                request,
                f'{nome} tem {pendentes} viagem(ns) agendada(s). Reescale-as para outro motorista antes de desativar.',
            )
            return redirect('transporte:equipe_gestor')

    motorista.ativo = not motorista.ativo
    motorista.save(update_fields=['ativo'])
    messages.success(request, f"Motorista {nome} {'ativado(a)' if motorista.ativo else 'desativado(a)'}.")
    return redirect('transporte:equipe_gestor')


@require_POST
@gestor_required
def alternar_veiculo_gestor(request, veiculo_id):
    """Ativa ou desativa um veículo da frota da cooperativa."""
    veiculo = get_object_or_404(Veiculo, id=veiculo_id, operador=request.gestor.operador)

    if veiculo.ativo:
        pendentes = _escalas_futuras(veiculo=veiculo)
        if pendentes:
            messages.error(
                request,
                f'O veículo {veiculo.placa} tem {pendentes} viagem(ns) agendada(s). '
                'Troque o veículo dessas viagens antes de desativar.',
            )
            return redirect('transporte:equipe_gestor')

    veiculo.ativo = not veiculo.ativo
    veiculo.save(update_fields=['ativo'])
    messages.success(request, f"Veículo {veiculo.placa} {'ativado' if veiculo.ativo else 'desativado'}.")
    return redirect('transporte:equipe_gestor')
