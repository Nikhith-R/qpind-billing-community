"""Use a separate data directory: never open Billing Ultimate records automatically."""
import os
from pathlib import Path

def data_root():
    base = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
    root = base / "QPIND" / "BillingCommunity"
    root.mkdir(parents=True, exist_ok=True)
    return root
