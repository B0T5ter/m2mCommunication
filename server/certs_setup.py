import datetime
import ipaddress
import os
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

SERVER_DIR = Path(__file__).resolve().parent
CERTS_DIR = SERVER_DIR / "certs"
CA_KEY_PATH = CERTS_DIR / "ca.key"
CA_CERT_PATH = CERTS_DIR / "ca.crt"
SERVER_KEY_PATH = CERTS_DIR / "server.key"
SERVER_CERT_PATH = CERTS_DIR / "server.crt"


def _save_private_key(key, path: Path) -> None:
  """Zapisuje klucz prywatny na dysk i nadaje mu uprawnienia chmod 600."""
  with open(path, "wb") as f:
    f.write(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
  os.chmod(path, 0o600)


def _generate_ca() -> tuple:
  """Generuje główne CA (ca.key i ca.crt)."""
  now = datetime.datetime.now(datetime.timezone.utc)
  ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096)

  ca_subject = x509.Name([
      x509.NameAttribute(NameOID.COUNTRY_NAME, "PL"),
      x509.NameAttribute(NameOID.COMMON_NAME, "Moje-IoT-CA"),
  ])

  ca_cert = (
      x509.CertificateBuilder()
      .subject_name(ca_subject)
      .issuer_name(ca_subject)
      .public_key(ca_key.public_key())
      .serial_number(x509.random_serial_number())
      .not_valid_before(now)
      .not_valid_after(now + datetime.timedelta(days=3650))  # 10 lat
      .add_extension(
          x509.BasicConstraints(ca=True, path_length=None), critical=True
      )
      .add_extension(
          x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
          critical=False,
      )
      .add_extension(
          x509.KeyUsage(
              digital_signature=False,
              content_commitment=False,
              key_encipherment=False,
              data_encipherment=False,
              key_agreement=False,
              key_cert_sign=True,
              crl_sign=True,
              encipher_only=False,
              decipher_only=False,
          ),
          critical=True,
      )
      .sign(ca_key, hashes.SHA256())
  )

  _save_private_key(ca_key, CA_KEY_PATH)
  with open(CA_CERT_PATH, "wb") as f:
    f.write(ca_cert.public_bytes(serialization.Encoding.PEM))

  print(f"[INFO] Wygenerowano nowe CA: {CA_CERT_PATH}")
  return ca_key, ca_cert


def _load_ca() -> tuple:
  """Wczytuje istniejące pliki ca.key i ca.crt z dysku."""
  with open(CA_KEY_PATH, "rb") as f:
    ca_key = serialization.load_pem_private_key(f.read(), password=None)
  with open(CA_CERT_PATH, "rb") as f:
    ca_cert = x509.load_pem_x509_certificate(f.read())
  return ca_key, ca_cert


def _generate_server_cert(
    ca_key, ca_cert, server_ip: str = "10.1.1.50"
) -> None:
  """Generuje server.key oraz server.crt podpisany przez CA."""
  now = datetime.datetime.now(datetime.timezone.utc)
  server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

  server_subject = x509.Name([
      x509.NameAttribute(NameOID.COUNTRY_NAME, "PL"),
      x509.NameAttribute(NameOID.COMMON_NAME, server_ip),
  ])

  server_cert = (
      x509.CertificateBuilder()
      .subject_name(server_subject)
      .issuer_name(ca_cert.subject)
      .public_key(server_key.public_key())
      .serial_number(x509.random_serial_number())
      .not_valid_before(now)
      .not_valid_after(now + datetime.timedelta(days=365))  # 1 rok
      .add_extension(
          x509.BasicConstraints(ca=False, path_length=None), critical=True
      )
      .add_extension(
          x509.SubjectKeyIdentifier.from_public_key(server_key.public_key()),
          critical=False,
      )
      .add_extension(
          x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
          critical=False,
      )
      .add_extension(
          x509.SubjectAlternativeName([
              x509.IPAddress(ipaddress.ip_address(server_ip)),
              x509.DNSName("localhost"),
          ]),
          critical=False,
      )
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
          x509.ExtendedKeyUsage([
              x509.oid.ExtendedKeyUsageOID.SERVER_AUTH,
          ]),
          critical=False,
      )
      .sign(ca_key, hashes.SHA256())
  )

  _save_private_key(server_key, SERVER_KEY_PATH)
  with open(SERVER_CERT_PATH, "wb") as f:
    f.write(server_cert.public_bytes(serialization.Encoding.PEM))

  print(
      f"[INFO] Wygenerowano certyfikat serwera dla {server_ip}:"
      f" {SERVER_CERT_PATH}"
  )


def _has_extension(cert, extension_type) -> bool:
  try:
    cert.extensions.get_extension_for_class(extension_type)
    return True
  except x509.ExtensionNotFound:
    return False


def ensure_server_certs(server_ip: str = "10.1.1.50") -> None:
  """Sprawdza obecność certyfikatów CA i serwera; generuje brakujące."""
  CERTS_DIR.mkdir(parents=True, exist_ok=True)

  ca_needs_generation = not (CA_KEY_PATH.exists() and CA_CERT_PATH.exists())
  if not ca_needs_generation:
    ca_key, ca_cert = _load_ca()
    ca_needs_generation = not all([
        _has_extension(ca_cert, x509.SubjectKeyIdentifier),
        _has_extension(ca_cert, x509.KeyUsage),
    ])

  if ca_needs_generation:
    ca_key, ca_cert = _generate_ca()
  else:
    print("[OK] Znaleziono istniejące certyfikaty CA.")

  server_needs_generation = not (
      SERVER_KEY_PATH.exists() and SERVER_CERT_PATH.exists()
  )
  if not server_needs_generation:
    with open(SERVER_CERT_PATH, "rb") as f:
      server_cert = x509.load_pem_x509_certificate(f.read())
    server_needs_generation = not all([
        _has_extension(server_cert, x509.SubjectKeyIdentifier),
        _has_extension(server_cert, x509.AuthorityKeyIdentifier),
        _has_extension(server_cert, x509.SubjectAlternativeName),
        _has_extension(server_cert, x509.KeyUsage),
        _has_extension(server_cert, x509.ExtendedKeyUsage),
    ])

  if ca_needs_generation:
    server_needs_generation = True

  if ca_needs_generation or server_needs_generation:
    _generate_server_cert(ca_key, ca_cert, server_ip=server_ip)
  else:
    print("[OK] Znaleziono istniejące certyfikaty serwera.")


if __name__ == "__main__":
  ensure_server_certs(server_ip="10.1.1.50")