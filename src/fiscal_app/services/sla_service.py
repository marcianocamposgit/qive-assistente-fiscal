"""
Servico de calculo de SLA / Auditoria de prazos - US-005.
Calcula cumprimento de prazo, ranking por prestador e resumo consolidado.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict
from fiscal_app.domain.models import NotaFiscal, TipoDocumento


@dataclass
class SLANota:
    numero: str
    tipo: str
    razao_social_emitente: str
    valor: float
    rota: str
    regra: str
    prazo_dias: float
    emissao: str
    tratada_em: str
    status: str
    situacao_sla: str
    atraso_dias: float
    atraso_formatado: str


@dataclass
class SLAResumo:
    total_tratadas: int = 0
    total_calculaveis: int = 0
    no_prazo: int = 0
    fora_prazo: int = 0
    pct_no_prazo: float = 0.0
    pct_fora_prazo: float = 0.0
    tempo_medio_atraso: float = 0.0
    tempo_maximo_atraso: float = 0.0
    valor_total_atrasadas: float = 0.0


@dataclass
class RankingPrestador:
    """Ranking de SLA agrupado por prestador."""
    prestador: str
    total_tratadas: int = 0
    no_prazo: int = 0
    fora_prazo: int = 0
    pct_aderencia: float = 0.0
    atraso_medio: float = 0.0
    atraso_maximo: float = 0.0
    valor_total: float = 0.0
    valor_atrasado: float = 0.0
    acoes: str = ""  # Ex: "3 Lancada, 1 Rejeitada"


def calcular_sla_notas(notas: List[NotaFiscal], config: dict) -> List[SLANota]:
    """Calcula SLA somente de notas tratadas (com tratada_em preenchido)."""
    resultados = []

    for n in notas:
        if not n.emissao or not n.tratada_em:
            continue

        regra, prazo_dias, rota = _identificar_regra(n, config)
        if not regra:
            continue

        status_label = {"lancada": "Lancada", "rejeitada": "Rejeitada"}.get(n.status_manual, "")
        emissao_fmt = n.emissao.strftime("%d/%m/%Y %H:%M")
        tratada_fmt = n.tratada_em.strftime("%d/%m/%Y %H:%M")

        tempo_real = n.tratada_em - n.emissao
        prazo_limite = timedelta(days=prazo_dias)
        diferenca = tempo_real - prazo_limite

        if diferenca.total_seconds() <= 0:
            situacao = "OK"
            atraso = 0.0
            atraso_fmt = "OK"
        else:
            atraso = round(diferenca.total_seconds() / 86400, 1)
            situacao = "Atrasado"
            atraso_fmt = f"+{atraso}d"

        resultados.append(SLANota(
            numero=n.chave.numero,
            tipo=n.tipo.value,
            razao_social_emitente=n.razao_social_emitente,
            valor=n.valor,
            rota=rota,
            regra=regra,
            prazo_dias=prazo_dias,
            emissao=emissao_fmt,
            tratada_em=tratada_fmt,
            status=status_label,
            situacao_sla=situacao,
            atraso_dias=atraso,
            atraso_formatado=atraso_fmt,
        ))

    ordem = {"Atrasado": 0, "OK": 1}
    resultados.sort(key=lambda x: (ordem.get(x.situacao_sla, 9), -x.atraso_dias))
    return resultados


def calcular_resumo_sla(sla_notas: List[SLANota]) -> SLAResumo:
    """Gera ranking/resumo consolidado."""
    resumo = SLAResumo()
    resumo.total_tratadas = len(sla_notas)
    resumo.total_calculaveis = len(sla_notas)

    if not sla_notas:
        return resumo

    resumo.no_prazo = sum(1 for s in sla_notas if s.situacao_sla == "OK")
    resumo.fora_prazo = sum(1 for s in sla_notas if s.situacao_sla == "Atrasado")
    resumo.pct_no_prazo = round((resumo.no_prazo / resumo.total_calculaveis) * 100, 1)
    resumo.pct_fora_prazo = round((resumo.fora_prazo / resumo.total_calculaveis) * 100, 1)

    atrasadas = [s for s in sla_notas if s.situacao_sla == "Atrasado" and s.atraso_dias > 0]
    if atrasadas:
        resumo.tempo_medio_atraso = round(sum(s.atraso_dias for s in atrasadas) / len(atrasadas), 1)
        resumo.tempo_maximo_atraso = max(s.atraso_dias for s in atrasadas)
        resumo.valor_total_atrasadas = sum(s.valor for s in atrasadas)

    return resumo


def calcular_ranking_prestador(sla_notas: List[SLANota]) -> List[RankingPrestador]:
    """Agrupa SLA por prestador e ranqueia por maior gargalo."""
    if not sla_notas:
        return []

    # Agrupar por prestador
    grupos: Dict[str, List[SLANota]] = {}
    for s in sla_notas:
        nome = s.razao_social_emitente or "SEM NOME"
        if nome not in grupos:
            grupos[nome] = []
        grupos[nome].append(s)

    ranking = []
    for prestador, notas in grupos.items():
        r = RankingPrestador(prestador=prestador)
        r.total_tratadas = len(notas)
        r.no_prazo = sum(1 for n in notas if n.situacao_sla == "OK")
        r.fora_prazo = sum(1 for n in notas if n.situacao_sla == "Atrasado")
        r.pct_aderencia = round((r.no_prazo / r.total_tratadas) * 100, 1) if r.total_tratadas > 0 else 0.0
        r.valor_total = sum(n.valor for n in notas)

        atrasadas = [n for n in notas if n.situacao_sla == "Atrasado" and n.atraso_dias > 0]
        if atrasadas:
            r.atraso_medio = round(sum(n.atraso_dias for n in atrasadas) / len(atrasadas), 1)
            r.atraso_maximo = max(n.atraso_dias for n in atrasadas)
            r.valor_atrasado = sum(n.valor for n in atrasadas)

        # Resumo de acoes
        acoes = {}
        for n in notas:
            if n.status:
                acoes[n.status] = acoes.get(n.status, 0) + 1
        r.acoes = ", ".join(f"{v} {k}" for k, v in acoes.items()) if acoes else ""

        ranking.append(r)

    # Ordenar: maior atraso medio primeiro, depois por valor atrasado
    ranking.sort(key=lambda x: (-x.atraso_medio, -x.valor_atrasado))
    return ranking


def _identificar_regra(nota: NotaFiscal, config: dict):
    if nota.tipo == TipoDocumento.NFSE:
        horas = config["alertas"]["nfse_sem_tratamento"]["horas_limite"]
        prazo_dias = round(horas / 24, 2)
        return ("R1 (48h)", prazo_dias, "NFS-e")

    if nota.tipo == TipoDocumento.NFE:
        uf_orig = (nota.uf_origem or "").strip().upper()
        uf_dest = (nota.uf_destino or "").strip().upper()
        if not uf_orig or not uf_dest:
            return (None, 0, "")
        rota = f"{uf_orig} > {uf_dest}"
        if uf_orig == uf_dest:
            dias = config["alertas"]["nfe_intraestadual"]["dias_limite"]
            return (f"R2 ({dias}d)", float(dias), rota)
        else:
            dias = config["alertas"]["nfe_interestadual"]["dias_limite"]
            return (f"R3 ({dias}d)", float(dias), rota)

    return (None, 0, "")
