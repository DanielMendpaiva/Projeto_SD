from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils import timezone
from django.urls import reverse

from contas.acesso import painel_da_conta
from contas.adapters import cadastro_incompleto

from transporte.models import Viagem
from .models import Reserva, Avaliacao
from .forms import ReservaForm, AvaliacaoForm


def _painel_operacional(usuario):
    """Motoristas e gestores não reservam: retorna o painel para onde devem ir."""
    return painel_da_conta(usuario)


@login_required
def reservar_viagem(request, viagem_id):
    painel = _painel_operacional(request.user)
    if painel:
        return redirect(painel)
    # Quem entrou pelo Google precisa informar CPF, telefone e nascimento antes de reservar
    if cadastro_incompleto(request.user):
        messages.info(request, 'Complete seu cadastro para poder reservar uma viagem.')
        return redirect(f"{reverse('contas:completar_cadastro')}?next={request.path}")

    viagem = get_object_or_404(Viagem, id=viagem_id)

    # Verifica se o passageiro já tem reserva para esta viagem
    reserva_existente = Reserva.objects.filter(
        viagem=viagem,
        passageiro=request.user
    ).first()

    if reserva_existente and reserva_existente.status != 'cancelada':
        messages.warning(request, 'Você já possui uma reserva para esta viagem.')
        return redirect('reservas:minhas_reservas')

    if viagem.vagas_disponiveis <= 0:
        messages.error(request, 'Não há mais vagas disponíveis para esta viagem.')
        return redirect('transporte:detalhe_viagem', viagem_id=viagem.id)

    if request.method == 'POST':
        form = ReservaForm(request.POST, viagem=viagem)
        if form.is_valid():
            qtd = form.cleaned_data['quantidade_vagas']

            # Reativa a reserva se ela estava cancelada, senão cria uma nova
            if reserva_existente:
                reserva_existente.status = 'confirmada'
                reserva_existente.quantidade_vagas = qtd
                reserva_existente.data_cancelamento = None
                reserva_existente.save()
            else:
                Reserva.objects.create(
                    viagem=viagem,
                    passageiro=request.user,
                    quantidade_vagas=qtd,
                    status='confirmada'
                )

            viagem.vagas_disponiveis -= qtd
            viagem.save()

            messages.success(request, 'Reserva confirmada com sucesso!')
            return redirect('reservas:minhas_reservas')
    else:
        form = ReservaForm(viagem=viagem)

    return render(request, 'reservas/reservar.html', {
        'viagem': viagem,
        'form': form,
    })


@login_required
def minhas_reservas(request):
    painel = _painel_operacional(request.user)
    if painel:
        return redirect(painel)
    reservas = Reserva.objects.filter(
        passageiro=request.user
    ).select_related(
        'viagem', 'viagem__rota', 'viagem__rota__operador'
    ).order_by('-data_reserva')

    viagens_avaliadas = Avaliacao.objects.filter(
        passageiro=request.user
    ).values_list('viagem_id', flat=True)

    paginator = Paginator(reservas, 10)
    reservas_paginadas = paginator.get_page(request.GET.get('page'))

    return render(request, 'reservas/minhas_reservas.html', {
        'reservas': reservas_paginadas,
        'viagens_avaliadas': list(viagens_avaliadas),
    })


@login_required
def cancelar_reserva(request, reserva_id):
    painel = _painel_operacional(request.user)
    if painel:
        return redirect(painel)
    reserva = get_object_or_404(Reserva, id=reserva_id, passageiro=request.user)

    if reserva.status == 'confirmada':
        reserva.status = 'cancelada'
        reserva.data_cancelamento = timezone.now()
        reserva.save()

        viagem = reserva.viagem
        viagem.vagas_disponiveis += reserva.quantidade_vagas
        viagem.save()

        messages.success(request, 'Reserva cancelada e vagas devolvidas.')
    else:
        messages.warning(request, 'Esta reserva não pode ser cancelada.')

    return redirect('reservas:minhas_reservas')


@login_required
def avaliar_viagem(request, reserva_id):
    painel = _painel_operacional(request.user)
    if painel:
        return redirect(painel)
    reserva = get_object_or_404(Reserva, id=reserva_id, passageiro=request.user)

    if Avaliacao.objects.filter(viagem=reserva.viagem, passageiro=request.user).exists():
        messages.info(request, 'Você já avaliou esta viagem.')
        return redirect('reservas:minhas_reservas')

    if request.method == 'POST':
        form = AvaliacaoForm(request.POST)
        if form.is_valid():
            avaliacao = form.save(commit=False)
            avaliacao.viagem = reserva.viagem
            avaliacao.passageiro = request.user
            avaliacao.save()

            messages.success(request, 'Avaliação enviada com sucesso!')
            return redirect('reservas:minhas_reservas')
    else:
        form = AvaliacaoForm()

    return render(request, 'reservas/avaliar.html', {
        'reserva': reserva,
        'form': form,
    })
