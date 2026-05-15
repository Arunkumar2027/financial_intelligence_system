"""JWT authentication endpoints."""
from __future__ import annotations
import uuid
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from core.config import settings
from core.models import Token, UserCreate, UserResponse

router = APIRouter()
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

_users: dict = {
    "admin@example.com": {
        "user_id": str(uuid.uuid4()), "email": "admin@example.com",
        "full_name": "System Administrator",
        "hashed_password": pwd.hash("adminpassword"),
        "is_active": True, "created_at": datetime.utcnow()}}

def _token(data: dict, exp: timedelta) -> str:
    return jwt.encode({**data, "exp": datetime.utcnow()+exp},
        settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

@router.post("/token", response_model=Token)
async def login(form: OAuth2PasswordRequestForm = Depends()):
    u = _users.get(form.username)
    if not u or not pwd.verify(form.password, u["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect credentials",
            headers={"WWW-Authenticate":"Bearer"})
    return Token(
        access_token=_token({"sub":u["email"]}, timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)),
        refresh_token=_token({"sub":u["email"],"type":"refresh"}, timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)),
        token_type="bearer", expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES*60)

@router.post("/register", response_model=UserResponse, status_code=201)
async def register(body: UserCreate):
    if body.email in _users:
        raise HTTPException(status_code=409, detail="Email already registered")
    rec = {"user_id":str(uuid.uuid4()),"email":body.email,"full_name":body.full_name,
        "hashed_password":pwd.hash(body.password),"is_active":True,"created_at":datetime.utcnow()}
    _users[body.email] = rec
    return UserResponse(**{k:v for k,v in rec.items() if k!="hashed_password"})

async def current_user(token: str = Depends(oauth2)):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        u = _users.get(payload.get("sub",""))
        if not u: raise HTTPException(status_code=401, detail="Invalid token")
        return u
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

@router.get("/me", response_model=UserResponse)
async def me(u=Depends(current_user)):
    return UserResponse(**{k:v for k,v in u.items() if k!="hashed_password"})
