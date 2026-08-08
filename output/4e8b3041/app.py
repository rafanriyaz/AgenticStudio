#!/usr/bin/env python3
"""
Invoice Billing Mini-API
-----------------------

A tiny prototype demonstrating:
* multi-tenant CRUD for customers, products, invoices
* simple tax / discount handling
* PDF generation (WeasyPrint) and a “send by e‑mail” stub
* tenant isolation via the X-Tenant-Id HTTP header

Run:
    $ uvicorn invoice_app:app --reload

Open the interactive docs at:
    http://127.0.0.1:8000/docs
"""

import os
import uuid
from datetime import date, datetime
from typing import List, Optional

from fastapi import (
    FastAPI,
    Depends,
    Header,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field, validator
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    scoped_session,
    sessionmaker,
)
from weasyprint import HTML
from jinja2 import Template

# --------------------------------------------------------------------------- #
# Database setup (SQLite file)
# --------------------------------------------------------------------------- #
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "billing.db")
ENGINE = create_engine(
    f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False}
)
SessionLocal = scoped_session(sessionmaker(bind=ENGINE, autoflush=False, autocommit=False))


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------------------------------- #
# Helper – tenant extraction
# --------------------------------------------------------------------------- #
def get_tenant_id(x_tenant_id: Optional[str] = Header(None)):
    if not x_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing X-Tenant-Id header",
        )
    return x_tenant_id


