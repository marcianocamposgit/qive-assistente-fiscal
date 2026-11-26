# Qive Assistente Fiscal

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/SQLite-Local-003B57?logo=sqlite&logoColor=white" />
  <img src="https://img.shields.io/badge/CustomTkinter-Desktop_UI-1A1A2E" />
  <img src="https://img.shields.io/badge/Status-Em_Produ%C3%A7%C3%A3o-green" />
</p>

Aplicacao desktop para **gestao de recebimento fiscal**, desenvolvida para automatizar o controle de notas fiscais (NF-e e NFS-e), eliminando planilhas manuais e dando visibilidade em tempo real sobre prazos, atrasos e prestadores criticos.

---

## O Problema

O setor fiscal recebia diariamente dezenas de notas fiscais via sistema Qive, mas nao tinha:

- **Alertas automaticos** sobre notas prestes a vencer o prazo de manifestacao/lancamento
- **Visibilidade para gestao** sobre o volume de pendencias e quem eram os prestadores mais criticos
- **Controle de SLA** para saber se as notas estavam sendo tratadas dentro do prazo
- **Historico de acoes** — tudo se perdia em planilhas manuais refeitas a cada exportacao

## A Solucao

Um sistema desktop que roda 100% local (sem servidor, sem internet apos importacao), onde o usuario importa os exports do Qive e tem na tela:

- **Dashboard operacional** com 4 KPIs em tempo real, lista de pendencias prioritarias com badges de status e seletor de acao por nota
- **Motor de regras de alerta** que identifica automaticamente notas atrasadas baseado em regras fiscais configuraveis
- **Controle de SLA** com barra de progresso, ranking de prestadores com maior atraso e relatorio completo exportavel em Excel
- **Merge incremental inteligente** que preserva as marcacoes do usuario (Lancada, S/Pedido, Rejeitada) mesmo quando novos dados sao importados

---

## Screenshots

### Dashboard Principal

```
+---------------------------------------------------------------+
|  Painel de Recebimento Fiscal          [Importar] [Exportar]  |
+---------------------------------------------------------------+
| Documentos: 314 | Lancados: 30 | Aguard: 243 | Pend: 41       |
+---------------------------------------------------------------+
|  Controle de SLA                           4 tratadas         |
|  [========================================] Barra progresso   |
|  No prazo: 0 (0.0%)              Fora: 4 (100.0%)             |
|  Top prestadores com maior atraso:                            |
|  EMUTUA TECNOLOGIA.. | 2 fora | 17.8d | R$ 56.323 | 1L, 1R    |
|  GRUPO MULTILASER    | 2 fora | 2.4d  | R$ 270.046 | 2L       |
+---------------------------------------------------------------+
|  Pendencias prioritarias                   41 itens           |
|  [Atrasada]  NFS-e 19420 - SAMEL...        R$ 46.295,04       |
|  [Atrasada]  NFS-e 690 - SIGNIFYD...       R$ 42.408,14       |
+---------------------------------------------------------------+
```

### Relatorio Excel - Aba SLA

```
Resumo de SLA  |  4 tratadas  |  0% no prazo  |  100% fora
+----------------------------------------------------------------+
| Ranking por Prestador (maior gargalo primeiro)                 |
| EMUTUA TECNOLOGIA | 2 trat | 0 OK | 2 fora | 17.8d | R$ 56k    |
| GRUPO MULTILASER  | 2 trat | 0 OK | 2 fora | 2.4d  | R$ 270k   |
+----------------------------------------------------------------+
| Detalhe por Nota                                               |
| Doc 911 | NFS-e | EMUTUA... | R1(48h) | Atrasado +17.7d        |
+----------------------------------------------------------------+
```

---

## Regras de Alerta

| Regra | Documento | Condicao | Prazo |
| :---- | :-------- | :------- | :---- |
| **R1** | NFS-e | Sem tratamento (etiqueta vazia ou S-Pedido) | 48 horas |
| **R2** | NF-e intraestadual | Sem manifestacao, UF Origem = UF Destino | 7 dias |
| **R3** | NF-e interestadual | Sem manifestacao, UF Origem != UF Destino | 15 dias |

Regras configuraveis via `config/rules.yaml` sem alterar codigo.

---

## Gestao de Status (Fluxo de Trabalho)

| Status | Comportamento |
| :----- | :------------ |
| *(vazio)* | Sujeita as regras de alerta normalmente |
| **Lancada** | Sai das pendencias, entra em "Lancados/tratados", grava timestamp para SLA |
| **S/Pedido** | Permanece nas pendencias com badge "Aguardando pedido" |
| **Rejeitada** | Sai das pendencias, fica no historico, grava timestamp para SLA |

O merge incremental **nunca** sobrescreve status definido pelo usuario.

---

## Arquitetura

