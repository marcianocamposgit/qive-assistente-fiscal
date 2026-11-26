"""
Merge incremental por Numero + CNPJ Emitente + CNPJ Destinatario.
Preserva Etiquetas, Anotacoes, status_manual e tratada_em do usuario.
"""

import sqlite3
from datetime import datetime
from typing import List, Optional
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, ChaveMerge, StatusAlerta


def upsert_notas(conn: sqlite3.Connection, notas: List[NotaFiscal]) -> dict:
    stats = {"inseridas": 0, "atualizadas": 0, "inalteradas": 0}
    cursor = conn.cursor()

    for nota in notas:
        existente = _buscar_por_chave(cursor, nota.chave)
        if existente is None:
            _inserir(cursor, nota)
            stats["inseridas"] += 1
        else:
            mudou = _atualizar(cursor, nota, existente)
            if mudou:
                stats["atualizadas"] += 1
            else:
                stats["inalteradas"] += 1

    conn.commit()
    return stats


def listar_todas(conn: sqlite3.Connection) -> List[NotaFiscal]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT numero, cnpj_emitente, cnpj_destinatario, tipo,
               emissao, valor, razao_social_emitente, manifestacao,
               uf_origem, uf_destino, etiqueta, anotacao,
               status_alerta, status_manual, tratada_em
        FROM notas_fiscais
        ORDER BY status_alerta ASC, emissao DESC, valor DESC
    """)

    notas = []
    for row in cursor.fetchall():
        nota = NotaFiscal(
            tipo=TipoDocumento(row[3]),
            chave=ChaveMerge(numero=row[0], cnpj_emitente=row[1], cnpj_destinatario=row[2]),
            emissao=datetime.fromisoformat(row[4]) if row[4] else None,
            valor=row[5] or 0.0,
            razao_social_emitente=row[6] or "",
            manifestacao=row[7],
            uf_origem=row[8],
            uf_destino=row[9],
            etiqueta=row[10],
            anotacao=row[11],
            status_alerta=StatusAlerta(row[12]) if row[12] else StatusAlerta.NORMAL,
            status_manual=row[13] or "",
            tratada_em=datetime.fromisoformat(row[14]) if row[14] else None,
        )
        notas.append(nota)

    return notas


def atualizar_status_alerta(conn: sqlite3.Connection, nota: NotaFiscal) -> None:
    conn.execute("""
        UPDATE notas_fiscais
        SET status_alerta = ?, updated_at = datetime('now', 'localtime')
        WHERE numero = ? AND cnpj_emitente = ? AND cnpj_destinatario = ?
    """, (
        nota.status_alerta.value,
        nota.chave.numero, nota.chave.cnpj_emitente, nota.chave.cnpj_destinatario,
    ))
    conn.commit()


def atualizar_status_manual(conn: sqlite3.Connection, chave: ChaveMerge, status: str) -> None:
    """
    Atualiza status_manual e gerencia tratada_em:
    - Lancada/Rejeitada: grava tratada_em com timestamp atual
    - Vazio/S_Pedido: limpa tratada_em (Decisao 2 - reversao)
    """
    agora = datetime.now().isoformat()

    if status in ("lancada", "rejeitada"):
        # Gravar tratada_em somente se ainda nao tem (primeira conclusao)
        # Se ja tem tratada_em, sobrescreve com novo timestamp (re-conclusao)
        conn.execute("""
            UPDATE notas_fiscais
            SET status_manual = ?,
                tratada_em = ?,
                updated_at = datetime('now', 'localtime')
            WHERE numero = ? AND cnpj_emitente = ? AND cnpj_destinatario = ?
        """, (status, agora, chave.numero, chave.cnpj_emitente, chave.cnpj_destinatario))
    else:
        # Vazio ou S/Pedido: limpa tratada_em (Decisao 2)
        conn.execute("""
            UPDATE notas_fiscais
            SET status_manual = ?,
                tratada_em = NULL,
                updated_at = datetime('now', 'localtime')
            WHERE numero = ? AND cnpj_emitente = ? AND cnpj_destinatario = ?
        """, (status, chave.numero, chave.cnpj_emitente, chave.cnpj_destinatario))

    conn.commit()


# --- Funcoes internas ---

def _buscar_por_chave(cursor: sqlite3.Cursor, chave: ChaveMerge) -> Optional[dict]:
    cursor.execute("""
        SELECT numero, cnpj_emitente, cnpj_destinatario, tipo,
               emissao, valor, razao_social_emitente, manifestacao,
               uf_origem, uf_destino, etiqueta, anotacao,
               status_alerta, status_manual, tratada_em
        FROM notas_fiscais
        WHERE numero = ? AND cnpj_emitente = ? AND cnpj_destinatario = ?
    """, chave.as_tuple())

    row = cursor.fetchone()
    if row is None:
        return None

    return {
        "numero": row[0], "cnpj_emitente": row[1], "cnpj_destinatario": row[2],
        "tipo": row[3], "emissao": row[4], "valor": row[5],
        "razao_social_emitente": row[6], "manifestacao": row[7],
        "uf_origem": row[8], "uf_destino": row[9],
        "etiqueta": row[10], "anotacao": row[11],
        "status_alerta": row[12], "status_manual": row[13],
        "tratada_em": row[14],
    }


def _inserir(cursor: sqlite3.Cursor, nota: NotaFiscal) -> None:
    cursor.execute("""
        INSERT INTO notas_fiscais
            (numero, cnpj_emitente, cnpj_destinatario, tipo,
             emissao, valor, razao_social_emitente, manifestacao,
             uf_origem, uf_destino, etiqueta, anotacao,
             status_alerta, status_manual, tratada_em)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        nota.chave.numero, nota.chave.cnpj_emitente, nota.chave.cnpj_destinatario,
        nota.tipo.value,
        nota.emissao.isoformat() if nota.emissao else None,
        nota.valor, nota.razao_social_emitente, nota.manifestacao,
        nota.uf_origem, nota.uf_destino, nota.etiqueta, nota.anotacao,
        nota.status_alerta.value, "", None,
    ))


