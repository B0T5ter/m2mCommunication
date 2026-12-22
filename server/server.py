from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class DaneZVM(BaseModel):
    host: str
    cpu_usage: float
    status: str


@app.post("/enroll")
def enroll():
    pass

@app.post("/data")
def data(data: DaneZVM):
    print(f"Otrzymano z {data.host}: CPU {data.cpu_usage}%, status: {data.status}")
    return {"wiadomosc": "Dane odebrane poprawnie"}

@app.post('/renew')
def renew():
    pass