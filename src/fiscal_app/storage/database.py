"""Conexao, criacao e migracao de tabelas SQLite."""

import sqlite3
from pathlib import Path


def get_connection(db_path) -> sqlite3.Connection:
    """Retorna conexao SQLite. Cria arquivo se nao existir."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def criar_tabelas(conn: sqlite3.Connection) -> None:
    """Cria tabelas se nao existirem e aplica migracoes."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS notas_fiscais (
            numero             TEXT    NOT NULL,
            cnpj_emitente      TEXT    NOT NULL,
            cnpj_destinatario  TEXT    NOT NULL,
            tipo               TEXT    NOT NULL CHECK(tipo IN ('NF-e', 'NFS-e')),
            emissao            TEXT,
            valor              REAL    DEFAULT 0,
            razao_social_emitente TEXT,
            manifestacao       TEXT,
            uf_origem          TEXT,
            uf_destino         TEXT,
            etiqueta           TEXT,
            anotacao           TEXT,
            status_manual      TEXT    DEFAULT ''
                               CHECK(status_manual IN ('', 'lancada', 's_pedido', 'rejeitada')),
            status_alerta      TEXT    DEFAULT 'normal'
                               CHECK(status_alerta IN ('normal', 'atencao', 'atrasada')),
            tratada_em         TEXT,
            created_at         TEXT    DEFAULT (datetime('now', 'localtime')),
            updated_at         TEXT    DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (numero, cnpj_emitente, cnpj_destinatario)
        );

        CREATE INDEX IF NOT EXISTS idx_alerta_pendente
            ON notas_fiscais (status_alerta, emissao, valor);
        CREATE INDEX IF NOT EXISTS idx_tipo
            ON notas_fiscais (tipo);
        CREATE INDEX IF NOT EXISTS idx_status_manual
            ON notas_fiscais (status_manual);
    """)
    conn.commit()
    _migrar_banco(conn)


def _migrar_banco(conn: sqlite3.Connection) -> None:
    """Adiciona colunas novas em bancos de versoes anteriores."""
    colunas = _get_colunas(conn, "notas_fiscais")
    migracoes = [
        ("status_manual", "TEXT DEFAULT ''"),
        ("tratada_em", "TEXT"),
    ]
    for col_nome, col_def in migracoes:
        if col_nome not in colunas:
            conn.execute(f"ALTER TABLE notas_fiscais ADD COLUMN {col_nome} {col_def}")
            print(f"[DB Migracao] Coluna '{col_nome}' adicionada.")
    conn.commit()


def _get_colunas(conn: sqlite3.Connection, tabela: str) -> set:
    cursor = conn.execute(f"PRAGMA table_info({tabela})")
    return {row[1] for row in cursor.fetchall()}


def reset_database(conn: sqlite3.Connection) -> None:
    conn.executescript("DROP TABLE IF EXISTS notas_fiscais;")
    criar_tabelas(conn)
