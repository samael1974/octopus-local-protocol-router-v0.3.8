"""Parsing email: file .eml + testo incollato manualmente.

Restituisce sempre un dict con campi: msg_id, from, to, subject, date,
body_plain, attachments (lista nomi), attachments_count.
"""

from __future__ import annotations

import email
import re
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any

from utils import get_logger

LOG = get_logger()


def extract_eml(path: str | Path) -> dict[str, Any]:
    """Parsa un file .eml su disco."""
    p = Path(path)
    with p.open("rb") as f:
        msg = BytesParser(policy=policy.default).parse(f)
    return _msg_to_dict(msg)


def parse_eml_bytes(data: bytes) -> dict[str, Any]:
    """Parsa un .eml passato come bytes (upload Streamlit)."""
    msg = BytesParser(policy=policy.default).parsebytes(data)
    return _msg_to_dict(msg)


def _msg_to_dict(msg: email.message.EmailMessage) -> dict[str, Any]:
    body = ""
    attachments: list[str] = []

    if msg.is_multipart():
        # corpo: prima il text/plain, poi se vuoto il text/html ripulito
        plain_chunks = []
        html_chunks = []
        for part in msg.walk():
            disp = (part.get_content_disposition() or "").lower()
            ctype = part.get_content_type()
            if disp == "attachment":
                attachments.append(part.get_filename() or "(allegato senza nome)")
                continue
            if ctype == "text/plain":
                try:
                    plain_chunks.append(part.get_content())
                except Exception:
                    pass
            elif ctype == "text/html":
                try:
                    html_chunks.append(part.get_content())
                except Exception:
                    pass
        body = "\n".join(plain_chunks).strip()
        if not body and html_chunks:
            body = _html_to_text("\n".join(html_chunks))
    else:
        try:
            body = (msg.get_content() or "").strip()
        except Exception:
            body = msg.get_payload(decode=True) or ""
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="replace")
        # Fix: se single-part HTML, strippa i tag
        if msg.get_content_type() == "text/html":
            body = _html_to_text(body)

    return {
        "msg_id": str(msg.get("Message-ID") or "").strip(),
        "from_addr": str(msg.get("From") or "").strip(),
        "to_addrs": str(msg.get("To") or "").strip(),
        "subject": str(msg.get("Subject") or "").strip(),
        "date": str(msg.get("Date") or "").strip(),
        "body_plain": body,
        "attachments": attachments,
        "attachments_count": len(attachments),
    }


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
import html as _html_lib


def _html_to_text(html: str) -> str:
    """Strip HTML con decodifica entità (no BeautifulSoup per evitare dipendenza)."""
    # Prima decodifica entità (&amp; -> &, &lt; -> <, &#160; -> spazio, ecc.)
    txt = _html_lib.unescape(html or "")
    # Poi rimuovi i tag
    txt = _HTML_TAG_RE.sub(" ", txt)
    return _WS_RE.sub(" ", txt).strip()


def parse_pasted_email(text: str) -> dict[str, Any]:
    """Tenta di interpretare un testo "incollato" estraendo header tipici.

    Riconosce le forme italiane piu' comuni: 'Da:', 'A:', 'Oggetto:', 'Data:'.
    Se non trova nulla, ritorna il testo come body.
    """
    if not text:
        return _empty_email()

    def grab(pattern: str) -> str:
        m = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        return (m.group(1).strip() if m else "")

    da = grab(r"^\s*(?:Da|From)\s*:\s*(.+)$")
    a = grab(r"^\s*(?:A|To)\s*:\s*(.+)$")
    oggetto = grab(r"^\s*(?:Oggetto|Subject)\s*:\s*(.+)$")
    # Robustezza: testo incollato su riga unica (oggetto + corpo senza a capo)
    # non deve diventare un "oggetto" lunghissimo. Se >120 char, tieni solo la
    # prima frase (taglio a fine-frase: punto/; seguito da maiuscola).
    if oggetto and len(oggetto) > 120:
        oggetto = re.split(r"(?<=\w[.;])\s+(?=[A-ZÀ-Ù])", oggetto, maxsplit=1)[0].strip()
        if len(oggetto) > 200:
            oggetto = oggetto[:200].rstrip() + "…"
    data = grab(r"^\s*(?:Data|Date|Inviato|Sent)\s*:\s*(.+)$")

    # rimuove le righe header riconosciute dal body
    body = text
    for pat in (r"^\s*(?:Da|From)\s*:.+$",
                r"^\s*(?:A|To)\s*:.+$",
                r"^\s*(?:Cc|Ccn|Bcc)\s*:.+$",
                r"^\s*(?:Oggetto|Subject)\s*:.+$",
                r"^\s*(?:Data|Date|Inviato|Sent)\s*:.+$"):
        body = re.sub(pat, "", body, flags=re.IGNORECASE | re.MULTILINE)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    return {
        "msg_id": "",
        "from_addr": da,
        "to_addrs": a,
        "subject": oggetto,
        "date": data,
        "body_plain": body,
        "attachments": [],
        "attachments_count": 0,
    }


def _empty_email() -> dict[str, Any]:
    return {"msg_id": "", "from_addr": "", "to_addrs": "", "subject": "",
            "date": "", "body_plain": "", "attachments": [], "attachments_count": 0}
