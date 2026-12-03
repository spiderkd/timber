"""Create local configuration only when missing; preserve all existing credentials."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
for folder, name in [("fastapi_backend", ".env"), ("nextjs-frontend", ".env.local")]:
    target = root / folder / name
    if target.exists():
        print(f"Preserved {folder}/{name}")
        continue
    content = (root / folder / ".env.example").read_text(encoding="utf-8")
    for placeholder in [
        "your_access_secret_key",
        "your_reset_password_secret_key",
        "your_verification_secret_key",
        "replace-with-a-random-secret-at-least-32-characters-long",
    ]:
        content = content.replace(placeholder, secrets.token_urlsafe(48))
    target.write_text(content, encoding="utf-8")
    print(f"Created {folder}/{name}; secret values omitted")
