"""Carregamento de configuracoes e caminhos locais.

Funciona tanto em modo desenvolvimento quanto empacotado com PyInstaller.
"""

import sys
from pathlib import Path
import yaml


def _get_base_dir() -> Path:
    """Retorna o diretorio raiz do projeto.
    - PyInstaller: diretorio onde esta o .exe
    - Desenvolvimento: raiz do projeto (2 niveis acima de src/fiscal_app/)
    """
    if getattr(sys, "frozen", False):
        # Rodando como .exe empacotado
        return Path(sys.executable).parent
    else:
        # Rodando em desenvolvimento
        return Path(__file__).resolve().parents[2]


def _get_bundle_dir() -> Path:
    """Retorna o diretorio de recursos empacotados (config, etc).
    - PyInstaller: sys._MEIPASS (temp onde extrai os --add-data)
    - Desenvolvimento: raiz do projeto
    """
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    else:
        return Path(__file__).resolve().parents[2]


# Caminhos publicos
BASE_DIR = _get_base_dir()
BUNDLE_DIR = _get_bundle_dir()
CONFIG_PATH = BUNDLE_DIR / "config" / "rules.yaml"


def load_config(path: Path = None) -> dict:
    """Carrega rules.yaml e retorna dict de configuracao."""
    if path is None:
        path = CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
