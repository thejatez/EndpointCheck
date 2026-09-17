from datetime import datetime
from typing import Optional, Any, Dict, Union
from pydantic import BaseModel, ConfigDict, field_validator


class EndpointCreate(BaseModel):
    url: str
    method: str = "GET"
    payload: Optional[Union[Dict[str, Any], str]] = None

    @field_validator("method")
    @classmethod
    def normalize_method(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
            raise ValueError(f"Unsupported HTTP method: {v}")
        return v

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class EndpointResponse(BaseModel):
    id: int
    url: str
    method: str
    payload: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CheckLogResponse(BaseModel):
    id: int
    endpoint_id: int
    status_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    result: str
    error: Optional[str] = None
    checked_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MonitoringSummary(BaseModel):
    total_checks: int
    passed: int
    failed: int
    pass_rate: str
    avg_latency_ms: float