```
qive-assistente-fiscal/
├── config/
│   └── rules.yaml                 # Parametros das regras (48h, 7d, 15d)
├── data/
│   ├── incoming/                  # Exports brutos do Qive
│   ├── outgoing/                  # Planilhas geradas (Excel)
│   └── storage/                   # Banco SQLite local
├── src/fiscal_app/
│   ├── domain/                    # Regras puras de negocio
│   │   ├── models.py              # Entidades (NotaFiscal, ChaveMerge)
│   │   ├── normalizers.py         # CNPJ, datas, moeda BR
│   │   └── alert_rules.py         # R1, R2, R3
│   ├── ingestion/                 # Leitura de Excel do Qive
│   │   ├── nfe_reader.py          # Parser NF-e (32 colunas)
│   │   └── nfse_reader.py         # Parser NFS-e (29 colunas)
│   ├── storage/                   # Persistencia
│   │   ├── database.py            # SQLite + migracao automatica
│   │   └── repository.py          # Merge incremental (upsert)
│   ├── services/                  # Logica de negocio
│   │   ├── dashboard_service.py   # KPIs e pendencias
│   │   └── sla_service.py         # Calculo SLA + ranking prestador
│   ├── exporter/                  # Saida
│   │   ├── layout_builder.py      # Montagem das 11 colunas
│   │   └── excel_exporter.py      # Excel com 2 abas (Painel + SLA)
│   ├── ui/                        # Interface desktop
│   │   └── main_window.py         # Dashboard CustomTkinter
│   ├── config.py                  # Carregamento de configuracao
│   └── main.py                    # Entry point (GUI + CLI)
└── tests/                         # 21 testes automatizados
    ├── test_alert_rules.py        # R1, R2, R3
    ├── test_normalizers.py        # CNPJ, datas, etiquetas
    └── test_merge_repository.py   # Merge incremental (CA1)
```

### Decisoes de Arquitetura

- **Domain-driven**: regras de negocio isoladas em `domain/`, sem dependencia de UI ou banco
- **Merge incremental**: chave composta `Numero + CNPJ Emitente + CNPJ Destinatario` com CNPJ normalizado
- **Migracao automatica**: `ALTER TABLE` seguro na inicializacao para bancos de versoes anteriores
- **Thread-safe**: SQLite com `check_same_thread=False` para nao travar a UI durante importacao
- **Config externalizada**: regras de prazo em YAML, alteraveis sem recompilar

---

## Stack

| Camada | Tecnologia |
| :----- | :--------- |
| Linguagem | Python 3.12 |
| UI Desktop | CustomTkinter |
| Banco de dados | SQLite (WAL mode) |
| Leitura Excel | pandas + openpyxl |
| Escrita Excel | openpyxl (formatacao, cores, impressao) |
| Configuracao | PyYAML |
| Testes | pytest |
| Build | PyInstaller (executavel standalone) |

---

## Como Rodar

### Desenvolvimento

```bash
git clone https://github.com/marcianocamposgit/qive-assistente-fiscal.git
cd qive-assistente-fiscal

python -m venv venv
.\venv\Scripts\Activate.ps1    # Windows
pip install -e ".[dev]"

pytest tests/ -v               # 21 testes
python -m fiscal_app.main      # Abre o dashboard
python -m fiscal_app.main --cli  # Modo terminal
```

### Build do Executavel

```bash
pip install pyinstaller

pyinstaller --noconfirm --windowed --name "QiveFiscal" \
    --add-data "config;config" \
    --hidden-import customtkinter \
    --collect-all customtkinter \
    src/fiscal_app/main.py
```

O executavel fica em `dist/QiveFiscal/QiveFiscal.exe` — duplo clique, sem dependencias.

---

## Fluxo de Uso

```
1. Exportar relatorios do Qive (NF-e e NFS-e em .xlsx)
2. Abrir QiveFiscal.exe
3. Clicar "Importar Qive" e selecionar os arquivos
4. Sistema processa: leitura -> merge -> alertas -> Excel
5. Dashboard mostra KPIs, pendencias e SLA em tempo real
6. Tratar notas pelo seletor de status (Lancada/S-Pedido/Rejeitada)
7. Exportar Excel com 2 abas: Painel Fiscal + Relatorio SLA
```

---

## Resultados

- **314+ notas** processadas por ciclo de importacao
- **3 regras de alerta** aplicadas automaticamente
- **Tempo de setup do usuario**: < 1 minuto (duplo clique)
- **Zero servidor**, zero internet, zero instalacao complexa
- De **~45min/dia** em planilhas manuais para **< 5min** no dashboard

---

## Backlog

| US | Descricao | Status |
| :- | :-------- | :----- |
| US-001 | Pipeline de importacao, merge e alertas | Entregue |
| US-002 | Dashboard desktop com KPIs e pendencias | Entregue |
| US-004 | Gestao de status com Qive como alimentador | Entregue |
| US-005 | Controle de SLA e ranking por prestador | Entregue |
| US-003 | Automatizacao de etiquetas | Backlog |

---

## Licenca

MIT License — projeto de portfolio, livre para estudo e reutilizacao.

Desenvolvido como solucao real para o setor fiscal de uma empresa, adaptavel a qualquer operacao que precise controlar recebimento de documentos fiscais com prazos e SLA.

---

<p align="center">
  Desenvolvido por <a href="https://github.com/marcianocamposgit">Marciano Ferreira Campos</a>
</p>
