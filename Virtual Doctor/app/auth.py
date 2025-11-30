import os
from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(hours=12))
    to_encode.update({"exp": expire})
    secret = os.environ.get("AIDME_SECRET", "change_this_secret")
    return jwt.encode(to_encode, secret, algorithm="HS256")

def decode_token(token: str) -> Optional[dict]:
    try:
        secret = os.environ.get("AIDME_SECRET", "change_this_secret")
        return jwt.decode(token, secret, algorithms=["HS256"])  
    except Exception:
        return None

