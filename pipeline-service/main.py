from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from contextlib import asynccontextmanager

from database import get_db, init_db
from models.customer import Customer
from services.ingestion import run_ingestion
import schemas


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init_db()
    yield


app = FastAPI(
    title="Customer Data Pipeline",
    description="FastAPI service that ingests customer data from Flask mock server into PostgreSQL",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/api/health")
def health():
    return {"status": "healthy", "service": "pipeline-service"}


@app.post("/api/ingest")
def ingest(db: Session = Depends(get_db)):
    """Fetch all customers from Flask mock server and upsert into PostgreSQL."""
    try:
        records_processed = run_ingestion(db)
        return {"status": "success", "records_processed": records_processed}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@app.get("/api/customers", response_model=schemas.PaginatedCustomerResponse)
def get_customers(
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=10, ge=1, le=100, description="Records per page"),
    db: Session = Depends(get_db)
):
    """Return paginated list of customers from the database."""
    total = db.query(func.count(Customer.customer_id)).scalar()
    offset = (page - 1) * limit
    customers = db.query(Customer).offset(offset).limit(limit).all()

    return {
        "data": customers,
        "total": total,
        "page": page,
        "limit": limit
    }


@app.get("/api/customers/{customer_id}", response_model=schemas.SingleCustomerResponse)
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    """Return a single customer by ID."""
    customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' not found")

    return {"data": customer}
