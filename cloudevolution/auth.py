"""Google-issued OIDC verification with explicit audience and subject allowlist."""
import os,secrets

def authorized(header):
    if not header.startswith("Bearer "):
        return False
    presented=header[7:]
    if len(presented)>8192:
        return False
    audience=os.getenv("CE_OIDC_AUDIENCE")
    if audience:
        allowed=set(filter(None,os.getenv("CE_OIDC_SUBJECTS","").split(",")))
        if not allowed:
            return False
        try:
            from google.oauth2 import id_token
            from google.auth.transport.requests import Request
            info=id_token.verify_oauth2_token(presented,Request(),audience)
            return info.get("sub") in allowed
        except Exception:
            return False
    token=os.getenv("CLOUDEVOLUTION_TOKEN","")
    return len(token)>=32 and secrets.compare_digest(presented.encode(),token.encode())
