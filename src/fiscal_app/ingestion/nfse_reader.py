"""Leitura do export NFS-e do Qive (29 colunas) e extracao dos campos necessarios."""

import pandas as pd
from pathlib import Path
from typing import List
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, ChaveMerge
from fiscal_app.domain.normalizers import normalizar_cnpj, normalizar_etiqueta, parse_data_emissao, parse_valor_br


def ler_nfse(caminho: Path) -> List[NotaFiscal]:
    """Le arquivo Excel de NFS-e e retorna lista de NotaFiscal."""
    df = pd.read_excel(caminho, engine="openpyxl")

    notas = []
    for idx, row in df.iterrows():
        try:
            chave = ChaveMerge(
                numero=str(row.get("N\u00famero", "")).strip(),
                cnpj_emitente=normalizar_cnpj(row.get("CPF/CNPJ - Prestador")),
                cnpj_destinatario=normalizar_cnpj(row.get("CPF/CNPJ - Tomador")),
            )
            nota = NotaFiscal(
                tipo=TipoDocumento.NFSE,
                chave=chave,
                emissao=parse_data_emissao(row.get("Data de Emiss\u00e3o")),
                valor=parse_valor_br(row.get("Valor Servi\u00e7os")),
                razao_social_emitente=str(row.get("Prestador - Nome/Raz\u00e3o Social", "")).strip(),
                etiqueta=normalizar_etiqueta(row.get("Etiquetas")),
                anotacao=_safe_str(row.get("Anota\u00e7\u00f5es")),
                manifestacao=None,
                uf_origem=None,
                uf_destino=None,
            )
            notas.append(nota)
        except Exception as e:
            print(f"[NFS-e Reader] Erro na linha {idx + 2}: {e}")
            continue

    print(f"[NFS-e Reader] {len(notas)} notas lidas de {caminho.name}")
    return notas


def _safe_str(valor) -> str:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    val = str(valor).strip()
    return val if val else None