def _atualizar(cursor: sqlite3.Cursor, nota: NotaFiscal, existente: dict) -> bool:
    etiqueta_final = existente["etiqueta"]
    if not etiqueta_final or not etiqueta_final.strip():
        etiqueta_final = nota.etiqueta

    anotacao_final = existente["anotacao"]
    if not anotacao_final or not anotacao_final.strip():
        anotacao_final = nota.anotacao

    # status_manual e tratada_em NUNCA mudam no merge
    emissao_str = nota.emissao.isoformat() if nota.emissao else None
    if (existente["emissao"] == emissao_str
            and existente["valor"] == nota.valor
            and existente["razao_social_emitente"] == nota.razao_social_emitente
            and existente["manifestacao"] == nota.manifestacao
            and existente["uf_origem"] == nota.uf_origem
            and existente["uf_destino"] == nota.uf_destino
            and existente["etiqueta"] == etiqueta_final
            and existente["anotacao"] == anotacao_final):
        return False

    cursor.execute("""
        UPDATE notas_fiscais
        SET emissao = ?, valor = ?, razao_social_emitente = ?,
            manifestacao = ?, uf_origem = ?, uf_destino = ?,
            etiqueta = ?, anotacao = ?,
            updated_at = datetime('now', 'localtime')
        WHERE numero = ? AND cnpj_emitente = ? AND cnpj_destinatario = ?
    """, (
        emissao_str, nota.valor, nota.razao_social_emitente,
        nota.manifestacao, nota.uf_origem, nota.uf_destino,
        etiqueta_final, anotacao_final,
        nota.chave.numero, nota.chave.cnpj_emitente, nota.chave.cnpj_destinatario,
    ))
    return True
