"""Testes do merge incremental - preservacao de Etiquetas e Anotacoes (CA1)."""

import sqlite3
from datetime import datetime, timedelta
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, ChaveMerge, StatusAlerta
from fiscal_app.storage.database import get_connection, criar_tabelas, reset_database
from fiscal_app.storage.repository import upsert_notas, listar_todas


def _get_test_conn() -> sqlite3.Connection:
    """Cria banco in-memory para testes."""
    conn = get_connection(":memory:")
    criar_tabelas(conn)
    return conn


def _nota(numero="123", cnpj_emit="11111111000100", cnpj_dest="22222222000100",
          tipo=TipoDocumento.NFE, valor=1000.0, etiqueta=None, anotacao=None,
          manifestacao=None, uf_origem="AM", uf_destino="AM"):
    return NotaFiscal(
        tipo=tipo,
        chave=ChaveMerge(numero, cnpj_emit, cnpj_dest),
        emissao=datetime.now(),
        valor=valor,
        razao_social_emitente="Empresa Teste LTDA",
        etiqueta=etiqueta,
        anotacao=anotacao,
        manifestacao=manifestacao,
        uf_origem=uf_origem,
        uf_destino=uf_destino,
    )


def test_inserir_nota_nova():
    conn = _get_test_conn()
    nota = _nota()
    stats = upsert_notas(conn, [nota])
    assert stats["inseridas"] == 1
    assert stats["atualizadas"] == 0

    notas = listar_todas(conn)
    assert len(notas) == 1
    assert notas[0].chave.numero == "123"
    assert notas[0].valor == 1000.0
    conn.close()


def test_reimportar_mesma_nota_sem_mudanca():
    conn = _get_test_conn()
    nota = _nota()
    upsert_notas(conn, [nota])
    stats = upsert_notas(conn, [nota])
    assert stats["inalteradas"] == 1
    assert stats["inseridas"] == 0

    notas = listar_todas(conn)
    assert len(notas) == 1
    conn.close()


def test_preservar_etiqueta_do_usuario():
    """CA1: Reimportar nota NAO sobrescreve Etiqueta preenchida pelo usuario."""
    conn = _get_test_conn()

    # Import inicial sem etiqueta
    nota_v1 = _nota(etiqueta=None)
    upsert_notas(conn, [nota_v1])

    # Simular usuario preenchendo etiqueta diretamente no banco
    conn.execute("""
        UPDATE notas_fiscais SET etiqueta = 'ja lancada'
        WHERE numero = '123'
    """)
    conn.commit()

    # Reimportar do Qive (sem etiqueta, como sempre vem)
    nota_v2 = _nota(etiqueta=None, valor=1500.0)
    stats = upsert_notas(conn, [nota_v2])
    assert stats["atualizadas"] == 1

    notas = listar_todas(conn)
    assert notas[0].etiqueta == "ja lancada"  # Preservada!
    assert notas[0].valor == 1500.0  # Valor atualizado do Qive
    conn.close()


def test_preservar_anotacao_do_usuario():
    """CA1: Reimportar nota NAO sobrescreve Anotacao preenchida pelo usuario."""
    conn = _get_test_conn()

    nota_v1 = _nota(anotacao=None)
    upsert_notas(conn, [nota_v1])

    # Simular usuario anotando
    conn.execute("""
        UPDATE notas_fiscais SET anotacao = 'Aguardando NF complementar'
        WHERE numero = '123'
    """)
    conn.commit()

    # Reimportar
    nota_v2 = _nota(anotacao=None, valor=2000.0)
    upsert_notas(conn, [nota_v2])

    notas = listar_todas(conn)
    assert notas[0].anotacao == "Aguardando NF complementar"
    assert notas[0].valor == 2000.0
    conn.close()


def test_atualizar_dados_qive_sem_tocar_usuario():
    """Valor e manifestacao atualizam, etiqueta e anotacao preservam."""
    conn = _get_test_conn()

    nota_v1 = _nota(valor=1000.0, manifestacao=None)
    upsert_notas(conn, [nota_v1])

    # Usuario preenche
    conn.execute("""
        UPDATE notas_fiscais
        SET etiqueta = 'S-Pedido', anotacao = 'Verificar com compras'
        WHERE numero = '123'
    """)
    conn.commit()

    # Qive atualiza: manifestacao apareceu e valor mudou
    nota_v2 = _nota(valor=1200.0, manifestacao="Ciente")
    upsert_notas(conn, [nota_v2])

    notas = listar_todas(conn)
    assert notas[0].valor == 1200.0
    assert notas[0].manifestacao == "Ciente"
    assert notas[0].etiqueta == "S-Pedido"
    assert notas[0].anotacao == "Verificar com compras"
    conn.close()


def test_multiplas_notas_chaves_diferentes():
    """Notas de emitentes diferentes nao colidem."""
    conn = _get_test_conn()
    nota_a = _nota(numero="100", cnpj_emit="11111111000100")
    nota_b = _nota(numero="100", cnpj_emit="33333333000100")

    stats = upsert_notas(conn, [nota_a, nota_b])
    assert stats["inseridas"] == 2

    notas = listar_todas(conn)
    assert len(notas) == 2
    conn.close()


def test_nota_com_etiqueta_vinda_do_qive_primeira_vez():
    """Se o Qive ja traz etiqueta na primeira importacao, grava normalmente."""
    conn = _get_test_conn()
    nota = _nota(etiqueta="S-Pedido")
    upsert_notas(conn, [nota])

    notas = listar_todas(conn)
    assert notas[0].etiqueta == "S-Pedido"
    conn.close()
