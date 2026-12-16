import hashlib
import secrets

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def make_code(groups=3, size=4):
    return "-".join("".join(secrets.choice(ALPHABET) for _ in range(size)) for _ in range(groups))


def normalize(code):
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


def digest(code):
    return hashlib.sha256(normalize(code).encode()).hexdigest()