"""Demo visual de la app SIN Supabase — solo para ver cómo se verá.

Uso:
    streamlit run demo_app.py

Muestra la interfaz real (app.py) con reservas de ejemplo guardadas en
memoria: no se conecta a Supabase ni escribe nada en disco. Al reiniciar
el servidor, los datos de ejemplo vuelven a su estado inicial.

La versión real de la app sigue siendo `streamlit run app.py`.
"""

import os
from datetime import date, timedelta

# La app necesita alguna credencial para arrancar; estas son falsas y el
# backend demo las ignora.
os.environ["SUPABASE_URL"] = "https://demo.local"
os.environ["SUPABASE_ANON_KEY"] = "demo"

import data  # noqa: E402
from data import Reserva, nuevo_pago  # noqa: E402

HOY = date.today()


def _d(dias: int) -> str:
    """Fecha a offset de días de hoy, como YYYY-MM-DD."""
    return (HOY + timedelta(days=dias)).isoformat()


_RESERVAS_DEMO = [
    # --- Quinta La Luz -----------------------------------------------------
    Reserva(
        id="demo-1", espacio="quinta_la_luz", nombre_cliente="Ana Pérez",
        telefono="5551112233", fecha=_d(-9), costo_base=7500.0,
        horas_extras=0, paquetes=0, concepto_extra="", monto_extra=0.0,
        pagos=[nuevo_pago(_d(-20), 7500.0, "Pagado completo")],
    ),
    Reserva(
        id="demo-2", espacio="quinta_la_luz", nombre_cliente="Carlos Gómez",
        telefono="5554455666", fecha=_d(5), costo_base=7500.0,
        horas_extras=1, paquetes=0, concepto_extra="", monto_extra=0.0,
        pagos=[nuevo_pago(_d(-3), 8000.0, "Anticipo")],
    ),
    Reserva(
        id="demo-3", espacio="quinta_la_luz", nombre_cliente="Lucía Ramírez",
        telefono="5557788990", fecha=_d(12), costo_base=7500.0,
        horas_extras=0, paquetes=2, concepto_extra="Decoración",
        monto_extra=500.0,
        pagos=[nuevo_pago(_d(-1), 2000.0, "Anticipo")],
    ),
    # --- Salón Gema ----------------------------------------------------------
    Reserva(
        id="demo-4", espacio="salon_gema", nombre_cliente="Marisol Torres",
        telefono="5552223344", fecha=_d(26), costo_base=9000.0,
        horas_extras=2, paquetes=0, concepto_extra="", monto_extra=0.0,
        pagos=[nuevo_pago(_d(-5), 10500.0, "Anticipo")],
    ),
    Reserva(
        id="demo-5", espacio="salon_gema", nombre_cliente="Javier Ruiz",
        telefono="5556677889", fecha=_d(33), costo_base=9000.0,
        horas_extras=0, paquetes=3, concepto_extra="Música",
        monto_extra=1200.0,
        pagos=[nuevo_pago(_d(-2), 8500.0, "Anticipo")],
    ),
    Reserva(
        id="demo-6", espacio="salon_gema", nombre_cliente="Edith Vega",
        telefono="5559900112", fecha=_d(40), costo_base=9000.0,
        horas_extras=0, paquetes=0, concepto_extra="", monto_extra=0.0,
        pagos=[nuevo_pago(_d(-7), 9000.0, "Pagado completo")],
    ),
]


class DemoBackend:
    """Backend en memoria: imita a SupabaseBackend sin conectarse a nada."""

    def __init__(self, url, anon_key, timeout=20):
        pass

    def listar(self):
        return list(_RESERVAS_DEMO)

    def crear(self, res):
        _RESERVAS_DEMO.append(res)
        return res

    def actualizar(self, res):
        for i, r in enumerate(_RESERVAS_DEMO):
            if r.id == res.id:
                _RESERVAS_DEMO[i] = res

    def eliminar(self, reserva_id):
        _RESERVAS_DEMO[:] = [r for r in _RESERVAS_DEMO if r.id != reserva_id]


# El parche debe hacerse ANTES de importar app, porque app.py hace
# `from data import SupabaseBackend` al importarse.
data.SupabaseBackend = DemoBackend

import streamlit as st  # noqa: E402

import app  # noqa: E402

st.info(
    "**MODO DEMO** — esta es la interfaz real con reservas de ejemplo en "
    "memoria. No hay conexión a Supabase y nada se guarda de verdad.",
    icon="🧪",
)

app.main()