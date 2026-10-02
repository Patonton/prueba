import os
import secrets

clave = secrets.token_hex(32)

api_key = secrets.token_urlsafe(32)

print("clave Hex 64bits", clave)

print("clave urlsafe 64bits", api_key)