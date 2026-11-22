"""Generate install-specific secrets on first start, retained in a named volume."""

import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

folder = Path("/run/plant")
for name, factory in (
    ("postgres_password", lambda: secrets.token_urlsafe(36).encode()),
    ("token_key", Fernet.generate_key),
):
    path = folder / name
    if not path.exists():
        temp = path.with_suffix(".tmp")
        temp.write_bytes(factory())
        temp.chmod(0o400)
        os.chown(temp, 10001, 10001)
        temp.replace(path)
