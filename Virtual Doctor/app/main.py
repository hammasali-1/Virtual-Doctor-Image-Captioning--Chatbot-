import os
from datetime import timedelta
from fastapi import FastAPI, Depends, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func
from starlette.responses import JSONResponse
import base64, mimetypes
from starlette.middleware.sessions import SessionMiddleware
import secrets
from fastapi.middleware.cors import CORSMiddleware
from .db import Base, engine, SessionLocal
from .models import User, Role, Setting, ChatSession, Message
from .auth import create_access_token, decode_token, verify_password, get_password_hash
from .schemas import UserCreate, LoginInput, SettingUpdate
from .groq_client import generate_text, analyze_image, complete_with_history, aidme_system_prompt, classify_image_medical

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("AIDME_SECRET", "change_this_secret"))
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
templates = Jinja2Templates(directory="templates")

Base.metadata.create_all(bind=engine)
ACTIVE_NONCE: dict[int, str] = {}

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get("aidme_token")
    if token:
        data = decode_token(token)
        if data:
            user = db.query(User).filter(User.id == data.get("sub")).first()
            nonce = data.get("nonce")
            if user and user.is_active and nonce and ACTIVE_NONCE.get(user.id) == nonce:
                return user
    uid = request.session.get("uid")
    if uid:
        user = db.query(User).filter(User.id == uid).first()
        if user and user.is_active:
            return user
    return None

@app.get("/profile")
def profile_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        token = request.cookies.get("aidme_token")
        data = decode_token(token) if token else None
        if data:
            u = db.query(User).filter(User.id == data.get("sub")).first()
            if u and not u.is_active:
                return RedirectResponse(url="/login?error=inactive")
        return RedirectResponse(url="/login")
    settings = db.query(Setting).first()
    return templates.TemplateResponse("profile.html", {"request": request, "user": user, "settings": settings})

