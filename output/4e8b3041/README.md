# Invoice Billing Mini‑API – Technical Documentation  

*Version: 0.1.0*  
*Author: OpenAI (generated)*  
*Date: 2026‑08‑08*  

---  

## Table of Contents  

| # | Section |
|---|---------|
| 1 | **Project Overview** |
| 2 | **Prerequisites & Installation** |
| 3 | **Running the Service** |
| 4 | **Architecture & Design Decisions** |
| 5 | **Database Model (SQLAlchemy)** |
| 6 | **Pydantic Schemas** |
| 7 | **FastAPI Endpoints** |
| 8 | **Utility & Helper Functions** |
| 9 | **PDF Generation (WeasyPrint)** |
| 10| **Email Stub** |
| 11| **Multi‑Tenant Isolation** |
| 12| **Error Handling & Validation** |
| 13| **Testing & Development Tips** |
| 14| **Future Enhancements** |
| 15| **Appendix – Full Source Code** |

---

## 1. Project Overview  

The **Invoice Billing Mini‑API** is a lightweight demonstration of a multi‑tenant invoicing system built with:

| Component | Purpose |
|-----------|---------|
| **FastAPI** | HTTP layer, automatic OpenAPI docs (`/docs`). |
| **SQLAlchemy (Declarative)** | ORM mapping to a **SQLite** file (`billing.db`). |
| **Pydantic** | Request validation & response serialization. |
| **WeasyPrint** + **Jinja2** | Render invoices as PDF files. |
| **Email stub** | Placeholder for future email integration. |
| **X‑Tenant‑Id** HTTP header | Guarantees data isolation per tenant. |

The API supports CRUD for **tenants, customers, products, invoices**, simple tax/discount calculations, and PDF generation of an invoice. It is intentionally tiny – ideal for teaching, prototyping, or as a starting point for a full‑featured SaaS billing platform.

---  

## 2. Prerequisites & Installation  

### 2.1 System Requirements  

