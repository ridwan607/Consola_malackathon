"""Prueba de humo de la interfaz: la pantalla de login se pinta sin base de datos."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

MAIN = str(Path(__file__).resolve().parent.parent / "main.py")


def test_login_se_pinta_sin_sesion():
    app = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not app.exception
    # Usuario y contraseña, y ninguna página de datos accesible sin sesión
    assert len(app.text_input) == 2
    assert app.text_input[1].proto.type == app.text_input[1].proto.PASSWORD
