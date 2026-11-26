"""
Regras de alerta fiscais - US-001 + US-004.
R1: NFS-e > 48h sem tratamento (Etiqueta vazia ou S-Pedido)
R2: NF-e intraestadual > 7 dias sem manifestacao
R3: NF-e interestadual > 15 dias sem manifestacao

US-004: Notas com status_manual 'lancada' ou 'rejeitada' nao geram alerta.
"""

from datetime import datetime, timedelta
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, StatusAlerta


def aplicar_alertas(nota: NotaFiscal, agora: datetime, config: dict) -> NotaFiscal:
    """Avalia regras e atualiza status_alerta da nota."""

    # US-004: notas ja tratadas pelo usuario nao geram alerta
    if nota.status_manual in ("lancada", "rejeitada"):
        nota.status_alerta = StatusAlerta.NORMAL
        return nota

    if nota.tipo == TipoDocumento.NFSE:
        nota.status_alerta = _avaliar_r1(nota, agora, config)

    elif nota.tipo == TipoDocumento.NFE:
        if nota.uf_origem and nota.uf_destino:
            if nota.uf_origem.strip().upper() == nota.uf_destino.strip().upper():
                nota.status_alerta = _avaliar_r2(nota, agora, config)
            else:
                nota.status_alerta = _avaliar_r3(nota, agora, config)

    return nota


def _avaliar_r1(nota, agora, config):
    regra = config["alertas"]["nfse_sem_tratamento"]
    horas = regra["horas_limite"]
    pend = [e.lower() if e else "" for e in regra["etiquetas_pendentes"]]
    atual = (nota.etiqueta or "").strip().lower()
    if atual in pend and agora - nota.emissao > timedelta(hours=horas):
        return StatusAlerta.ATRASADA
    return StatusAlerta.NORMAL


def _avaliar_r2(nota, agora, config):
    dias = config["alertas"]["nfe_intraestadual"]["dias_limite"]
    if (not nota.manifestacao or not nota.manifestacao.strip()) and agora - nota.emissao > timedelta(days=dias):
        return StatusAlerta.ATRASADA
    return StatusAlerta.NORMAL


def _avaliar_r3(nota, agora, config):
    dias = config["alertas"]["nfe_interestadual"]["dias_limite"]
    if (not nota.manifestacao or not nota.manifestacao.strip()) and agora - nota.emissao > timedelta(days=dias):
        return StatusAlerta.ATRASADA
    return StatusAlerta.NORMAL
