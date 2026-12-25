import datetime
import hashlib
import json
import re
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from fastapi import FastAPI, HTTPException

from models import DaneZVM, EnrollmentRequest

app = FastAPI()

SERVER_DIR = Path(__file__).resolve().parent
CERTS_DIR = SERVER_DIR / "certs"
TOKEN_STORE = CERTS_DIR / "enrollment_tokens.json"


def _load_tokens() -> dict:
    if not TOKEN_STORE.is_file():
        return {}
    try:
        return json.loads(TOKEN_STORE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise HTTPException(status_code=500, detail="Enrollment token store is invalid") from exc


def _save_tokens(tokens: dict) -> None:
    temporary = TOKEN_STORE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    temporary.replace(TOKEN_STORE)


def _sign_client_certificate(csr_pem: str, device_id: str) -> str:
    try:
        csr = x509.load_pem_x509_csr(csr_pem.encode("utf-8"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid CSR") from exc

    if not csr.is_signature_valid:
        raise HTTPException(status_code=400, detail="Invalid CSR signature")

    common_names = csr.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    if len(common_names) != 1 or common_names[0].value != device_id:
        raise HTTPException(status_code=400, detail="CSR common name does not match device_id")

    with open(CERTS_DIR / "ca.crt", "rb") as f:
        ca_cert = x509.load_pem_x509_certificate(f.read())
    with open(CERTS_DIR / "ca.key", "rb") as f:
        ca_key = serialization.load_pem_private_key(f.read(), password=None)

    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(csr.subject)
        .issuer_name(ca_cert.subject)
        .public_key(csr.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(csr.public_key()),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    return certificate.public_bytes(serialization.Encoding.PEM).decode("utf-8")


@app.post("/enroll")
def enroll(request: EnrollmentRequest):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", request.device_id):
        raise HTTPException(status_code=400, detail="Invalid device_id")

    token_hash = hashlib.sha256(request.token.encode("utf-8")).hexdigest()
    tokens = _load_tokens()
    token_entry = tokens.get(token_hash)
    if token_entry is None:
        raise HTTPException(status_code=401, detail="Invalid enrollment token")
    if token_entry.get("used"):
        raise HTTPException(status_code=409, detail="Enrollment token already used")

    certificate_pem = _sign_client_certificate(request.csr_pem, request.device_id)
    token_entry["used"] = True
    token_entry["device_id"] = request.device_id
    _save_tokens(tokens)
    return {"certificate_pem": certificate_pem}


@app.post("/data")
def data(data: DaneZVM):
    print(f"Otrzymano z {data.host}: CPU {data.cpu_usage}%, status: {data.status}")
    return {"wiadomosc": "Dane odebrane poprawnie"}


@app.post("/renew")
def renew():
    pass
