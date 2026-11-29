import hashlib
import secrets
import time
from fastapi import APIRouter, Request, Response, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from sqlalchemy import select, delete, text
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from starlette.concurrency import run_in_threadpool
from app.models.auth import User, LoginSession

router = APIRouter(prefix="/auth", tags=["Auth"])
hasher = PasswordHasher()
COOKIE = "odge_session"
TTL = 8 * 3600

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def verify(encoded, password):
    try:
        return hasher.verify(encoded, password)
    except VerificationError:
        return False

class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1,max_length=80)
    password: str = Field(min_length=1,max_length=256)

async def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token or len(token)>128:
        raise HTTPException(401,"Login required")
    async with request.app.state.database.session() as session:
        user = await session.scalar(select(User).join(LoginSession, LoginSession.user_id==User.id).where(LoginSession.digest==digest(token),LoginSession.expires>int(time.time())))
        if user is None:
            raise HTTPException(401,"Session expired")
        return {"id":user.id,"username":user.username,"role":user.role}

@router.post("/login")
async def login(body: Login, request: Request, response: Response):
    async with request.app.state.database.transaction() as session:
        user = await session.scalar(select(User).where(User.username==body.username))
        if user is None or not await run_in_threadpool(verify,user.password_hash,body.password):
            raise HTTPException(401,"Invalid credentials")
        token = secrets.token_urlsafe(32)
        await session.execute(delete(LoginSession).where(LoginSession.expires<=int(time.time())))
        old = request.cookies.get(COOKIE)
        if old:
            await session.execute(delete(LoginSession).where(LoginSession.digest==digest(old)))
        session.add(LoginSession(user_id=user.id,digest=digest(token),expires=int(time.time())+TTL))
        response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite="strict",secure=False,path="/")
        return {"id":user.id,"username":user.username,"role":user.role}

@router.get("/me")
async def me(request: Request):
    return await current_user(request)

@router.post("/logout")
async def logout(request: Request,response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        async with request.app.state.database.transaction() as session:
            await session.execute(delete(LoginSession).where(LoginSession.digest==digest(token)))
    response.delete_cookie(COOKIE,path="/")
    return {"ok":True}

class Registration(Login):
    username: str = Field(min_length=3,max_length=80,pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12,max_length=256)

@router.post("/register",status_code=201)
async def register(body: Registration, request: Request):
    encoded = await run_in_threadpool(hasher.hash,body.password)
    async with request.app.state.database.transaction() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        if await session.scalar(select(User).where(User.username==body.username)):
            raise HTTPException(409,"Username already exists")
        first = await session.scalar(select(User.id).limit(1)) is None
        role = "admin" if first else "pending"
        session.add(User(username=body.username,password_hash=encoded,role=role))
        return {"username":body.username,"role":role}

async def active_user(request: Request):
    user = await current_user(request)
    if user["role"] not in ("admin","operator","reviewer"):
        raise HTTPException(403,"Awaiting role assignment")
    return user

async def admin_user(request: Request):
    user = await current_user(request)
    if user["role"] != "admin":
        raise HTTPException(403,"Administrator required")
    return user

@router.get("/users")
async def users(request: Request):
    await admin_user(request)
    async with request.app.state.database.session() as session:
        rows = await session.scalars(select(User).order_by(User.username))
        return [{"id":u.id,"username":u.username,"role":u.role} for u in rows]

class RoleAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["operator","reviewer","pending","admin"]

@router.patch("/users/{user_id}/role")
async def assign_role(user_id: str, body: RoleAssignment, request: Request):
    actor = await admin_user(request)
    async with request.app.state.database.transaction() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        admin = await session.get(User,actor["id"])
        if admin is None or admin.role != "admin":
            raise HTTPException(403,"Administrator required")
        user = await session.get(User,user_id)
        if user is None:
            raise HTTPException(404,"User not found")
        if user.id == actor["id"]:
            raise HTTPException(409,"Cannot change own role")
        user.role = body.role
        await session.execute(delete(LoginSession).where(LoginSession.user_id==user.id))
        return {"id":user.id,"username":user.username,"role":user.role}
