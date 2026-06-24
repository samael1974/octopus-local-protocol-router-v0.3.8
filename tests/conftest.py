"""Fixture comuni per i test.

Tutti i test usano un DB SQLite temporaneo per non sporcare quello reale.
La knowledge viene caricata una sola volta per sessione (scope='session').
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Inserisce la root del progetto nel PYTHONPATH per gli import diretti
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session", autouse=True)
def _temp_db(tmp_path_factory):
    """Sostituisce il database file con uno temporaneo per la durata dei test."""
    tmp = tmp_path_factory.mktemp("octopus_test")
    db_file = tmp / "test_octopus.db"
    # Patcha l'override modificando le settings caricate in memoria
    import utils
    real_load = utils.load_app_settings

    def patched():
        cfg = real_load()
        cfg.setdefault("paths", {})["database_file"] = str(db_file)
        cfg["paths"]["exports_dir"] = str(tmp / "exports")
        cfg["paths"]["uploads_dir"] = str(tmp / "uploads")
        cfg["paths"]["log_file"] = str(tmp / "octopus.log")
        return cfg

    utils.load_app_settings = patched  # type: ignore[assignment]

    # Carica knowledge nel DB temporaneo
    from knowledge_loader import load_knowledge_into_db
    load_knowledge_into_db(reset=True)
    yield
    utils.load_app_settings = real_load  # ripristina


@pytest.fixture
def conn():
    from database import connect
    with connect() as c:
        yield c