# --------------------------------------------------------------------------- #
# DB models
# --------------------------------------------------------------------------- #
class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String, ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    tax_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    payment_terms: Mapped[str] = mapped_column(String, default="Net 30")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String, ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    tax_category: Mapped[str] = mapped_column(String, default="standard")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String, ForeignKey("tenants.id"), nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String, ForeignKey("customers.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft | sent | paid | overdue | canceled
    issued_at: Mapped[date] = mapped_column(Date, default=date.today)
    due_at: Mapped[date] = mapped_column(Date, nullable=False)
    discount_percent: Mapped[float] = mapped_column(Float, default=0.0)  # 0‑100
    tax_percent: Mapped[float] = mapped_column(Float, default=10.0)  # flat tax for demo
    total: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    items: Mapped[List["InvoiceItem"]] = relationship(
        "InvoiceItem", back_populates="invoice", cascade="all, delete-orphan"
    )
    customer: Mapped[Customer] = relationship("Customer")


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    invoice_id: Mapped[str] = mapped_column(String, ForeignKey("invoices.id"), nullable=False, index=True)
    product_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    line_total: Mapped[float] = mapped_column(Float, default=0.0)

    invoice: Mapped[Invoice] = relationship("Invoice", back_populates="items")
    product: Mapped[Optional[Product]] = relationship("Product")


# --------------------------------------------------------------------------- #
# Pydantic schemas
# --------------------------------------------------------------------------- #
class TenantCreate(BaseModel):
    name: str = Field(..., example="Acme Corp")


class TenantRead(BaseModel):
    id: str
    name: str

    class Config:
        orm_mode = True


class CustomerCreate(BaseModel):
    name: str = Field(..., example="John Doe")
    email: EmailStr
    address: Optional[str] = None
    tax_id: Optional[str] = None
    payment_terms: Optional[str] = "Net 30"


class CustomerRead(BaseModel):
    id: str
    name: str
    email: EmailStr
    address: Optional[str]
    tax_id: Optional[str]
    payment_terms: Optional[str]

    class Config:
        orm_mode = True


class ProductCreate(BaseModel):
    name: str = Field(..., example="Consulting")
    description: Optional[str] = None
    unit_price: float = Field(..., gt=0)
    tax_category: Optional[str] = "standard"


class ProductRead(BaseModel):
    id: str
    name: str
    description: Optional[str]
    unit_price: float
    tax_category: Optional[str]

    class Config:
        orm_mode = True


class InvoiceItemCreate(BaseModel):
    product_id: Optional[str] = None
    description: Optional[str] = None
    quantity: int = Field(..., gt=0, example=2)
    unit_price: Optional[float] = None

    @validator("description", always=True)
    def description_required(cls, v, values):
        if not values.get("product_id") and not v:
            raise ValueError("description required when product_id is omitted")
        return v


class InvoiceCreate(BaseModel):
    customer_id: str
    due_at: date
    discount_percent: Optional[float] = 0.0
    items: List[InvoiceItemCreate]

    @validator("discount_percent")
    def discount_range(cls, v):
        if not (0 <= v <= 100):
            raise ValueError("discount_percent must be between 0 and 100")
        return v


class InvoiceItemRead(BaseModel):
    id: str
    product_id: Optional[str]
    description: str
    quantity: int
    unit_price: float
    line_total: float

    class Config:
        orm_mode = True


class InvoiceRead(BaseModel):
    id: str
    status: str
    issued_at: date
    due_at: date
    discount_percent: float
    tax_percent: float
    total: float
    items: List[InvoiceItemRead]

    class Config:
        orm_mode = True


# --------------------------------------------------------------------------- #
# FastAPI app
# --------------------------------------------------------------------------- #
app = FastAPI(
    title="Invoice Billing Mini-API",
    description="Demo API with multi-tenant invoice handling, PDF generation and email stub.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create tables
Base.metadata.create_all(bind=ENGINE)

# --------------------------------------------------------------------------- #
# Utility functions
# --------------------------------------------------------------------------- #
def calculate_invoice_totals(invoice: Invoice):
    sub_total = sum(item.line_total for item in invoice.items)
    tax_amount = sub_total * (invoice.tax_percent / 100.0)
    discount_amount = sub_total * (invoice.discount_percent / 100.0)
    invoice.total = round(sub_total + tax_amount - discount_amount, 2)


def build_invoice_items(payload_items: List[InvoiceItemCreate], tenant_id: str, db):
    items = []
    for it in payload_items:
        if it.product_id:
            product = db.query(Product).filter_by(id=it.product_id, tenant_id=tenant_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {it.product_id} not found")
            unit_price = product.unit_price
            description = product.name
        else:
            if it.unit_price is None:
                raise HTTPException(
                    status_code=400,
                    detail="unit_price required when product_id is not provided",
                )
            unit_price = it.unit_price
            description = it.description or "Item"
        line_total = round(unit_price * it.quantity, 2)
        item = InvoiceItem(
            product_id=it.product_id,
            description=description,
            quantity=it.quantity,
            unit_price=unit_price,
            line_total=line_total,
        )
        items.append(item)
    return items


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #
@app.post("/tenants", response_model=TenantRead, status_code=201)
def create_tenant(payload: TenantCreate, db=Depends(get_db)):
    tenant = Tenant(name=payload.name)
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


@app.post("/customers", response_model=CustomerRead, status_code=201)
def create_customer(
    payload: CustomerCreate,
    tenant_id: str = Depends(get_tenant_id),
    db=Depends(get_db),
):
    existing = (
        db.query(Customer)
        .filter_by(tenant_id=tenant_id, email=payload.email)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Customer with this e‑mail already exists")
    cust = Customer(
        tenant_id=tenant_id,
        name=payload.name,
        email=payload.email,
        address=payload.address,
        tax_id=payload.tax_id,
        payment_terms=payload.payment_terms,
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return cust


@app.get("/customers", response_model=List[CustomerRead])
def list_customers(
    tenant_id: str = Depends(get_tenant_id),
    db=Depends(get_db),
):
    customers = db.query(Customer).filter_by(tenant_id=tenant_id).all()
    return customers


@app.post("/products", response_model=ProductRead, status_code=201)
def create_product(
    payload: ProductCreate,
    tenant_id: str = Depends(get_tenant_id),
    db=Depends(get_db),
):
    product = Product(
        tenant_id=tenant_id,
        name=payload.name,
        description=payload.description,
        unit_price=payload.unit_price,
        tax_category=payload.tax_category or "standard",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.get("/products", response_model=List[ProductRead])
def list_products(
    tenant_id: str =