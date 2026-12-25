from pydantic import BaseModel

class DaneZVM(BaseModel):
    host: str
    cpu_usage: float
    status: str