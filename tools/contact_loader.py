"""Load HR contacts from a CSV (pandas) or a PDF table (pdfplumber)."""
import logging
from pathlib import Path

log = logging.getLogger(__name__)
COLS = ["name", "email", "company", "designation"]


def load_contacts(path) -> list:
    path = Path(path)
    if not path.exists():
        log.warning("Contact file not found: %s", path)
        return []
    if path.suffix.lower() == ".pdf":
        import pdfplumber
        rows = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables():
                    for r in table:
                        r = [(c or "").strip() for c in r]
                        email = next((c for c in r if "@" in c), "")
                        if email:
                            rows.append({"name": r[0], "email": email, "company": r[2] if len(r) > 2 else "",
                                         "designation": r[3] if len(r) > 3 else ""})
        return rows
    import pandas as pd
    df = pd.read_csv(path).fillna("")
    df.columns = [c.strip().lower() for c in df.columns]
    if "email" not in df.columns:
        raise ValueError("Contact CSV must have an 'email' column")
    for c in COLS:
        if c not in df.columns:
            df[c] = ""
    return df[COLS].to_dict("records")
