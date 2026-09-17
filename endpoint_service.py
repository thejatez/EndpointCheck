import json
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import requests
from sqlalchemy.orm import Session
from models import Endpoint, CheckLog


def check_endpoint(
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    payload: Any = None,
    timeout: int = 10
) -> Dict[str, Any]:
    start_time = time.time()
    formatted_method = method.upper() if method else "GET"
    req_headers = headers or {"Content-Type": "application/json"}

    req_json = None
    req_data = None
    if payload:
        if isinstance(payload, (dict, list)):
            req_json = payload
        elif isinstance(payload, str):
            try:
                req_json = json.loads(payload)
            except Exception:
                req_data = payload
        else:
            req_data = payload

    try:
        response = requests.request(
            method=formatted_method,
            url=url,
            headers=req_headers,
            json=req_json,
            data=req_data,
            timeout=timeout
        )
        elapsed = round((time.time() - start_time) * 1000, 2)
        return {
            "url": url,
            "method": formatted_method,
            "status_code": response.status_code,
            "response_time_ms": elapsed,
            "result": "PASS" if response.status_code < 400 else "FAIL",
            "error": None
        }
    except requests.exceptions.ConnectionError:
        return {
            "url": url,
            "method": formatted_method,
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": "Connection Error"
        }
    except requests.exceptions.Timeout:
        return {
            "url": url,
            "method": formatted_method,
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": "Timeout"
        }
    except Exception as e:
        return {
            "url": url,
            "method": formatted_method,
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": str(e)
        }


def run_check_for_endpoint(db: Session, endpoint: Endpoint) -> CheckLog:
    check_result = check_endpoint(
        method=endpoint.method,
        url=endpoint.url,
        payload=endpoint.payload
    )

    log = CheckLog(
        endpoint_id=endpoint.id,
        status_code=check_result["status_code"],
        response_time_ms=check_result["response_time_ms"],
        result=check_result["result"],
        error=check_result["error"],
        checked_at=datetime.now(timezone.utc)
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def run_all_checks(db: Session) -> List[CheckLog]:
    endpoints = db.query(Endpoint).all()
    logs = []
    for ep in endpoints:
        log = run_check_for_endpoint(db, ep)
        logs.append(log)
    return logs
