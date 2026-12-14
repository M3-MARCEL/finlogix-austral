"""LogixPay-API - API REST de Liquidacion y Trazabilidad de Carga (FinLogix Austral SpA).

Ninguna credencial vive en el codigo ni en la imagen: se leen en tiempo de ejecucion
desde AWS Secrets Manager usando el rol IAM de la instancia (NIST IA-5, AC-6).
"""
import hmac
import logging
import os
import time

import boto3
import jwt
from flask import Flask, jsonify, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("logixpay")

REGION = os.environ.get("AWS_REGION", "us-east-1")
CREDS_SECRET_ID = os.environ.get("CREDS_SECRET_ID", "")
JWT_SECRET_ID = os.environ.get("JWT_SECRET_ID", "")
INSTANCE_ID = os.environ.get("INSTANCE_ID", "desconocida")
AZ = os.environ.get("AZ", "desconocida")
TOKEN_TTL = 900  # 15 minutos (AC-12 / control de sesiones)
CACHE_TTL = 300  # 5 minutos: permite rotar secretos sin redeploy

_cache = {}


def get_secret(secret_id):
    """Lee un secreto con cache corta. Cada lectura real queda auditada en CloudTrail."""
    now = time.time()
    hit = _cache.get(secret_id)
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]
    client = boto3.client("secretsmanager", region_name=REGION)
    value = client.get_secret_value(SecretId=secret_id)["SecretString"]
    _cache[secret_id] = (now, value)
    return value


def load_credentials():
    import json

    data = json.loads(get_secret(CREDS_SECRET_ID))
    return data["username"], data["password"]


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


@app.get("/health")
def health():
    return jsonify(status="ok", service="logixpay-api", instance=INSTANCE_ID, az=AZ)


@app.post("/api/v1/auth/login")
def login():
    body = request.get_json(silent=True) or {}
    user = str(body.get("username", ""))
    pwd = str(body.get("password", ""))
    try:
        valid_user, valid_pwd = load_credentials()
    except Exception:  # noqa: BLE001
        log.exception("No fue posible leer el secreto de credenciales")
        return jsonify(error="servicio_no_disponible"), 503

    ok_user = hmac.compare_digest(user.encode(), valid_user.encode())
    ok_pwd = hmac.compare_digest(pwd.encode(), valid_pwd.encode())
    if not (ok_user and ok_pwd):
        log.warning("Login fallido desde %s", request.headers.get("X-Forwarded-For", request.remote_addr))
        return jsonify(error="credenciales_invalidas"), 401

    now = int(time.time())
    token = jwt.encode(
        {"sub": user, "iss": "logixpay-api", "iat": now, "exp": now + TOKEN_TTL},
        get_secret(JWT_SECRET_ID),
        algorithm="HS256",
    )
    log.info("Login exitoso para %s", user)
    return jsonify(access_token=token, token_type="Bearer", expires_in=TOKEN_TTL)


def authenticated():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        return jwt.decode(
            header[7:], get_secret(JWT_SECRET_ID), algorithms=["HS256"], issuer="logixpay-api"
        )
    except jwt.PyJWTError:
        return None


@app.get("/api/v1/liquidaciones")
def liquidaciones():
    claims = authenticated()
    if not claims:
        return jsonify(error="no_autorizado"), 401
    # Datos sinteticos de demostracion (sin informacion real de terceros).
    data = [
        {"guia": "GD-2026-000124", "transportista": "Transportes Araucanía Ltda.", "monto_clp": 1_850_000, "estado": "AUTORIZADA"},
        {"guia": "GD-2026-000125", "transportista": "Fletes del Sur SpA", "monto_clp": 940_500, "estado": "PENDIENTE"},
        {"guia": "GD-2026-000126", "transportista": "Carga Austral S.A.", "monto_clp": 2_310_000, "estado": "PAGADA"},
    ]
    return jsonify(usuario=claims["sub"], atendido_por=INSTANCE_ID, az=AZ, liquidaciones=data)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
