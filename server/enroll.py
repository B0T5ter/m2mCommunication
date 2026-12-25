import hashlib
import json
import secrets
import subprocess
import tempfile
from pathlib import Path

CA_CERT_PATH = Path("certs/ca.crt")


def send_enrollment(
    client_host: str,
    client_user: str = "filip",
    remote_dir: str = "~/m2mCommunication/client/certs",
):
    plain_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plain_token.encode("utf-8")).hexdigest()

    print(f"[INFO] Token (plain): {plain_token}")
    print(f"[INFO] Token (hash):  {token_hash}")

    token_store = Path("certs/enrollment_tokens.json")
    tokens = {}
    if token_store.is_file():
        tokens = json.loads(token_store.read_text(encoding="utf-8"))
    tokens[token_hash] = {
        "used": False,
        "device_id": None,
    }
    temporary_store = token_store.with_suffix(".json.tmp")
    temporary_store.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    temporary_store.replace(token_store)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as tmp:
        tmp.write(plain_token)
        tmp_token_path = Path(tmp.name)

    try:
        ssh_target = f"{client_user}@{client_host}"
        scp_target = f"{ssh_target}:{remote_dir}/"

        subprocess.run(
            ["ssh", ssh_target, f"mkdir -p {remote_dir}"],
            check=True,
        )
        subprocess.run(["scp", str(CA_CERT_PATH), scp_target], check=True)
        subprocess.run(
            ["scp", str(tmp_token_path), f"{scp_target}enrollment.token"],
            check=True,
        )
        subprocess.run(
            ["ssh", ssh_target, f"chmod 600 {remote_dir}/enrollment.token"],
            check=True,
        )

        print(f"[OK] Wysłano ca.crt i enrollment.token na {ssh_target}")
    finally:
        tmp_token_path.unlink(missing_ok=True)


if __name__ == "__main__":
    send_enrollment(
        client_host="10.1.1.110",
        client_user="filip",
    )