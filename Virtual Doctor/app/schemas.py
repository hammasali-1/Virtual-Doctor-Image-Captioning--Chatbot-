from pydantic import BaseModel, EmailStr
from typing import Optional, List

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    name: str
    password: str

class UserOut(BaseModel):
    id: int
    email: EmailStr
    username: str
    name: str
    role: str
    credits: int
    is_active: bool

    class Config:
        from_attributes = True

class LoginInput(BaseModel):
    email: EmailStr
    password: str

class ChatSessionOut(BaseModel):
    id: int
    title: str

    class Config:
        from_attributes = True

class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    image_url: Optional[str]

    class Config:
        from_attributes = True

class SettingUpdate(BaseModel):
    brand_name: Optional[str]
    footer_name: Optional[str]
    default_credits: Optional[int]
    theme: Optional[str]

