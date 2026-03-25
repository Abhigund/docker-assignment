import os
import requests
import dlt
from datetime import datetime
from decimal import Decimal
from sqlalchemy.orm import Session

FLASK_BASE_URL = os.getenv("FLASK_BASE_URL", "http://mock-server:5000")

def parse_customer(raw: dict) -> dict:
    """Parse and coerce raw customer dict into DB-safe types."""
    dob = raw.get("date_of_birth")
    if dob and isinstance(dob, str):
        dob = datetime.fromisoformat(f"{dob}T00:00:00")

    created_at = raw.get("created_at")
    if created_at and isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)

    balance = raw.get("account_balance")
    if balance is not None:
        balance = Decimal(str(balance))

    return {
        "customer_id": raw["customer_id"],
        "first_name": raw["first_name"],
        "last_name": raw["last_name"],
        "email": raw["email"],
        "phone": raw.get("phone"),
        "address": raw.get("address"),
        "date_of_birth": dob,
        "account_balance": balance,
        "created_at": created_at,
    }

def fetch_all_customers() -> list[dict]:
    """Fetch all customers from Flask mock server, handling pagination."""
    all_customers = []
    page = 1
    limit = 10
    while True:
        response = requests.get(
            f"{FLASK_BASE_URL}/api/customers",
            params={"page": page, "limit": limit},
            timeout=10
        )
        response.raise_for_status()
        payload = response.json()
        
        data = payload.get("data", [])
        if not data:
            break
            
        all_customers.extend(data)
        
        total = payload.get("total", 0)
        if len(all_customers) >= total:
            break
            
        page += 1
        
    return all_customers

def run_ingestion(db: Session = None) -> int:
    """Implement dlt pipeline for fetching and upserting data."""
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/customer_db")
    
    raw_customers = fetch_all_customers()
    if not raw_customers:
        return 0
        
    customers = [parse_customer(c) for c in raw_customers]
    
    pipeline = dlt.pipeline(
        pipeline_name="customer_ingest_pipeline",
        destination=dlt.destinations.postgres(db_url),
        dataset_name="public"
    )
    
    pipeline.run(
        customers, 
        table_name="customers", 
        write_disposition="merge", 
        primary_key="customer_id",
        columns={
            "customer_id": {"data_type": "text"},
            "first_name": {"data_type": "text"},
            "last_name": {"data_type": "text"},
            "email": {"data_type": "text"},
            "phone": {"data_type": "text"},
            "address": {"data_type": "text"},
            "date_of_birth": {"data_type": "timestamp"},
            "account_balance": {"data_type": "decimal"},
            "created_at": {"data_type": "timestamp"}
        }
    )
    
    if db:
        from models.customer import Customer
        return db.query(Customer).count()
    return len(customers)
