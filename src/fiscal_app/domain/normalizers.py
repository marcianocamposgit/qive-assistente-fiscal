import re
from datetime import datetime
from typing import Optional

def normalizar_cnpj(cnpj: Optional[str]) -> str:
    if not cnpj:
        return ""
    return re.sub(r"\D", "", str(cnpj))

def normalizar_etiqueta(etiqueta: Optional[str]) -> Optional[str]:
    if not etiqueta:
        return None
    val = str(etiqueta).strip()
    return val if val else None

def parse_data_emissao(valor) -> Optional[datetime]:
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, str):
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(valor.strip(), fmt)
            except ValueError:
                continue
    return None


def parse_valor_br(valor) -> float:
    """Converte valor monetario brasileiro para float.
    Aceita: 'R$ 1.850,39', '1.850,39', 1850.39, '1850.39'
    """
    if isinstance(valor, (int, float)):
        return float(valor)
    if valor is None:
        return 0.0
    s = str(valor).strip()
    if not s:
        return 0.0
    # Remove 'R$' e espacos
    s = s.replace("R$", "").strip()
    # Formato BR: 1.234,56 -> remove pontos de milhar, troca virgula por ponto
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0
