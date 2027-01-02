import hashlib
import hmac
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from core.config import DATA_DIR


@lru_cache
def get_key() -> bytes:
    """Ключ создаётся при первом запуске. Без этого файла пароли из базы уже не прочитать."""
    key_file = DATA_DIR / 'secret.key'
    if not key_file.exists():
        DATA_DIR.mkdir(exist_ok=True)
        key_file.write_bytes(Fernet.generate_key())
    return key_file.read_bytes()


def derive_key(purpose: str) -> str:
    return hmac.new(get_key(), purpose.encode(), hashlib.sha256).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f'{salt.hex()}:{_scrypt(password, salt).hex()}'


def check_password(password: str, saved_hash: str) -> bool:
    salt, digest = (bytes.fromhex(part) for part in saved_hash.split(':'))
    return hmac.compare_digest(_scrypt(password, salt), digest)


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def encrypt(text: str) -> str:
    return Fernet(get_key()).encrypt(text.encode()).decode()


def decrypt(text: str) -> str:
    return Fernet(get_key()).decrypt(text.encode()).decode()


class EncryptedText(TypeDecorator):
    """Текст, который лежит в базе зашифрованным."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        return None if value is None else encrypt(value)

    def process_result_value(self, value: str | None, dialect) -> str | None:
        return None if value is None else decrypt(value)
