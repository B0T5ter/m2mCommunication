from pydantic import BaseModel


class EnrollmentRequest(BaseModel):
    device_id: str
    token: str
    csr_pem: str


class DaneZVM(BaseModel):
    host: str
    cpu_usage: float
    status: str