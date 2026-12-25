import ssl
import multiprocessing
from pathlib import Path

from certs_setup import ensure_server_certs
import uvicorn


SERVER_DIR = Path(__file__).resolve().parent


def run_https_server(port: int, cert_reqs: int) -> None:
  uvicorn.run(
      "server:app",
      host="0.0.0.0",
      port=port,
      ssl_certfile=str(SERVER_DIR / "certs/server.crt"),
      ssl_keyfile=str(SERVER_DIR / "certs/server.key"),
      ssl_ca_certs=str(SERVER_DIR / "certs/ca.crt"),
      ssl_cert_reqs=cert_reqs,
  )


if __name__ == "__main__":
  ensure_server_certs(server_ip="10.1.1.199")

  servers = [
      multiprocessing.Process(
          target=run_https_server,
          args=(8443, ssl.CERT_NONE),
          name="enrollment-8443",
      ),
      multiprocessing.Process(
          target=run_https_server,
          args=(8444, ssl.CERT_REQUIRED),
          name="data-8444",
      ),
  ]

  try:
    for server in servers:
      server.start()

    for server in servers:
      server.join()
  except KeyboardInterrupt:
    for server in servers:
      if server.is_alive():
        server.terminate()
    for server in servers:
      server.join()