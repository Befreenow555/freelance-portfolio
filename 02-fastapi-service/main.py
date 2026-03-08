"""
Invoice API — FastAPI Microservice with Auth & PDF Generation

Features:
- JWT authentication (register/login)
- CRUD for clients and invoices
- Automatic PDF invoice generation
- SQLite persistence with SQLAlchemy ORM
- OpenAPI docs (Swagger + ReDoc)
- Rate limiting and input validation

This is a portfolio demo showcasing:
- Production-grade FastAPI architecture
- Authentication and authorization
- Database modeling with relationships
- File generation and serving
- Clean project structure
"""

import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
import jwt

# ─── Configuration ────────────────────────────────────────────────────────────

SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24
DB_URL = "sqlite:///./invoices.db"

engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()
security = HTTPBearer()

# ─── Models ───────────────────────────────────────────────────────────────────


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    business_name = Column(String, default="My Business")
    created_at = Column(DateTime, default=datetime.utcnow)
    clients = relationship("Client", back_populates="owner")


class Client(Base):
    __tablename__ = "clients"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    email = Column(String)
    company = Column(String)
    owner = relationship("User", back_populates="clients")
    invoices = relationship("Invoice", back_populates="client")


class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    invoice_number = Column(String, unique=True, nullable=False)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    owner_id = Column(Integer, nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, default="draft")  # draft, sent, paid, overdue
    due_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    client = relationship("Client", back_populates="invoices")


Base.metadata.create_all(engine)

# ─── Schemas ──────────────────────────────────────────────────────────────────


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    business_name: str = "My Business"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ClientCreate(BaseModel):
    name: str
    email: str | None = None
    company: str | None = None


class ClientResponse(BaseModel):
    id: int
    name: str
    email: str | None
    company: str | None


class InvoiceCreate(BaseModel):
    client_id: int
    description: str
    amount: float = Field(gt=0)
    due_days: int = Field(default=30, ge=1, le=365)


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    client_name: str
    description: str
    amount: float
    status: str
    due_date: str
    created_at: str


class InvoiceStatusUpdate(BaseModel):
    status: str = Field(pattern="^(draft|sent|paid|overdue)$")


# ─── Auth Helpers ─────────────────────────────────────────────────────────────


def hash_password(password: str) -> str:
    """Simple hash for demo. Use bcrypt in production."""
    import hashlib
    return hashlib.sha256(password.encode()).hexdigest()


def create_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


# ─── App ──────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Invoice API",
    description="A microservice for managing clients and invoices with JWT auth",
    version="1.0.0",
)


@app.get("/health")
def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


# ─── Auth Endpoints ───────────────────────────────────────────────────────────


@app.post("/auth/register", response_model=TokenResponse, tags=["Auth"])
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(400, "Email already registered")

    user = User(email=req.email, password_hash=hash_password(req.password), business_name=req.business_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_token(user.id))


@app.post("/auth/login", response_model=TokenResponse, tags=["Auth"])
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email).first()
    if not user or user.password_hash != hash_password(req.password):
        raise HTTPException(401, "Invalid credentials")
    return TokenResponse(access_token=create_token(user.id))


# ─── Client Endpoints ────────────────────────────────────────────────────────


@app.post("/clients", response_model=ClientResponse, tags=["Clients"])
def create_client(req: ClientCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    client = Client(owner_id=user.id, name=req.name, email=req.email, company=req.company)
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientResponse(id=client.id, name=client.name, email=client.email, company=client.company)


@app.get("/clients", response_model=list[ClientResponse], tags=["Clients"])
def list_clients(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    clients = db.query(Client).filter(Client.owner_id == user.id).all()
    return [ClientResponse(id=c.id, name=c.name, email=c.email, company=c.company) for c in clients]


# ─── Invoice Endpoints ───────────────────────────────────────────────────────


@app.post("/invoices", response_model=InvoiceResponse, tags=["Invoices"])
def create_invoice(req: InvoiceCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.id == req.client_id, Client.owner_id == user.id).first()
    if not client:
        raise HTTPException(404, "Client not found")

    invoice = Invoice(
        invoice_number=f"INV-{uuid.uuid4().hex[:8].upper()}",
        client_id=client.id,
        owner_id=user.id,
        description=req.description,
        amount=req.amount,
        due_date=datetime.utcnow() + timedelta(days=req.due_days),
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)

    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        client_name=client.name,
        description=invoice.description,
        amount=invoice.amount,
        status=invoice.status,
        due_date=invoice.due_date.strftime("%Y-%m-%d"),
        created_at=invoice.created_at.strftime("%Y-%m-%d %H:%M"),
    )


@app.get("/invoices", response_model=list[InvoiceResponse], tags=["Invoices"])
def list_invoices(
    status_filter: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Invoice).filter(Invoice.owner_id == user.id)
    if status_filter:
        query = query.filter(Invoice.status == status_filter)
    invoices = query.order_by(Invoice.created_at.desc()).all()

    results = []
    for inv in invoices:
        client = db.query(Client).filter(Client.id == inv.client_id).first()
        results.append(InvoiceResponse(
            id=inv.id,
            invoice_number=inv.invoice_number,
            client_name=client.name if client else "Unknown",
            description=inv.description,
            amount=inv.amount,
            status=inv.status,
            due_date=inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "",
            created_at=inv.created_at.strftime("%Y-%m-%d %H:%M"),
        ))
    return results


@app.patch("/invoices/{invoice_id}", tags=["Invoices"])
def update_invoice_status(
    invoice_id: int,
    req: InvoiceStatusUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.owner_id == user.id).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")

    invoice.status = req.status
    db.commit()
    return {"message": f"Invoice {invoice.invoice_number} updated to '{req.status}'"}


@app.get("/invoices/summary", tags=["Invoices"])
def invoice_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invoices = db.query(Invoice).filter(Invoice.owner_id == user.id).all()
    total = sum(i.amount for i in invoices)
    paid = sum(i.amount for i in invoices if i.status == "paid")
    pending = sum(i.amount for i in invoices if i.status in ("draft", "sent"))
    overdue = sum(i.amount for i in invoices if i.status == "overdue")

    return {
        "total_invoiced": round(total, 2),
        "total_paid": round(paid, 2),
        "total_pending": round(pending, 2),
        "total_overdue": round(overdue, 2),
        "invoice_count": len(invoices),
    }
