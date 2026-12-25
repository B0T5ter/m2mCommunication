import os
import time
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import requests

DEVICE_ID = "sensor-01"
ENROLL_URL = "https://10.1.1.199:8443/enroll"
DATA_URL = "https://10.1.1.199:8444/data"
CERT_DIR = Path(__file__).resolve().parent / "certs"

payload = {
    "host": DEVICE_ID,
    "cpu_usage": 23.5,
    "status": "ok",
}


def enrolled() -> bool:
    required_files = ("ca.crt", f"{DEVICE_ID}.crt", f"{DEVICE_ID}.key")
    missing_files = [name for name in required_files if not (CERT_DIR / name).is_file()]

    if missing_files:
        print("Brak wymaganych plików:", ", ".join(missing_files))
        return False
    return True


def generate_key_and_csr(key_path: Path) -> str:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    with open(key_path, "wb") as f:
        f.write(
            private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
    os.chmod(key_path, 0o600)

    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(
            x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "PL"),
                x509.NameAttribute(NameOID.COMMON_NAME, DEVICE_ID),
            ])
        )
        .sign(private_key, hashes.SHA256())
    )
    return csr.public_bytes(serialization.Encoding.PEM).decode("utf-8")


def enroll() -> bool:
    CERT_DIR.mkdir(parents=True, exist_ok=True)
    ca_cert = CERT_DIR / "ca.crt"
    token_file = CERT_DIR / "enrollment.token"
    client_key = CERT_DIR / f"{DEVICE_ID}.key"
    client_cert = CERT_DIR / f"{DEVICE_ID}.crt"

    if not ca_cert.is_file() or not token_file.is_file():
        print("Oczekiwanie na ca.crt i enrollment.token...")
        return False

    token = token_file.read_text(encoding="utf-8").strip()
    csr_pem = generate_key_and_csr(client_key)

    try:
        response = requests.post(
            ENROLL_URL,
            json={
                "device_id": DEVICE_ID,
                "token": token,
                "csr_pem": csr_pem,
            },
            verify=str(ca_cert),
            timeout=10,
        )
        response.raise_for_status()
        try:
            response_data = response.json()
        except requests.exceptions.JSONDecodeError:
            print(f"Rejestracja nieudana: serwer zwrócił niepoprawny JSON ({response.status_code})")
            client_key.unlink(missing_ok=True)
            return False

        certificate_pem = (
            response_data.get("certificate_pem")
            if isinstance(response_data, dict)
            else None
        )
        if not certificate_pem:
            print(
                "Rejestracja nieudana:"
                f" status={response.status_code}, odpowiedź={response_data!r}"
            )
            client_key.unlink(missing_ok=True)
            return False
        client_cert.write_text(certificate_pem, encoding="utf-8")
    except requests.exceptions.RequestException as exc:
        client_key.unlink(missing_ok=True)
        print(f"Rejestracja nieudana: {exc}")
        return False

    token_file.unlink(missing_ok=True)
    print(f"Zarejestrowano urządzenie: {DEVICE_ID}")
    return True


def main():
    while not enrolled():
        if not enroll():
            time.sleep(5)

    print("test na boga")
    response = requests.post(
        DATA_URL,
        json=payload,
        verify=str(CERT_DIR / "ca.crt"),
        cert=(str(CERT_DIR / f"{DEVICE_ID}.crt"), str(CERT_DIR / f"{DEVICE_ID}.key")),
        timeout=10,
    )

    print("Kod odpowiedzi:", response.status_code)
    print("Odpowiedź serwera:", response.json())


if __name__ == "__main__":
    main()