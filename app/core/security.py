"""비밀번호 검증과 로그인 토큰 발급에 쓰는 공용 함수."""

import hashlib
import secrets


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024, dklen=32)


def new_password_hash(password: str) -> tuple[bytes, bytes]:
    """같은 비밀번호도 회원마다 다른 해시로 저장하도록 무작위 값을 섞습니다."""
    salt = secrets.token_bytes(16)
    return salt, hash_password(password, salt)


def verify_password(password: str, salt: bytes, expected: bytes) -> bool:
    return secrets.compare_digest(hash_password(password, salt), expected)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()
