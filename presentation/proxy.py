"""Confianza explícita en las cabeceras X-Forwarded-* de un proxy inverso."""
from __future__ import annotations

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

NOMBRE_VARIABLE = "NUM_PROXIES_CONFIABLES"


class ProxyInverso:
    """Hace que Flask vea la IP y el esquema (http/https) del CLIENTE real y
    no los del proxy que tiene delante (Azure App Service, Nginx, ...).

    Lo necesitan dos medidas de seguridad de la app:
      * el rate limiter, que cuenta intentos por `request.remote_addr`;
      * HSTS, que solo se envía si `request.is_secure`.

    `saltos_confiables` es cuántos proxies PROPIOS hay entre internet y la
    app. Con 0 (por defecto) no se confía en ninguna cabecera X-Forwarded-*,
    porque sin proxy real las escribe el propio cliente y podría falsificar
    su IP para esquivar el rate limit. Con N se toma el valor que agregó el
    N-ésimo proxy desde la derecha, ignorando lo que el cliente haya
    antepuesto.

    Para fijar N: cuenta los proxies que administras. En Azure App Service
    suele ser 1. Después de desplegar, confirma que `request.remote_addr`
    muestre la IP del cliente y no la del proxy ni una con puerto (algunas
    plataformas agregan ":puerto" a la IP; si pasa, el rate limiter debe
    normalizarla).
    """

    def __init__(self, saltos_confiables: int) -> None:
        es_entero = isinstance(saltos_confiables, int) and not isinstance(saltos_confiables, bool)
        if not es_entero or saltos_confiables < 0:
            raise ValueError(
                f"{NOMBRE_VARIABLE} debe ser un entero mayor o igual a 0; "
                f"se recibió: {saltos_confiables!r}"
            )
        self._saltos = saltos_confiables

    @classmethod
    def desde_texto(cls, texto: str | None) -> "ProxyInverso":
        """Crea la instancia desde el valor crudo de la variable de entorno.
        Vacío o ausente equivale a 0 (no confiar en ningún proxy)."""
        limpio = (texto or "").strip()
        if not limpio:
            return cls(0)
        try:
            return cls(int(limpio))
        except ValueError:
            raise ValueError(
                f"{NOMBRE_VARIABLE} debe ser un entero mayor o igual a 0; se recibió: {texto!r}"
            ) from None

    def aplicar(self, app: Flask) -> None:
        if self._saltos == 0:
            return
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=self._saltos, x_proto=self._saltos)
