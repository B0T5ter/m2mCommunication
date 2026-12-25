import ssl
from pathlib import Path

from certs_setup import ensure_server_certs
import uvicorn


SERVER_DIR = Path(__file__).resolve().parent


if __name__ == "__main__":
  ensure_server_certs(server_ip="10.1.1.199")

  uvicorn.run(
      "server:app",
      host="0.0.0.0",
      port=8444,
      ssl_certfile=str(SERVER_DIR / "certs/server.crt"),
      ssl_keyfile=str(SERVER_DIR / "certs/server.key"),
      ssl_ca_certs=str(SERVER_DIR / "certs/ca.crt"),
      ssl_cert_reqs=ssl.CERT_REQUIRED,
  )