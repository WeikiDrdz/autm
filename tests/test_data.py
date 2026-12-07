"""Tests de unidad de data.py — Spec 00 (Control de Reservas y Pagos).

Ejecutar con:  python -m unittest discover -s tests
"""

import unittest
from datetime import date
from unittest import mock

import data
from data import (
    ErrorSupabase,
    Pago,
    Reserva,
    SupabaseBackend,
    calcular_saldo,
    calcular_total,
    color_dia,
    dia_ocupado,
    fila_a_reserva,
    nuevo_pago,
    reserva_a_dict,
    total_abonos,
    validar_abono,
    validar_anticipo,
    validar_edicion,
    validar_reserva,
)

HOY = date(2026, 12, 7)


def reserva_demo(**cambios) -> Reserva:
    """Reserva válida de Quinta La Luz, con valores por defecto."""
    base = dict(
        id="r1",
        espacio="quinta_la_luz",
        nombre_cliente="Ana Pérez",
        telefono="5551234567",
        fecha="2027-01-15",
        costo_base=7500.00,
        horas_extras=0,
        paquetes=0,
        concepto_extra="",
        monto_extra=0.0,
        pagos=[],
    )
    base.update(cambios)
    return Reserva(**base)


# ---------------------------------------------------------------------------
# Cálculos (RF-4, RF-5)
# ---------------------------------------------------------------------------

class CalcularTotalTest(unittest.TestCase):
    def test_solo_renta_base_quinta(self):
        self.assertEqual(calcular_total(reserva_demo()), 7500.00)

    def test_solo_renta_base_salon(self):
        res = reserva_demo(espacio="salon_gema", costo_base=9000.00)
        self.assertEqual(calcular_total(res), 9000.00)

    def test_horas_extras_quinta(self):
        res = reserva_demo(horas_extras=2)  # 7500 + 2×1000
        self.assertEqual(calcular_total(res), 9500.00)

    def test_horas_extras_salon(self):
        res = reserva_demo(espacio="salon_gema", costo_base=9000.00, horas_extras=1)
        self.assertEqual(calcular_total(res), 10500.00)

    def test_paquetes(self):
        res = reserva_demo(paquetes=3)  # 7500 + 3×120
        self.assertEqual(calcular_total(res), 7860.00)

    def test_monto_extra(self):
        res = reserva_demo(monto_extra=350.50)
        self.assertEqual(calcular_total(res), 7850.50)

    def test_todo_combinado(self):
        res = reserva_demo(
            espacio="salon_gema",
            costo_base=9000.00,
            horas_extras=2,      # +3000
            paquetes=5,          # +600
            monto_extra=123.45,  # +123.45
        )
        self.assertEqual(calcular_total(res), 12723.45)

    def test_espacio_desconocido(self):
        res = reserva_demo(espacio="otro_lugar")
        with self.assertRaises(ValueError):
            calcular_total(res)


class CalcularSaldoTest(unittest.TestCase):
    def test_sin_abonos(self):
        res = reserva_demo()
        self.assertEqual(calcular_saldo(res), 7500.00)

    def test_abono_parcial(self):
        res = reserva_demo(pagos=[nuevo_pago("2026-12-01", 2000.00)])
        self.assertEqual(calcular_saldo(res), 5500.00)

    def test_pagado_completo(self):
        res = reserva_demo(pagos=[
            nuevo_pago("2026-12-01", 5000.00),
            nuevo_pago("2026-12-05", 2500.00),
        ])
        self.assertEqual(calcular_saldo(res), 0.00)
        self.assertEqual(total_abonos(res), 7500.00)


# ---------------------------------------------------------------------------
# Validaciones (RF-7)
# ---------------------------------------------------------------------------

class ValidarReservaTest(unittest.TestCase):
    def test_reserva_valida(self):
        self.assertEqual(validar_reserva(reserva_demo(), HOY), [])

    def test_nombre_vacio(self):
        errores = validar_reserva(reserva_demo(nombre_cliente="   "), HOY)
        self.assertTrue(any("Nombre del Cliente" in e for e in errores))

    def test_fecha_pasada(self):
        errores = validar_reserva(reserva_demo(fecha="2025-01-01"), HOY)
        self.assertTrue(any("pasada" in e for e in errores))

    def test_hoy_es_valida(self):
        self.assertEqual(validar_reserva(reserva_demo(fecha=HOY.isoformat()), HOY), [])

    def test_fecha_invalida(self):
        errores = validar_reserva(reserva_demo(fecha="no-es-fecha"), HOY)
        self.assertTrue(any("fecha" in e.lower() for e in errores))

    def test_costo_base_cero(self):
        errores = validar_reserva(reserva_demo(costo_base=0), HOY)
        self.assertTrue(any("Costo Renta Base" in e for e in errores))

    def test_montos_negativos(self):
        errores = validar_reserva(
            reserva_demo(horas_extras=-1, paquetes=-2, monto_extra=-50), HOY
        )
        self.assertEqual(len(errores), 3)

    def test_espacio_desconocido(self):
        errores = validar_reserva(reserva_demo(espacio="x"), HOY)
        self.assertTrue(any("espacio" in e.lower() for e in errores))


