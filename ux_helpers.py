"""Helper UI condivisi tra le schermate Streamlit.

Lo scopo e' tenere app.py snella: rendering di badge, evidenziazione keyword,
componenti riusabili per la motivazione e i dettagli.
"""

from __future__ import annotations

import html
import re
from typing import Iterable

# Mappa priorita -> (badge emoji, colore HEX) usata in tutta la UI
PRIORITA_STYLE: dict[str, tuple[str, str]] = {
    "Alta":  ("🔴", "#d32f2f"),
    "Media": ("🟡", "#f9a825"),
    "Bassa": ("🟢", "#2e7d32"),
}


def badge_priorita(priorita: str) -> str:
    """Restituisce un HTML inline per il badge priorita."""
    emoji, color = PRIORITA_STYLE.get(priorita, ("⚪", "#777"))
    safe = html.escape(priorita or "—")
    return (
        f'<span style="background:{color};color:white;padding:2px 10px;'
        f'border-radius:12px;font-weight:600;font-size:0.9rem;">'
        f'{emoji} {safe}</span>'
    )


def badge_score(score: int) -> str:
    """Badge colorato per lo score 0-100."""
    if score >= 75:
        color, label = "#2e7d32", "Alto"
    elif score >= 50:
        color, label = "#f9a825", "Medio"
    elif score >= 30:
        color, label = "#ef6c00", "Basso"
    else:
        color, label = "#b71c1c", "Molto basso"
    return (
        f'<span style="background:{color};color:white;padding:2px 10px;'
        f'border-radius:12px;font-weight:600;font-size:0.9rem;">'
        f'Score {score} ({label})</span>'
    )


def highlight_keywords(text: str, keywords: Iterable[str], *, max_chars: int | None = None) -> str:
    """Restituisce HTML con keyword evidenziate. Non case-sensitive.

    Le occorrenze multiple vengono evidenziate. Per testi lunghi, max_chars
    tronca alla lunghezza desiderata.
    """
    if not text:
        return ""
    snippet = text if max_chars is None else text[:max_chars]
    safe = html.escape(snippet)
    # ordina dalla piu' lunga per evitare match parziali sovrapposti
    kws = sorted({k for k in keywords if k and len(k) >= 3}, key=len, reverse=True)
    for k in kws:
        pattern = re.compile(re.escape(html.escape(k)), flags=re.IGNORECASE)
        safe = pattern.sub(
            lambda m: f'<mark style="background:#fff59d;padding:0 2px;border-radius:3px;">{m.group(0)}</mark>',
            safe,
        )
    suffix = " […]" if max_chars is not None and len(text) > max_chars else ""
    return f'<div style="white-space:pre-wrap;font-family:inherit;line-height:1.5;">{safe}{suffix}</div>'


def card_html(title: str, body_html: str, color: str = "#1976d2") -> str:
    """Card visiva con bordo colorato a sinistra. Utile per il risultato principale."""
    safe_title = html.escape(title)
    return (
        f'<div style="border-left:5px solid {color};background:#fafafa;'
        f'padding:14px 18px;border-radius:6px;margin:8px 0;">'
        f'<div style="font-weight:700;color:{color};margin-bottom:6px;'
        f'font-size:1.1rem;">{safe_title}</div>'
        f'<div>{body_html}</div></div>'
    )


def format_fonti(fonti: list[str]) -> str:
    """Lista di fonti dell'Atto in HTML compatto."""
    if not fonti:
        return "<em>Nessuna fonte registrata.</em>"
    items = "".join(f"<li>{html.escape(f)}</li>" for f in fonti)
    return f'<ul style="margin:0;padding-left:18px;">{items}</ul>'


def progress_dot(active_step: int, total_steps: int) -> str:
    """Indicatore di progresso a pallini per la pipeline (1..N)."""
    dots = []
    for i in range(1, total_steps + 1):
        if i < active_step:
            dots.append('<span style="color:#2e7d32;">●</span>')
        elif i == active_step:
            dots.append('<span style="color:#1976d2;font-size:1.2em;">●</span>')
        else:
            dots.append('<span style="color:#ccc;">○</span>')
    return " ".join(dots)
