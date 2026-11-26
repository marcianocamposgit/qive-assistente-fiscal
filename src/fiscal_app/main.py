"""
Ponto de entrada - US-001 (CLI) + US-002 (GUI).
python -m fiscal_app.main          -> Dashboard desktop
python -m fiscal_app.main --cli    -> Pipeline sem interface
"""

import sys
from pathlib import Path
from datetime import datetime

from fiscal_app.config import load_config, BASE_DIR


def run_cli():
    from fiscal_app.ingestion.nfe_reader import ler_nfe
    from fiscal_app.ingestion.nfse_reader import ler_nfse
    from fiscal_app.storage.database import get_connection, criar_tabelas
    from fiscal_app.storage.repository import upsert_notas, listar_todas, atualizar_status_alerta
    from fiscal_app.domain.alert_rules import aplicar_alertas
    from fiscal_app.exporter.layout_builder import montar_dataframe
    from fiscal_app.exporter.excel_exporter import exportar_excel
    from fiscal_app.services.sla_service import calcular_sla_notas, calcular_resumo_sla, calcular_ranking_prestador

    config = load_config()
    print("=" * 60)
    print("  Qive Assistente Fiscal - US-001 (CLI)")
    print("=" * 60)
    print()

    incoming = BASE_DIR / config["caminhos"]["incoming"]
    outgoing = BASE_DIR / config["caminhos"]["outgoing"]
    db_path = BASE_DIR / config["caminhos"]["database"]

    conn = get_connection(db_path)
    criar_tabelas(conn)
    print(f"[DB] Conectado: {db_path}")

    arquivos_nfe = list(incoming.glob("NF-e*.xlsx"))
    arquivos_nfse = list(incoming.glob("NFS-e*.xlsx"))

    if not arquivos_nfe and not arquivos_nfse:
        print(f"\n[!] Nenhum arquivo encontrado em {incoming}")
        conn.close()
        return 1

    todas_notas = []
    for arq in arquivos_nfe:
        print(f"\n[Leitura] NF-e: {arq.name}")
        todas_notas.extend(ler_nfe(arq))
    for arq in arquivos_nfse:
        print(f"\n[Leitura] NFS-e: {arq.name}")
        todas_notas.extend(ler_nfse(arq))

    print(f"\n[Leitura] Total: {len(todas_notas)} notas lidas")

    print("\n[Merge] Processando upsert...")
    stats = upsert_notas(conn, todas_notas)
    print(f"[Merge] Inseridas: {stats['inseridas']} | "
          f"Atualizadas: {stats['atualizadas']} | "
          f"Inalteradas: {stats['inalteradas']}")

    print("\n[Alertas] Aplicando regras R1/R2/R3...")
    agora = datetime.now()
    notas_db = listar_todas(conn)
    alertas_count = 0
    for nota in notas_db:
        aplicar_alertas(nota, agora, config)
        atualizar_status_alerta(conn, nota)
        if nota.status_alerta.value == "atrasada":
            alertas_count += 1
    print(f"[Alertas] {alertas_count} nota(s) com alerta de atraso")

    # SLA
    notas_final = listar_todas(conn)
    sla_notas = calcular_sla_notas(notas_final, config)
    sla_resumo = calcular_resumo_sla(sla_notas)
    print(f"\n[SLA] {sla_resumo.total_tratadas} tratadas | "
          f"{sla_resumo.pct_no_prazo}% no prazo | "
          f"{sla_resumo.pct_fora_prazo}% fora")

    df = montar_dataframe(notas_final)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho_saida = outgoing / f"painel_fiscal_{timestamp}.xlsx"
    ranking = calcular_ranking_prestador(sla_notas); exportar_excel(df, caminho_saida, sla_notas=sla_notas, sla_resumo=sla_resumo, ranking=ranking)

    conn.close()
    print()
    print("=" * 60)
    print(f"  Concluido! {len(notas_final)} notas | Alertas: {alertas_count}")
    print(f"  SLA: {sla_resumo.pct_no_prazo}% no prazo")
    print(f"  Arquivo: {caminho_saida}")
    print("=" * 60)
    return 0


def run_gui():
    from fiscal_app.ui.main_window import abrir_dashboard
    abrir_dashboard()


def main():
    if "--cli" in sys.argv:
        return run_cli()
    else:
        run_gui()
        return 0


if __name__ == "__main__":
    sys.exit(main())