class DiaOcupadoTest(unittest.TestCase):
    def test_mismo_espacio_mismo_dia(self):
        reservas = [reserva_demo(fecha="2027-01-15")]
        self.assertTrue(dia_ocupado(reservas, "quinta_la_luz", "2027-01-15"))

    def test_espacio_distinto_mismo_dia_permitido(self):
        reservas = [reserva_demo(fecha="2027-01-15")]
        self.assertFalse(dia_ocupado(reservas, "salon_gema", "2027-01-15"))

    def test_dia_distinto(self):
        reservas = [reserva_demo(fecha="2027-01-15")]
        self.assertFalse(dia_ocupado(reservas, "quinta_la_luz", "2027-01-16"))

    def test_excluir_id_para_edicion(self):
        reservas = [reserva_demo(id="r1", fecha="2027-01-15")]
        self.assertFalse(
            dia_ocupado(reservas, "quinta_la_luz", "2027-01-15", excluir_id="r1")
        )
        self.assertTrue(
            dia_ocupado(reservas, "quinta_la_luz", "2027-01-15", excluir_id="r2")
        )


class ColorDiaTest(unittest.TestCase):
    def test_pagado(self):
        self.assertEqual(color_dia(0.00), "pagado")

    def test_debe_poco_en_umbral(self):
        self.assertEqual(color_dia(1000.00), "debe_poco")

    def test_debe_poco(self):
        self.assertEqual(color_dia(500.00), "debe_poco")

    def test_debe_mucho(self):
        self.assertEqual(color_dia(1000.01), "debe_mucho")

    def test_saldo_negativo_no_debe_ocurrir_pero_se_trata_como_pagado(self):
        self.assertEqual(color_dia(-50.00), "pagado")


class ValidarAbonoTest(unittest.TestCase):
    def test_abono_valido(self):
        res = reserva_demo()
        self.assertIsNone(validar_abono(res, 2000.00))

    def test_abono_exacto_al_saldo(self):
        res = reserva_demo()
        self.assertIsNone(validar_abono(res, 7500.00))

    def test_dando_de_mas(self):
        res = reserva_demo()
        error = validar_abono(res, 8000.00)
        self.assertIsNotNone(error)
        self.assertIn("Dando de más", error)

    def test_monto_cero_o_negativo(self):
        res = reserva_demo()
        self.assertIsNotNone(validar_abono(res, 0))
        self.assertIsNotNone(validar_abono(res, -100))


class ValidarEdicionTest(unittest.TestCase):
    def test_edicion_valida(self):
        self.assertIsNone(validar_edicion(reserva_demo(horas_extras=1)))

    def test_nombre_vacio(self):
        self.assertIsNotNone(validar_edicion(reserva_demo(nombre_cliente="")))

    def test_nuevo_total_por_debajo_de_lo_pagado(self):
        res = reserva_demo(
            costo_base=1000.00,
            pagos=[nuevo_pago("2026-12-01", 1500.00)],
        )
        error = validar_edicion(res)
        self.assertIsNotNone(error)
        self.assertIn("Dando de más", error)

    def test_se_permite_fecha_pasada_al_editar(self):
        # Corregir registros antiguos es válido; solo se bloquea lo "dando de más".
        self.assertIsNone(validar_edicion(reserva_demo(fecha="2025-01-01")))


class ValidarAnticipoTest(unittest.TestCase):
    def test_anticipo_valido(self):
        self.assertIsNone(validar_anticipo(7500.00, 2000.00))

    def test_anticipo_exacto(self):
        self.assertIsNone(validar_anticipo(7500.00, 7500.00))

    def test_dando_de_mas(self):
        error = validar_anticipo(7500.00, 9000.00)
        self.assertIsNotNone(error)
        self.assertIn("Dando de más", error)

    def test_anticipo_negativo(self):
        self.assertIsNotNone(validar_anticipo(7500.00, -1.00))


# ---------------------------------------------------------------------------
# Serialización de filas de Supabase
# ---------------------------------------------------------------------------

FILA_EJEMPLO = {
    "id": "r9",
    "espacio": "salon_gema",
    "nombre_cliente": "Bea López",
    "telefono": "5598765432",
    "fecha": "2027-02-01",
    "costo_base": 9000,
    "horas_extras": 1,
    "paquetes": 2,
    "concepto_extra": "Música",
    "monto_extra": 500,
    "pagos": [
        {"id": "p1", "fecha": "2026-12-01", "monto": 1000, "nota": "Anticipo"},
        {"id": "p2", "fecha": "2026-12-03", "monto": 240.5, "nota": ""},
    ],
}


