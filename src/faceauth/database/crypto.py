import os
import sqlite3

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


def seal(cipher: AESGCM, data: bytes, context: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + cipher.encrypt(nonce, data, context)


def unseal(cipher: AESGCM, blob: bytes, context: bytes) -> bytes:
    try:
        return cipher.decrypt(blob[:12], blob[12:], context)
    except (InvalidTag, ValueError) as exc:
        raise ValueError("Incorrect passphrase or damaged encrypted data.") from exc


def unlock(db: sqlite3.Connection, passphrase: str) -> AESGCM:
    """Initialize once, then verify the derived key even for an empty gallery."""
    row = db.execute("SELECT salt, verifier FROM vault WHERE id=1").fetchone()
    salt = row["salt"] if row else os.urandom(16)
    if not row and len(passphrase.strip()) < 12:
        raise ValueError("Use a new app passphrase with at least 12 characters.")
    key = Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(passphrase.encode())
    cipher = AESGCM(key)
    context = b"faceauth-v1"
    if row:
        unseal(cipher, row["verifier"], context)
    else:
        with db:
            db.execute(
                "INSERT INTO vault(id,salt,verifier) VALUES(1,?,?)",
                (salt, seal(cipher, b"verified", context)),
            )
    return cipher
