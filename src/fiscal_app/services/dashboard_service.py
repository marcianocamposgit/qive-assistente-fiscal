"""
Servico de dados do dashboard - US-002 + US-004.
Consome direto o repository e alert_rules da US-001.
Respeita status_manual do usuario (US-004).
"""

import sqlite3
from datetime import datetime
from dataclasses import dataclass
from typing import List


@dataclass
class KPIs:
    documentos_identificados: int = 0
    lancados_tratados: int = 0
    aguardando_em_prazo: int = 0
    pendencias_alertas: int = 0


@dataclass
class PendenciaPrioritaria:
    numero: str
    razao_social_emitente: str
    valor: float
    emissao: str
    tipo: str
    status_alerta: str
    status_manual: str
    badge: str
    badge_cor: str
    contexto: str
    dias_decorridos: int
    cnpj_emitente: str = ""
    cnpj_destinatario: str = ""


def calcular_kpis(conn: sqlite3.Connection) -> KPIs:
    """Calcula os 4 KPIs respeitando status_manual (US-004)."""
    cursor = conn.cursor()
    kpis = KPIs()

    # 1. Documentos identificados: total geral
    cursor.execute("SELECT COUNT(*) FROM notas_fiscais")
    kpis.documentos_identificados = cursor.fetchone()[0]

    # 2. Lancados/tratados: status_manual = 'lancada' OU 'rejeitada'
    #    OU NF-e com manifestacao E sem status manual pendente
    cursor.execute("""
        SELECT COUNT(*) FROM notas_fiscais
        WHERE status_manual = 'lancada'
           OR status_manual = 'rejeitada'
           OR (tipo = 'NF-e' AND manifestacao IS NOT NULL AND TRIM(manifestacao) != ''
               AND status_manual NOT IN ('s_pedido'))
    """)
    kpis.lancados_tratados = cursor.fetchone()[0]

    # 3. Aguardando/em prazo: status_alerta = 'normal', nao lancada/rejeitada,
    #    e ainda sem tratamento completo
    cursor.execute("""
        SELECT COUNT(*) FROM notas_fiscais
        WHERE status_alerta = 'normal'
          AND status_manual NOT IN ('lancada', 'rejeitada')
          AND (
              (tipo = 'NF-e' AND (manifestacao IS NULL OR TRIM(manifestacao) = ''))
              OR
              (tipo = 'NFS-e' AND status_manual != 'lancada')
          )
    """)
    kpis.aguardando_em_prazo = cursor.fetchone()[0]

    # 4. Pendencias/alertas: notas atrasadas + s_pedido (que nao sejam lancada/rejeitada)
    cursor.execute("""
        SELECT COUNT(*) FROM notas_fiscais
        WHERE (status_alerta = 'atrasada' AND status_manual NOT IN ('lancada', 'rejeitada'))
           OR status_manual = 's_pedido'
    """)
    kpis.pendencias_alertas = cursor.fetchone()[0]

    return kpis


def listar_pendencias_prioritarias(conn: sqlite3.Connection) -> List[PendenciaPrioritaria]:
    """Lista pendencias excluindo lancadas e rejeitadas (US-004 CA2)."""
    cursor = conn.cursor()
    agora = datetime.now()

    cursor.execute("""
        SELECT numero, razao_social_emitente, valor, emissao, tipo,
               status_alerta, etiqueta, uf_origem, uf_destino, manifestacao,
               status_manual, cnpj_emitente, cnpj_destinatario
        FROM notas_fiscais
        WHERE (status_alerta = 'atrasada' AND status_manual NOT IN ('lancada', 'rejeitada'))
           OR status_manual = 's_pedido'
        ORDER BY
            CASE WHEN status_alerta = 'atrasada' THEN 0 ELSE 1 END,
            valor DESC,
            emissao ASC
    """)

    pendencias = []
    for row in cursor.fetchall():
        (numero, razao, valor, emissao_str, tipo, status, etiqueta,
         uf_orig, uf_dest, manif, status_manual, cnpj_emit, cnpj_dest) = row

        dias = 0
        if emissao_str:
            try:
                emissao_dt = datetime.fromisoformat(emissao_str)
                dias = (agora - emissao_dt).days
            except (ValueError, TypeError):
                pass

        badge, badge_cor, contexto = _classificar_pendencia(
            tipo, status, etiqueta, uf_orig, uf_dest, manif, dias, status_manual
        )

        pendencias.append(PendenciaPrioritaria(
            numero=numero,
            razao_social_emitente=razao or "",
            valor=valor or 0,
            emissao=emissao_str or "",
            tipo=tipo or "",
            status_alerta=status or "",
            status_manual=status_manual or "",
            badge=badge,
            badge_cor=badge_cor,
            contexto=contexto,
            dias_decorridos=dias,
            cnpj_emitente=cnpj_emit or "",
            cnpj_destinatario=cnpj_dest or "",
        ))

    return pendencias


def _classificar_pendencia(tipo, status, etiqueta, uf_orig, uf_dest, manif, dias, status_manual):
    """Determina badge, cor e contexto."""

    # S/Pedido sempre mostra como "Aguardando pedido"
    if status_manual == "s_pedido":
        uf_info = f"{uf_orig} > {uf_dest}" if uf_orig and uf_dest else tipo
        return (
            "Aguardando pedido",
            "#F0AD4E",
            f"{uf_info} . {dias} dias . Pedido nao localizado",
        )

    # NFS-e atrasada (R1)
    if tipo == "NFS-e" and status == "atrasada":
        return (
            "Atrasada",
            "#DC3545",
            f"NFS-e . {dias} dias . R1 > 48h sem tratamento",
        )

    # NF-e atrasada
    if tipo == "NF-e" and status == "atrasada":
        if uf_orig and uf_dest and uf_orig.strip().upper() == uf_dest.strip().upper():
            return (
                "Atrasada",
                "#DC3545",
                f"{uf_orig} > {uf_dest} . {dias} dias . R2 > 7d sem manifestacao",
            )
        elif uf_orig and uf_dest:
            return (
                "Em transito",
                "#E67E22",
                f"{uf_orig} > {uf_dest} . {dias} dias . R3 > 15d sem manifestacao",
            )
        else:
            return ("Atrasada", "#DC3545", f"{dias} dias . Sem manifestacao")

    return ("Pendente", "#6C757D", f"{tipo} . {dias} dias")
