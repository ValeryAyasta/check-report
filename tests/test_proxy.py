"""Tests de presentation/proxy.py: confianza en las cabeceras X-Forwarded-*.

Detrás de un proxy inverso (Azure App Service, Nginx...), la app solo ve la IP
y el esquema del PROXY. Sin ProxyFix:
  - el rate limiter cuenta a TODOS los usuarios como un único cliente, y
  - request.is_secure es siempre False, así que nunca se envía HSTS.

Con ProxyFix mal configurado (confiar sin que exista un proxy) pasa lo
contrario: cualquiera puede falsificar su IP y esquivar el rate limit. Por eso
la confianza es explícita: 0 saltos = no se confía en nada (valor por defecto).
"""
import pytest
from flask import Flask, jsonify, request

import app as app_module
from presentation.proxy import ProxyInverso

IP_PROXY = "10.0.0.4"
IP_CLIENTE = "190.1.2.3"


def _app_de_prueba(saltos: int) -> Flask:
    app = Flask(__name__)

    @app.get("/quien")
    def quien():
        return jsonify(ip=request.remote_addr, seguro=request.is_secure)

    ProxyInverso(saltos).aplicar(app)
    return app


def _consultar(app: Flask, **cabeceras) -> dict:
    with app.test_client() as c:
        return c.get("/quien", headers=cabeceras, environ_base={"REMOTE_ADDR": IP_PROXY}).get_json()


class TestProxyInverso:
    def test_sin_proxies_confiables_ignora_las_cabeceras_forwarded(self):
        """Valor por defecto: sin proxy real, X-Forwarded-* lo escribe el
        propio cliente y NO debe creérsele."""
        datos = _consultar(
            _app_de_prueba(0),
            **{"X-Forwarded-For": "6.6.6.6", "X-Forwarded-Proto": "https"},
        )
        assert datos == {"ip": IP_PROXY, "seguro": False}

    def test_con_un_proxy_confiable_usa_la_ip_y_el_esquema_del_cliente(self):
        datos = _consultar(
            _app_de_prueba(1),
            **{"X-Forwarded-For": IP_CLIENTE, "X-Forwarded-Proto": "https"},
        )
        assert datos == {"ip": IP_CLIENTE, "seguro": True}

    def test_un_cliente_no_puede_falsificar_su_ip_anteponiendo_valores(self):
        """El proxy AGREGA la IP real al final de la cadena. Con 1 salto
        confiable solo cuenta ese último valor, no lo que el cliente haya
        escrito antes."""
        datos = _consultar(
            _app_de_prueba(1),
            **{"X-Forwarded-For": f"6.6.6.6, {IP_CLIENTE}"},
        )
        assert datos["ip"] == IP_CLIENTE

    def test_sin_cabeceras_forwarded_conserva_la_ip_directa(self):
        assert _consultar(_app_de_prueba(1)) == {"ip": IP_PROXY, "seguro": False}

    @pytest.mark.parametrize("invalido", [-1, 1.5, "1", None, True])
    def test_valores_invalidos_fallan_al_arrancar(self, invalido):
        with pytest.raises(ValueError, match="NUM_PROXIES_CONFIABLES"):
            ProxyInverso(invalido)


class TestDesdeTexto:
    @pytest.mark.parametrize("texto,esperado", [(None, 0), ("", 0), ("  ", 0), ("0", 0), (" 1 ", 1), ("2", 2)])
    def test_interpreta_la_variable_de_entorno(self, texto, esperado):
        assert ProxyInverso.desde_texto(texto)._saltos == esperado

    @pytest.mark.parametrize("texto", ["uno", "-1", "1.5", "1,2"])
    def test_texto_invalido_da_un_error_claro_al_arrancar(self, texto):
        with pytest.raises(ValueError, match="NUM_PROXIES_CONFIABLES"):
            ProxyInverso.desde_texto(texto)


class TestProxyInversoEnLaAplicacionReal:
    @pytest.fixture
    def app_detras_de_un_proxy(self, monkeypatch):
        """Aplica ProxyInverso(1) a la app real y lo deshace al terminar el
        test (monkeypatch restaura `wsgi_app`)."""
        monkeypatch.setattr(app_module.app, "wsgi_app", app_module.app.wsgi_app)
        ProxyInverso(1).aplicar(app_module.app)
        app_module._reiniciar_rate_limiter_para_tests()
        yield app_module.app
        app_module._reiniciar_rate_limiter_para_tests()

    def test_hsts_se_envia_cuando_el_proxy_indica_https(self, app_detras_de_un_proxy):
        with app_detras_de_un_proxy.test_client() as c:
            resp = c.get("/", headers={"X-Forwarded-Proto": "https"})
        assert "max-age=" in resp.headers["Strict-Transport-Security"]

    def test_el_rate_limit_cuenta_por_cliente_real_y_no_por_proxy(self, app_detras_de_un_proxy):
        """Antes del fix, los 6 intentos de A agotaban el cupo de TODOS los
        usuarios, porque la app los veía a todos con la IP del proxy."""
        with app_detras_de_un_proxy.test_client() as c:
            def intentar(ip):
                return c.post("/generar-reporte", data={},
                              headers={"X-Forwarded-For": ip},
                              environ_base={"REMOTE_ADDR": IP_PROXY}).status_code

            for _ in range(6):
                intentar("190.1.2.3")
            assert intentar("190.1.2.3") == 429      # el cliente A queda bloqueado...
            assert intentar("200.9.9.9") != 429      # ...pero el cliente B no.
