"""Descobre a área operacional (motorista ou gestor) de cada usuário logado."""

PAINEIS = {
    'motorista': 'transporte:painel_motorista',
    'gestor': 'transporte:painel_gestor',
}


def area_da_conta(usuario):
    """Retorna 'motorista', 'gestor' ou None (passageiro, admin ou anônimo)."""
    if not getattr(usuario, 'is_authenticated', False):
        return None
    perfil = getattr(usuario, 'perfil', None)
    if perfil is None:
        return None
    if perfil.tipo == 'motorista' and getattr(perfil, 'motorista', None) is not None:
        return 'motorista'
    if perfil.tipo == 'gestor':
        gestor = getattr(perfil, 'gestor', None)
        if gestor is not None and gestor.ativo:
            return 'gestor'
    return None


def painel_da_conta(usuario):
    """Nome da URL do painel do usuário operacional, ou None para passageiros."""
    return PAINEIS.get(area_da_conta(usuario))


def area_conta(request):
    """Context processor: disponibiliza {{ area_conta }} nos templates."""
    return {'area_conta': area_da_conta(request.user)}
