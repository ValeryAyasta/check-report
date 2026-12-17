"""Traducción de errores HTTP del framework a la respuesta JSON de la API.

Contrato único de error en toda la API:  { ok: false, error: str, codigo: str }
"""
from __future__ import annotations

import logging

from flask import Flask, current_app, jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)

_BYTES_POR_MB = 1024 * 1024


class ManejadorDeErroresHttp:
    """Convierte cualquier `HTTPException` (413, 404, 405, ...) en JSON,
    conservando su código HTTP y sus cabeceras (`Allow` en un 405,
    `Retry-After` en un 429, ...).

    Un error HTTP del framework NO es un bug de la aplicación: no debe
    generar un `error_id` ni un traceback en el log.
    """

    CODIGO_ARCHIVO_DEMASIADO_GRANDE = "ARCHIVO_DEMASIADO_GRANDE"

    _MENSAJES = {
        404: "La página que buscas no existe.",
        405: "Este método no está permitido para esta dirección.",
    }
    _CABECERAS_QUE_NO_SE_COPIAN = {"content-type", "content-length"}

    def registrar(self, app: Flask) -> None:
        app.register_error_handler(HTTPException, self._responder)

    def _responder(self, error: HTTPException):
        estado = error.code or 500
        logger.info("Respuesta HTTP %s del framework", estado)

        if estado == 413:
            codigo = self.CODIGO_ARCHIVO_DEMASIADO_GRANDE
            mensaje = self._mensaje_archivo_demasiado_grande()
        else:
            codigo = f"HTTP_{estado}"
            mensaje = self._MENSAJES.get(
                estado, f"No se pudo procesar la solicitud (HTTP {estado})."
            )

        respuesta = jsonify(ok=False, error=mensaje, codigo=codigo)
        respuesta.status_code = estado
        for nombre, valor in error.get_headers():
            if nombre.lower() not in self._CABECERAS_QUE_NO_SE_COPIAN:
                respuesta.headers[nombre] = valor
        return respuesta

    @staticmethod
    def _mensaje_archivo_demasiado_grande() -> str:
        limite_mb = round(current_app.config["MAX_CONTENT_LENGTH"] / _BYTES_POR_MB, 1)
        return (
            f"Los archivos subidos superan el tamaño máximo permitido ({limite_mb:g} MB "
            "en total). Sube archivos más livianos e inténtalo de nuevo."
        )
