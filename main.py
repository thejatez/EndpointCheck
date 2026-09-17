import json
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import engine, Base, get_db
from models import Endpoint, CheckLog
from schemas import (
    EndpointCreate,
    EndpointResponse,
    CheckLogResponse,
    MonitoringSummary,
)
from endpoint_service import run_all_checks


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="EndpointCheck",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.post(
    "/api/endpoints",
    response_model=EndpointResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Endpoints"],
)
def create_endpoint(endpoint_in: EndpointCreate, db: Session = Depends(get_db)):
    payload_str = None
    if endpoint_in.payload is not None:
        if isinstance(endpoint_in.payload, (dict, list)):
            payload_str = json.dumps(endpoint_in.payload)
        else:
            payload_str = str(endpoint_in.payload)

    db_endpoint = Endpoint(
        url=endpoint_in.url,
        method=endpoint_in.method,
        payload=payload_str
    )
    db.add(db_endpoint)
    db.commit()
    db.refresh(db_endpoint)
    return db_endpoint


@app.get(
    "/api/endpoints",
    response_model=List[EndpointResponse],
    tags=["Endpoints"],
)
def get_endpoints(db: Session = Depends(get_db)):
    return db.query(Endpoint).order_by(Endpoint.id.asc()).all()


@app.delete(
    "/api/endpoints/{endpoint_id}",
    tags=["Endpoints"],
)
def delete_endpoint(endpoint_id: int, db: Session = Depends(get_db)):
    endpoint = db.query(Endpoint).filter(Endpoint.id == endpoint_id).first()
    if not endpoint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Endpoint with id {endpoint_id} not found"
        )
    db.delete(endpoint)
    db.commit()
    return {"message": f"Endpoint {endpoint_id} deleted successfully", "id": endpoint_id}


@app.post(
    "/api/checks/run",
    response_model=List[CheckLogResponse],
    tags=["Checks"],
)
def trigger_checks(db: Session = Depends(get_db)):
    return run_all_checks(db)


@app.get(
    "/api/checks/history",
    response_model=List[CheckLogResponse],
    tags=["Checks"],
)
def get_check_history(
    limit: int = Query(default=50, ge=1, le=1000),
    endpoint_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    query = db.query(CheckLog)
    if endpoint_id is not None:
        query = query.filter(CheckLog.endpoint_id == endpoint_id)
    return query.order_by(CheckLog.checked_at.desc(), CheckLog.id.desc()).limit(limit).all()


@app.get(
    "/api/checks/summary",
    response_model=MonitoringSummary,
    tags=["Checks"],
)
def get_check_summary(db: Session = Depends(get_db)):
    total_checks = db.query(CheckLog).count()
    passed = db.query(CheckLog).filter(CheckLog.result == "PASS").count()
    failed = db.query(CheckLog).filter(CheckLog.result == "FAIL").count()

    pass_rate = f"{(passed / total_checks * 100):.2f}%" if total_checks > 0 else "0%"

    avg_val = db.query(func.avg(CheckLog.response_time_ms)).filter(CheckLog.response_time_ms.isnot(None)).scalar()
    avg_latency_ms = round(float(avg_val), 2) if avg_val is not None else 0.0

    return MonitoringSummary(
        total_checks=total_checks,
        passed=passed,
        failed=failed,
        pass_rate=pass_rate,
        avg_latency_ms=avg_latency_ms
    )