class SerializacionTest(unittest.TestCase):
    def test_fila_a_reserva(self):
        res = fila_a_reserva(FILA_EJEMPLO)
        self.assertEqual(res.espacio, "salon_gema")
        self.assertEqual(len(res.pagos), 2)
        self.assertEqual(res.pagos[0].monto, 1000.0)
        self.assertEqual(res.pagos[1].nota, "")
        # 9000 + 1×1500 + 2×120 + 500
        self.assertEqual(calcular_total(res), 11240.00)
        self.assertEqual(calcular_saldo(res), 9999.50)

    def test_fila_sin_pagos(self):
        fila = dict(FILA_EJEMPLO, pagos=None)
        res = fila_a_reserva(fila)
        self.assertEqual(res.pagos, [])

    def test_id_empaquetado_cuando_falta(self):
        fila = dict(FILA_EJEMPLO)
        fila["pagos"] = [{"fecha": "2026-12-01", "monto": 100}]
        res = fila_a_reserva(fila)
        self.assertTrue(res.pagos[0].id)  # se genera uno

    def test_roundtrip(self):
        res = fila_a_reserva(FILA_EJEMPLO)
        self.assertEqual(reserva_a_dict(res), FILA_EJEMPLO)


# ---------------------------------------------------------------------------
# Backend Supabase (con requests simulado; sin conexión real)
# ---------------------------------------------------------------------------

class RespuestaFake:
    def __init__(self, status=200, json_data=None, text=""):
        self.status_code = status
        self._json = json_data if json_data is not None else []
        self.text = text

    def json(self):
        if self._json is None:
            raise ValueError("sin JSON")
        return self._json


class SupabaseBackendTest(unittest.TestCase):
    URL = "https://proyecto.supabase.co"
    KEY = "clave-anon-de-prueba"

    def setUp(self):
        self.backend = SupabaseBackend(self.URL, self.KEY)
        self.url_esperada = f"{self.URL}/rest/v1/reservas"

    def _headers_incluyen_credenciales(self, headers):
        self.assertEqual(headers["apikey"], self.KEY)
        self.assertEqual(headers["Authorization"], f"Bearer {self.KEY}")

    def test_faltan_credenciales(self):
        with self.assertRaises(ErrorSupabase):
            SupabaseBackend("", "")
        with self.assertRaises(ErrorSupabase):
            SupabaseBackend(self.URL, None)

    def test_listar(self):
        with mock.patch.object(data.requests, "get") as get:
            get.return_value = RespuestaFake(200, [FILA_EJEMPLO])
            reservas = self.backend.listar()

        self.assertEqual(len(reservas), 1)
        self.assertEqual(reservas[0].nombre_cliente, "Bea López")
        args, kwargs = get.call_args
        self.assertEqual(args[0], self.url_esperada)
        self._headers_incluyen_credenciales(kwargs["headers"])
        self.assertEqual(kwargs["params"]["order"], "fecha.asc")

    def test_listar_error_http(self):
        with mock.patch.object(data.requests, "get") as get:
            get.return_value = RespuestaFake(
                401, {"message": "Invalid API key"}, text="unauthorized"
            )
            with self.assertRaises(ErrorSupabase) as ctx:
                self.backend.listar()
        self.assertIn("Invalid API key", str(ctx.exception))

    def test_crear(self):
        res = reserva_demo()
        with mock.patch.object(data.requests, "post") as post:
            post.return_value = RespuestaFake(201, [FILA_EJEMPLO])
            self.backend.crear(res)

        args, kwargs = post.call_args
        self.assertEqual(args[0], self.url_esperada)
        self.assertEqual(kwargs["json"], reserva_a_dict(res))
        self.assertEqual(kwargs["headers"]["Prefer"], "return=representation")

    def test_actualizar(self):
        res = reserva_demo(id="r42")
        with mock.patch.object(data.requests, "put") as put:
            put.return_value = RespuestaFake(204, None)
            self.backend.actualizar(res)

        args, kwargs = put.call_args
        self.assertEqual(args[0], self.url_esperada)
        self.assertEqual(kwargs["params"], {"id": "eq.r42"})
        self.assertEqual(kwargs["json"]["id"], "r42")

    def test_eliminar(self):
        with mock.patch.object(data.requests, "delete") as delete:
            delete.return_value = RespuestaFake(204, None)
            self.backend.eliminar("r42")

        args, kwargs = delete.call_args
        self.assertEqual(args[0], self.url_esperada)
        self.assertEqual(kwargs["params"], {"id": "eq.r42"})

    def test_error_en_actualizacion(self):
        with mock.patch.object(data.requests, "put") as put:
            put.return_value = RespuestaFake(
                400, [{"message": "constraint failed"}], text=""
            )
            with self.assertRaises(ErrorSupabase) as ctx:
                self.backend.actualizar(reserva_demo())
        self.assertIn("constraint failed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()