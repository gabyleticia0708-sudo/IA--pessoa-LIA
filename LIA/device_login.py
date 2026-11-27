import base64
import os
import sqlite3
import time
from contextlib import closing
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from access import consume, issue, start


def encode(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def device_router(connect):
    router = APIRouter(prefix="/api/device")
    origin = os.environ.get("LIA_ORIGIN", "http://localhost:" + os.getenv("PORT","8000")).rstrip("/")
    rp = urlsplit(origin).hostname

    def check_origin(request):
        if request.headers.get("origin") != origin:
            raise HTTPException(400, "Abra a LIA em " + origin + " para usar a chave.")

    def require_recent_password(request):
        if time.time() - request.session.get("password_at",0) >= 180:
            raise HTTPException(403,"Bloqueie a LIA e entre com sua senha para gerenciar a chave.")

    @router.delete("/key")
    def remove(request: Request):
        check_origin(request)
        require_recent_password(request)
        with closing(connect()) as conn, conn:
            conn.execute("DELETE FROM device_key")
        return {"ok":True}

    def current():
        with closing(connect()) as conn:
            return conn.execute("SELECT id,pub,counter FROM device_key WHERE slot=1").fetchone()

    @router.post("/{action}/options")
    def options(action: str, request: Request):
        check_origin(request)
        if action not in ("register","unlock"):
            raise HTTPException(404)
        key = current()
        if action == "register":
            require_recent_password(request)
        if action == "register" and key:
            raise HTTPException(409, "Já existe uma chave cadastrada.")
        if action == "unlock" and not key:
            raise HTTPException(404, "Entre com sua senha e cadastre uma chave.")
        common = {"challenge":encode(issue(connect,request.session,action)),"timeout":120000}
        if action == "unlock":
            return dict(common,rpId=rp,userVerification="required",
                        allowCredentials=[{"type":"public-key","id":encode(key[0])}])
        return dict(common,rp={"id":rp,"name":"LIA"},user={"id":encode(os.urandom(32)),"name":"lia","displayName":"Minha LIA"},
                    pubKeyCredParams=[{"type":"public-key","alg":v} for v in (-7,-257)],
                    attestation="none",authenticatorSelection={"authenticatorAttachment":"platform","userVerification":"required"})

    @router.post("/{action}/finish")
    def finish(action: str, credential: dict, request: Request):
        from webauthn import verify_registration_response, verify_authentication_response
        from webauthn.helpers.exceptions import WebAuthnException
        check_origin(request)
        challenge = consume(connect,request.session,action)
        if not challenge:
            raise HTTPException(400, "Pedido expirado. Tente novamente.")
        checks = dict(credential=credential,expected_origin=origin,expected_rp_id=rp,
                      expected_challenge=challenge,require_user_verification=True)
        try:
            if action == "register":
                require_recent_password(request)
                result = verify_registration_response(**checks)
                with closing(connect()) as conn, conn:
                    conn.execute("INSERT INTO device_key VALUES (1,?,?,?)",
                                 (result.credential_id,result.credential_public_key,result.sign_count))
            elif action == "unlock":
                key = current()
                if not key or credential.get("id") != encode(key[0]):
                    raise HTTPException(403, "Chave desconhecida.")
                result = verify_authentication_response(**checks,credential_public_key=key[1],credential_current_sign_count=key[2])
                with closing(connect()) as conn, conn:
                    if not conn.execute("UPDATE device_key SET counter=? WHERE slot=1 AND id=? AND counter=?",
                                        (result.new_sign_count,key[0],key[2])).rowcount:
                        raise HTTPException(409, "A chave mudou. Tente novamente.")
                start(connect,request.session)
            else:
                raise HTTPException(404)
        except (WebAuthnException, ValueError, TypeError, KeyError, sqlite3.IntegrityError):
            raise HTTPException(400, "Não foi possível validar a chave do dispositivo.")
        return {"ok": True}
    return router