@app.post("/profile/password")
def profile_password(request: Request, old_password: str = Form(...), new_password: str = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    if not verify_password((old_password or "").strip(), user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect old password")
    user.hashed_password = get_password_hash((new_password or "").strip())
    db.commit()
    return RedirectResponse(url="/profile", status_code=302)

@app.post("/profile/delete")
def profile_delete(request: Request, confirm: str = Form(""), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    if user.role == Role.admin:
        raise HTTPException(status_code=400, detail="Admin cannot delete self")
    if (confirm or "").strip().upper() != "DELETE":
        raise HTTPException(status_code=400, detail="Type DELETE to confirm")
    db.delete(user)
    db.commit()
    request.session.clear()
    response = RedirectResponse(url="/signup", status_code=302)
    response.delete_cookie("aidme_token", path="/")
    return response

@app.on_event("startup")
def seed_admin():
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.email == "admin132@gmail.com").first():
            admin = User(
                email="admin132@gmail.com",
                username="admin132",
                name="Admin",
                hashed_password=get_password_hash("Admin132@#$"),
                role=Role.admin,
                credits=1000,
            )
            db.add(admin)
        if not db.query(Setting).first():
            db.add(Setting())
        db.commit()
    finally:
        db.close()

@app.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user:
        return RedirectResponse(url="/chat")
    return RedirectResponse(url="/login")

@app.get("/login")
def login_page(request: Request, db: Session = Depends(get_db)):
    settings = db.query(Setting).first()
    error = request.query_params.get("error")
    msg = None
    if error == "inactive":
        msg = "Your account is inactive. Please contact the admin."
    return templates.TemplateResponse("login.html", {"request": request, "settings": settings, "error": msg})

@app.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    email = (email or "").strip().lower()
    password = (password or "").strip()
    user = db.query(User).filter(func.lower(User.email) == email).first()
    settings = db.query(Setting).first()
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse("login.html", {"request": request, "settings": settings, "error": "Invalid credentials"}, status_code=400)
    if not user.is_active:
        return templates.TemplateResponse("login.html", {"request": request, "settings": settings, "error": "Your account is inactive. Please contact the admin."}, status_code=403)
    nonce = secrets.token_hex(16)
    ACTIVE_NONCE[user.id] = nonce
    token = create_access_token({"sub": user.id, "nonce": nonce}, expires_delta=timedelta(hours=12))
    request.session["uid"] = user.id
    response = RedirectResponse(url="/chat", status_code=302)
    response.set_cookie("aidme_token", token, httponly=True, samesite="lax", max_age=12*3600, path="/")
    return response

@app.get("/signup")
def signup_page(request: Request, db: Session = Depends(get_db)):
    settings = db.query(Setting).first()
    error = request.query_params.get("error")
    return templates.TemplateResponse("signup.html", {"request": request, "settings": settings, "error": error})

@app.post("/signup")
def signup(email: str = Form(...), username: str = Form(...), name: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    dup = db.query(User).filter((User.email == email) | (User.username == username)).first()
    settings = db.query(Setting).first()
    if dup:
        return templates.TemplateResponse("signup.html", {"request": request, "settings": settings, "error": "Email or username already exists"}, status_code=400)
    user = User(email=email, username=username, name=name, hashed_password=get_password_hash(password), credits=settings.default_credits if settings else 5)
    db.add(user)
    db.commit()
    return RedirectResponse(url="/login", status_code=302)

@app.get("/chat")
def chat_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        token = request.cookies.get("aidme_token")
        data = decode_token(token) if token else None
        if data:
            u = db.query(User).filter(User.id == data.get("sub")).first()
            if u and not u.is_active:
                return RedirectResponse(url="/login?error=inactive")
        return RedirectResponse(url="/login")
    sessions = db.query(ChatSession).filter(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc()).all()
    if not sessions:
        s = ChatSession(user_id=user.id, title="New Consultation")
        db.add(s)
        db.commit()
        sessions = [s]
    settings = db.query(Setting).first()
    return templates.TemplateResponse("chat.html", {"request": request, "sessions": sessions, "user": user, "settings": settings})

@app.post("/api/chat/session")
def create_session(request: Request, title: str = Form("New Consultation"), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    s = ChatSession(user_id=user.id, title=title or "New Consultation")
    db.add(s)
    db.commit()
    return {"id": s.id, "title": s.title}

@app.patch("/api/chat/session/{sid}")
def rename_session(request: Request, sid: int, title: str = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    s = db.query(ChatSession).filter(ChatSession.id == sid, ChatSession.user_id == user.id).first()
    if not s:
        raise HTTPException(status_code=404)
    s.title = title
    db.commit()
    return {"ok": True}

@app.delete("/api/chat/session/{sid}")
def delete_session(request: Request, sid: int, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    s = db.query(ChatSession).filter(ChatSession.id == sid, ChatSession.user_id == user.id).first()
    if not s:
        raise HTTPException(status_code=404)
    db.delete(s)
    db.commit()
    return {"ok": True}

@app.delete("/api/chat/sessions")
def delete_all_sessions(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    sessions = db.query(ChatSession).filter(ChatSession.user_id == user.id).all()
    for s in sessions:
        db.delete(s)
    db.commit()
    return {"ok": True}

@app.get("/api/chat/session/{sid}/messages")
def list_messages(request: Request, sid: int, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    s = db.query(ChatSession).filter(ChatSession.id == sid, ChatSession.user_id == user.id).first()
    if not s:
        raise HTTPException(status_code=404)
    msgs = db.query(Message).filter(Message.session_id == sid).order_by(Message.created_at.asc()).all()
    return [{"id": m.id, "role": m.role, "content": m.content, "image_url": m.image_url} for m in msgs]

@app.post("/api/chat/send")
async def send_message(request: Request, sid: int | None = Form(None), prompt: str = Form(""), image: UploadFile | None = File(None), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    if user.credits <= 0:
        raise HTTPException(status_code=402, detail="Credit limit reached")
    if sid is None:
        s = db.query(ChatSession).filter(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc()).first()
        if not s:
            s = ChatSession(user_id=user.id, title="New Consultation")
            db.add(s)
            db.commit()
        sid = s.id
    else:
        s = db.query(ChatSession).filter(ChatSession.id == sid, ChatSession.user_id == user.id).first()
        if not s:
            s = ChatSession(user_id=user.id, title="New Consultation")
            db.add(s)
            db.commit()
            sid = s.id
    uploaded_url = None
    data_uri = None
    if image and getattr(image, "filename", None):
        os.makedirs("uploads", exist_ok=True)
        fname = f"{user.id}_{sid}_{image.filename}"
        fpath = os.path.join("uploads", fname)
        with open(fpath, "wb") as f:
            f.write(await image.read())
        base = str(request.base_url).rstrip("/")
        uploaded_url = f"{base}/uploads/{fname}"
        # Prepare optimized data URI for remote model access
        def encode_data_uri(path: str) -> str:
            mime_local = mimetypes.guess_type(path)[0] or "image/jpeg"
            try:
                from PIL import Image
                img = Image.open(path)
                img = img.convert("RGB")
                max_side = 1024
                w, h = img.size
                if max(w, h) > max_side:
                    scale = max_side / float(max(w, h))
                    img = img.resize((int(w*scale), int(h*scale)))
                import io
                bio = io.BytesIO()
                img.save(bio, format="JPEG", quality=85)
                b64_local = base64.b64encode(bio.getvalue()).decode("ascii")
                return f"data:image/jpeg;base64,{b64_local}"
            except Exception:
                with open(path, "rb") as fb:
                    b64_local = base64.b64encode(fb.read()).decode("ascii")
                return f"data:{mime_local};base64,{b64_local}"
        data_uri = encode_data_uri(fpath)
    db.add(Message(session_id=sid, role="user", content=prompt or "", image_url=uploaded_url))
    db.commit()
    # Build chat memory for model
    history = db.query(Message).filter(Message.session_id == sid).order_by(Message.created_at.asc()).all()
    def to_data_uri(url: str | None) -> str | None:
        if not url: return None
        try:
            part = url.split("/uploads/")[-1]
            fpath = os.path.join("uploads", part)
            return encode_data_uri(fpath)
        except Exception:
            return url
    # Choose model based on current input only
    any_image = data_uri is not None
    model = "meta-llama/llama-4-scout-17b-16e-instruct" if any_image else "llama-3.3-70b-versatile"
    msgs: list = [{"role": "system", "content": aidme_system_prompt()}]
    if any_image:
        ok, reason = classify_image_medical(data_uri)
        if not ok:
            reply = (
                "# Not Related to Virtual Doctor\n\n"
                "The uploaded image does not appear to be medical or healthcare related.\n\n"
                "Please upload a relevant image and include a brief description.\n\n"
                "Examples of suitable images:\n\n"
                "- X-ray of wrist, knee, chest, or other body part\n"
                "- Skin rash, wound, swelling, bruise, insect bite\n"
                "- Lab report screenshot (CBC, lipid panel, HbA1c)\n"
                "- Prescription photo (hide personal details)\n"
                "- Medication packaging you want advice about\n\n"
                f"Reason: {reason}"
            )
            db.add(Message(session_id=sid, role="assistant", content=reply))
            user.credits -= 1
            db.commit()
            return JSONResponse({"content": reply, "credits": user.credits})
        for m in history:
            if m.role == "user":
                blocks = [{"type": "text", "text": m.content or ""}]
                if m.image_url:
                    blocks.append({"type": "image_url", "image_url": {"url": to_data_uri(m.image_url)}})
                msgs.append({"role": "user", "content": blocks})
            else:
                msgs.append({"role": "assistant", "content": m.content or ""})
    else:
        # Use direct text generation as requested when no image is provided
        reply = generate_text(prompt or "")
        db.add(Message(session_id=sid, role="assistant", content=reply))
        user.credits -= 1
        db.commit()
        return JSONResponse({"content": reply, "credits": user.credits})
    reply = complete_with_history(msgs, model)
    db.add(Message(session_id=sid, role="assistant", content=reply))
    user.credits -= 1
    db.commit()
    return JSONResponse({"content": reply, "credits": user.credits})

@app.get("/admin")
def admin_home(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        token = request.cookies.get("aidme_token")
        data = decode_token(token) if token else None
        if data:
            u = db.query(User).filter(User.id == data.get("sub")).first()
            if u and not u.is_active:
                return RedirectResponse(url="/login?error=inactive")
        return RedirectResponse(url="/login")
    if user.role != Role.admin:
        return RedirectResponse(url="/login")
    settings = db.query(Setting).first()
    count_users = db.query(User).count()
    return templates.TemplateResponse("admin.html", {"request": request, "settings": settings, "count_users": count_users, "user": user})

@app.get("/admin/users")
def admin_users_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        token = request.cookies.get("aidme_token")
        data = decode_token(token) if token else None
        if data:
            u = db.query(User).filter(User.id == data.get("sub")).first()
            if u and not u.is_active:
                return RedirectResponse(url="/login?error=inactive")
        return RedirectResponse(url="/login")
    if user.role != Role.admin:
        return RedirectResponse(url="/login")
    users = db.query(User).order_by(User.created_at.desc()).all()
    total = db.query(User).count()
    admins = db.query(User).filter(User.role == Role.admin).count()
    regulars = total - admins
    active = db.query(User).filter(User.is_active == True).count()
    inactive = total - active
    return templates.TemplateResponse("users.html", {"request": request, "users": users, "user": user, "stats": {"total": total, "admins": admins, "users": regulars, "active": active, "inactive": inactive}})

@app.post("/admin/users")
def admin_create_user(request: Request, email: str = Form(...), username: str = Form(...), name: str = Form(...), password: str = Form(...), role: str = Form("user"), credits: int = Form(5), db: Session = Depends(get_db)):
    admin = get_current_user(request, db)
    if not admin or admin.role != Role.admin:
        raise HTTPException(status_code=401)
    if db.query(User).filter((User.email == email) | (User.username == username)).first():
        raise HTTPException(status_code=400, detail="Email or username already exists")
    u = User(email=email, username=username, name=name, hashed_password=get_password_hash(password), role=Role(role), credits=credits)
    db.add(u)
    db.commit()
    return RedirectResponse(url="/admin/users", status_code=302)

@app.post("/admin/users/{uid}/update")
def admin_update_user(
    request: Request,
    uid: int,
    name: str = Form(...),
    username: str = Form(...),
    email: str = Form(...),
    role: str = Form(...),
    credits: int = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db),
):
    admin = get_current_user(request, db)
    if not admin or admin.role != Role.admin:
        raise HTTPException(status_code=401)
    u = db.query(User).filter(User.id == uid).first()
    if not u:
        raise HTTPException(status_code=404)
    # Enforce uniqueness on username/email if changed
    email = (email or "").strip().lower()
    username = (username or "").strip()
    if email != u.email and db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=400, detail="Email exists")
    if username != u.username and db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username exists")
    u.name = name
    u.username = username
    u.email = email
    u.role = Role(role)
    u.credits = credits
    # Admin cannot make themselves inactive
    if admin.id == uid and not is_active:
        raise HTTPException(status_code=400, detail="Admin cannot deactivate self")
    else:
        u.is_active = is_active
        if not is_active:
            ACTIVE_NONCE.pop(u.id, None)
    db.commit()
    return RedirectResponse(url="/admin/users", status_code=302)

@app.post("/admin/users/{uid}/delete")
def admin_delete_user(request: Request, uid: int, db: Session = Depends(get_db)):
    admin = get_current_user(request, db)
    if not admin or admin.role != Role.admin:
        raise HTTPException(status_code=401)
    if admin.id == uid:
        raise HTTPException(status_code=400, detail="Admin cannot delete self")
    u = db.query(User).filter(User.id == uid).first()
    if not u:
        raise HTTPException(status_code=404)
    db.delete(u)
    db.commit()
    return RedirectResponse(url="/admin/users", status_code=302)

@app.get("/admin/settings")
def admin_settings_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        token = request.cookies.get("aidme_token")
        data = decode_token(token) if token else None
        if data:
            u = db.query(User).filter(User.id == data.get("sub")).first()
            if u and not u.is_active:
                return RedirectResponse(url="/login?error=inactive")
        return RedirectResponse(url="/login")
    if user.role != Role.admin:
        return RedirectResponse(url="/login")
    settings = db.query(Setting).first()
    return templates.TemplateResponse("settings.html", {"request": request, "settings": settings})

@app.post("/admin/settings")
def admin_update_settings(request: Request, brand_name: str = Form("Aidme"), footer_name: str = Form("HA"), default_credits: int = Form(5), theme: str = Form("purple-blue"), db: Session = Depends(get_db)):
    admin = get_current_user(request, db)
    if not admin or admin.role != Role.admin:
        raise HTTPException(status_code=401)
    settings = db.query(Setting).first()
    if not settings:
        settings = Setting()
        db.add(settings)
    settings.brand_name = brand_name
    settings.footer_name = footer_name
    settings.default_credits = default_credits
    settings.theme = theme
    db.commit()
    return RedirectResponse(url="/admin", status_code=302)

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("aidme_token", path="/")
    return response