| Requirement | Minimum Version |
|-------------|-----------------|
| Python | 3.9 |
| SQLite | bundled with Python |
| OS | Any (Linux/macOS/Windows) |
| Optional (PDF rendering) | **Cairo** libraries – required by WeasyPrint (see [WeasyPrint installation docs](https://weasyprint.readthedocs.io/en/latest/install.html)). |

### 2.2 Clone the Repository  

```bash
git clone https://github.com/yourorg/invoice-billing-mini-api.git
cd invoice-billing-mini-api
```

### 2.3 Create a Virtual Environment  

```bash
python -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .venv\Scripts\activate            # Windows PowerShell
```

### 2.4 Install Dependencies  

```bash
pip install -r requirements.txt
```

`requirements.txt` (generated from the code) typically contains:

```text
fastapi==0.110.0
uvicorn[standard]==0.27.0
SQLAlchemy==2.0.30
pydantic==2.5.3
Jinja2==3.1.4
weasyprint==62.3
python-multipart==0.0.9
```

> **Note:** If you encounter errors installing `WeasyPrint`, ensure the system‑level Cairo/Pango libraries are present (`apt-get install libcairo2 libpango-1.0-0 libgdk-pixbuf2.0-0 libffi-dev` on Debian/Ubuntu).

### 2.5 Verify Installation  

```bash
python -c "import invoice_app; print('Import OK')"
```

If no exception is raised, you’re ready to run the API.

---  

## 3. Running the Service  

```bash
uvicorn invoice_app:app --reload
```

* `--reload` enables auto‑reloading on source changes – ideal for development.  

The API will be reachable at `http://127.0.0.1:8000`.  

Open the automatically generated Swagger UI at:

```
http://127.0.0.1:8000/docs
```

You can also view the raw OpenAPI JSON spec at `/openapi.json`.

---  

## 4. Architecture & Design Decisions  

| Concern | Implementation |
|---------|----------------|
| **Multi‑tenant isolation** | Every data‑model (Customer, Product, Invoice, InvoiceItem) carries a `tenant_id` column. The `X‑Tenant‑Id` header is required on all endpoints (except tenant creation) and is injected into request handling via FastAPI’s dependency system (`get_tenant_id`). |
| **Stateless HTTP API** | No session state is stored on the server; the tenant header is the sole context. |
| **ORM choice** | SQLAlchemy 2.0 declarative mapping (`DeclarativeBase`, `Mapped`, `mapped_column`). The `scoped_session` pattern guarantees thread‑local DB sessions. |
| **Schema validation** | Pydantic v2 models enforce type safety, default values, and custom validators (`discount_percent`, `description_required`, etc.). |
| **PDF generation** | A Jinja2 HTML template is rendered with invoice data, then passed to `WeasyPrint.HTML` to create a PDF byte stream saved on‑disk (`invoices/{invoice_id}.pdf`). |
| **Email integration** | Currently a stub (`send_invoice_email`) that logs a message. This can be swapped for `smtplib`, `aiosmtplib`, or a transactional email provider SDK. |
| **CORS** | `CORSMiddleware` configured to allow all origins (`*`) for demo purposes; restrict in production. |
| **Error handling** | Uniform `HTTPException` responses with appropriate status codes and messages. |

---  

## 5. Database Model (SQLAlchemy)  

### 5.1 Base & Session  

```python
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH   = os.path.join(BASE_DIR, "billing.db")
ENGINE    = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = scoped_session(sessionmaker(bind=ENGINE, autoflush=False, autocommit=False))
```

All tables are created on import (`Base.metadata.create_all(bind=ENGINE)`).

### 5.2 Tables  

| Table | Primary Key | Important Columns | Relationships |
|-------|-------------|-------------------|---------------|
| **Tenant** | `id` (UUID) | `name`, `created_at` | — |
| **Customer** | `id` (UUID) | `tenant_id`, `name`, `email`, `address`, `tax_id`, `payment_terms`, `created_at` | Many‑to‑one → Tenant |
| **Product** | `id` (UUID) | `tenant_id`, `name`, `description`, `unit_price`, `tax_category`, `created_at` | Many‑to‑one → Tenant |
| **Invoice** | `id` (UUID) | `tenant_id`, `customer_id`, `status`, `issued_at`, `due_at`, `discount_percent`, `tax_percent`, `total`, `created_at` | Many‑to‑one → Tenant, Many‑to‑one → Customer, One‑to‑many → InvoiceItem |
| **InvoiceItem** | `id` (UUID) | `invoice_id`, `product_id`, `description`, `quantity`, `unit_price`, `line_total` | Many‑to‑one → Invoice, Optional Many‑to‑one → Product |

> **Cascade**: Deleting an `Invoice` automatically removes its `InvoiceItem`s (`cascade="all, delete-orphan"`).

---  

## 6. Pydantic Schemas  

All request bodies use **Pydantic** models; responses are serialised with `orm_mode=True`.  

### 6.1 Tenant  

| Model | Fields |
|-------|--------|
| `TenantCreate` | `name: str` |
| `TenantRead` | `id: str`, `name: str` |

### 6.2 Customer  

| Model | Fields |
|-------|--------|
| `CustomerCreate` | `name`, `email`, `address?`, `tax_id?`, `payment_terms?` |
| `CustomerRead` | all fields + `id` |

### 6.3 Product  

| Model | Fields |
|-------|--------|
| `ProductCreate` | `name`, `description?`, `unit_price (>0)`, `tax_category?` |
| `ProductRead` | all fields + `id` |

### 6.4 Invoice & Items  

| Model | Fields |
|-------|--------|
| `InvoiceItemCreate` | `product_id?`, `description?`, `quantity (>0)`, `unit_price?` (required when `product_id` missing). |
| `InvoiceCreate` | `customer_id`, `due_at`, `discount_percent? (0‑100)`, `items: List[InvoiceItemCreate]` |
| `InvoiceItemRead` | `id`, `product_id?`, `description`, `quantity`, `unit_price`, `line_total` |
| `InvoiceRead` | `id`, `status`, `issued_at`, `due_at`, `discount_percent`, `tax_percent`, `total`, `items: List[InvoiceItemRead]` |

Custom validators enforce business rules (discount range, description presence, etc.).

---  

## 7. FastAPI Endpoints  

> **All endpoints (except `/tenants`) require the HTTP header `X-Tenant-Id`**.  

| Method | Path | Description | Request Body | Response Model | Status |
|--------|------|-------------|--------------|----------------|--------|
| **Tenant** |
| `POST` | `/tenants` | Create a new tenant (no auth). | `TenantCreate` | `TenantRead` | **201** |
| **Customer** |
| `POST` | `/customers` | Create a customer under the tenant. | `CustomerCreate` | `CustomerRead` | **201** |
| `GET`  | `/customers` | List all customers for the tenant. | — | `List[CustomerRead]` | **200** |
| **Product** |
| `POST` | `/products` | Create a product under the tenant. | `ProductCreate` | `ProductRead` | **201** |
| `GET`  | `/products` | List all products for the tenant. | — | `List[ProductRead]` | **200** |
| **Invoice** |
| `POST` | `/invoices` | Create a draft invoice, compute totals, persist items. | `InvoiceCreate` | `InvoiceRead` | **201** |
| `GET`  | `/invoices/{invoice_id}` | Retrieve a single invoice (tenant‑checked). | — | `InvoiceRead` | **200** |
| `GET`  | `/invoices` | List all invoices for the tenant (optional `status` query). | — | `List[InvoiceRead]` | **200** |
| `PATCH`| `/invoices/{invoice_id}/status` | Transition invoice status (`draft → sent → paid …`). | `{"status":"sent"}` | `InvoiceRead` | **200** |
| `GET`  | `/invoices/{invoice_id}/pdf` | Generate (or fetch cached) PDF. Returns `FileResponse`. | — | PDF file | **200** |
| `POST` | `/invoices/{invoice_id}/send` | Stub endpoint – “send” PDF by e‑mail (logs only). | — | `{detail:"Email sent (stub)"}` | **200** |
| **Health** |
| `GET` | `/health` | Simple liveness probe. | — | `{status:"ok"}` | **200** |

### 7.1 Example: Creating an Invoice  

```bash
curl -X POST http://127.0.0.1:8000/invoices \
  -H "Content-Type: application/json" \
  -H "X-Tenant-Id: 123e4567-e89b-12d3-a456-426614174000" \
  -d '{
        "customer_id":"c9d8c7b6-a5f4-3e2d-1c0b-9a8b7c6d5e4f",
        "due_at":"2024-09-30",
        "discount_percent":5,
        "items":[
          {"product_id":"p1234567-89ab-cdef-0123-456789abcdef"},
          {"description":"Custom consulting", "quantity":2, "unit_price":150}
        ]
      }'
```

The response contains the computed `total` and line‑item details.

---  

## 8. Utility & Helper Functions  

| Function | Purpose |
|----------|---------|
| `get_db()` | FastAPI dependency that yields a thread‑local SQLAlchemy session. |
| `get_tenant_id()` | Extracts `X‑Tenant‑Id` header, raises **400** if missing. |
| `calculate_invoice_totals(invoice)` | Sums line totals, adds tax, subtracts discount → stores rounded `total`. |
| `build_invoice_items(payload_items, tenant_id, db)` | Transforms incoming `InvoiceItemCreate` objects into persisted `InvoiceItem` ORM instances; resolves product references, validates unit price, calculates `line_total`. |
| `render_invoice_pdf(invoice, db, output_path)` | Renders Jinja2 HTML template with invoice data and calls `WeasyPrint` to produce a PDF file. |
| `send_invoice_email(invoice, pdf_path)` | **Stub** – logs the “send” action. Replace with real email logic. |

---  

## 9. PDF Generation (WeasyPrint)  

The PDF generation flow is:

1. **Template** – `invoice_template.html` (inline in `render_invoice_pdf` or external file) uses Jinja2 placeholders (`{{