"""Modelo de datos, cálculos, validaciones y persistencia (Supabase) — Spec 00.

Regla de oro (constitución): el Total y el Saldo SIEMPRE se calculan a partir
de los datos de la reserva; nunca se guardan como valores editados a mano.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Optional

import requests

# ---------------------------------------------------------------------------
# Precios fijos por espacio (spec: "Precios fijos por espacio")
# ---------------------------------------------------------------------------

PRECIOS: dict[str, dict] = {
    "quinta_la_luz": {
        "nombre": "Quinta La Luz",
        "base": 7500.00,
        "hora_extra": 1000.00,
        "paquete": 120.00,
    },
    "salon_gema": {
        "nombre": "Salón Gema",
        "base": 9000.00,
        "hora_extra": 1500.00,
        "paquete": 120.00,
    },
}

ESPACIOS = list(PRECIOS.keys())

# Umbrales de color del calendario (RF-2)
UMBRAL_DEBE_POCO = 1000.00


# ---------------------------------------------------------------------------
# Modelo de datos
# ---------------------------------------------------------------------------

@dataclass
class Pago:
    """Un abono del historial de pagos de una reserva."""

    id: str
    fecha: str  # YYYY-MM-DD
    monto: float
    nota: str = ""


@dataclass
class Reserva:
    id: str
    espacio: str  # "quinta_la_luz" | "salon_gema"
    nombre_cliente: str
    telefono: str
    fecha: str  # YYYY-MM-DD (día del evento)
    costo_base: float
    horas_extras: int
    paquetes: int
    concepto_extra: str
    monto_extra: float
    pagos: list[Pago] = field(default_factory=list)


def nuevo_id() -> str:
    return str(uuid.uuid4())


def nuevo_pago(fecha: str, monto: float, nota: str = "") -> Pago:
    return Pago(id=nuevo_id(), fecha=fecha, monto=float(monto), nota=nota)


def fila_a_reserva(fila: dict) -> Reserva:
    """Convierte una fila de Supabase (dict) en una Reserva."""
    pagos = [
        Pago(
            id=str(p.get("id") or nuevo_id()),
            fecha=str(p.get("fecha", "")),
            monto=float(p.get("monto", 0)),
            nota=str(p.get("nota", "") or ""),
        )
        for p in (fila.get("pagos") or [])
    ]
    return Reserva(
        id=str(fila["id"]),
        espacio=str(fila["espacio"]),
        nombre_cliente=str(fila.get("nombre_cliente", "")),
        telefono=str(fila.get("telefono", "") or ""),
        fecha=str(fila.get("fecha", "")),
        costo_base=float(fila.get("costo_base", 0)),
        horas_extras=int(fila.get("horas_extras", 0) or 0),
        paquetes=int(fila.get("paquetes", 0) or 0),
        concepto_extra=str(fila.get("concepto_extra", "") or ""),
        monto_extra=float(fila.get("monto_extra", 0) or 0),
        pagos=pagos,
    )


def reserva_a_dict(res: Reserva) -> dict:
    """Convierte una Reserva en el dict que se envía a Supabase."""
    return asdict(res)


# ---------------------------------------------------------------------------
# Cálculos (RF-4, RF-5)
# ---------------------------------------------------------------------------

def calcular_total(res: Reserva) -> float:
    """Total = costo base + horas extras + paquetes + monto extra."""
    precio = PRECIOS.get(res.espacio)
    if precio is None:
        raise ValueError(f"Espacio desconocido: {res.espacio!r}")
    return (
        float(res.costo_base)
        + int(res.horas_extras) * precio["hora_extra"]
        + int(res.paquetes) * precio["paquete"]
        + float(res.monto_extra)
    )


def total_abonos(res: Reserva) -> float:
    return sum(float(p.monto) for p in res.pagos)


def calcular_saldo(res: Reserva) -> float:
    """Saldo = Total − suma de abonos."""
    return calcular_total(res) - total_abonos(res)


# ---------------------------------------------------------------------------
# Validaciones (RF-7, RF-15, RF-16)
# ---------------------------------------------------------------------------

def validar_reserva(res: Reserva, hoy: date) -> list[str]:
    """Devuelve la lista de errores de una reserva (vacía = válida).

    Reglas: nombre obligatorio; fecha presente o futura; montos no negativos;
    costo base mayor que cero; espacio conocido.
    """
    errores: list[str] = []

    if res.espacio not in PRECIOS:
        errores.append("El espacio de la reserva no es válido.")

    if not res.nombre_cliente.strip():
        errores.append("El Nombre del Cliente es obligatorio.")

    try:
        fecha_evento = date.fromisoformat(res.fecha)
    except (ValueError, TypeError):
        errores.append("La fecha del evento no es válida.")
    else:
        if fecha_evento < hoy:
            errores.append(
                "La fecha del evento no puede ser pasada; debe ser hoy o una fecha futura."
            )

    if float(res.costo_base) <= 0:
        errores.append("El Costo Renta Base debe ser mayor que cero.")

    if int(res.horas_extras) < 0:
        errores.append("Las Horas Extras no pueden ser negativas.")

    if int(res.paquetes) < 0:
        errores.append("Los Paquetes no pueden ser negativos.")

    if float(res.monto_extra) < 0:
        errores.append("El Monto Extra Personalizado no puede ser negativo.")

    return errores


def dia_ocupado(reservas: list[Reserva], espacio: str, fecha: str,
                excluir_id: Optional[str] = None) -> bool:
    """True si ya existe una reserva en el espacio y día dados.

    `excluir_id` permite ignorar la propia reserva al editarla.
    """
    return any(
        r.espacio == espacio
        and r.fecha == fecha
        and r.id != excluir_id
        for r in reservas
    )


def color_dia(saldo: float) -> str:
    """Color del día en el calendario según el saldo (RF-2).

    "pagado"     -> saldo <= 0
    "debe_poco"  -> 0 < saldo <= 1000.00
    "debe_mucho" -> saldo > 1000.00
    """
    if saldo <= 0:
        return "pagado"
    if saldo <= UMBRAL_DEBE_POCO:
        return "debe_poco"
    return "debe_mucho"


def validar_abono(res: Reserva, monto: float) -> Optional[str]:
    """Valida un abono nuevo. Devuelve None si es válido, o el mensaje de error.

    Bloquea montos no positivos (RF-7/constitución) y abonos que dejarían el
    saldo negativo (RF-16, "dando de más").
    """
    if monto is None or float(monto) <= 0:
        return "El monto del abono debe ser mayor que cero."
    saldo = calcular_saldo(res)
    if float(monto) - saldo > 0:
        return (
            "Dando de más: el abono supera el saldo pendiente de la reserva "
            f"(${saldo:,.2f})."
        )
    return None


def validar_edicion(res: Reserva) -> Optional[str]:
    """Valida una edición de reserva. Devuelve None si es válida, o el error.

    Comprueba que los campos sigan siendo sensatos y que el nuevo Total no
    quede por debajo de lo ya pagado (caso límite del spec: "si el nuevo total
    queda por debajo de lo pagado, se bloquea con aviso").
    La fecha no se vuelve a exigir futura: se permite corregir registros.
    """
    if res.espacio not in PRECIOS:
        return "El espacio de la reserva no es válido."
    if not res.nombre_cliente.strip():
        return "El Nombre del Cliente es obligatorio."
    if float(res.costo_base) <= 0:
        return "El Costo Renta Base debe ser mayor que cero."
    if int(res.horas_extras) < 0:
        return "Las Horas Extras no pueden ser negativas."
    if int(res.paquetes) < 0:
        return "Los Paquetes no pueden ser negativos."
    if float(res.monto_extra) < 0:
        return "El Monto Extra Personalizado no puede ser negativo."

    nuevo_total = calcular_total(res)
    pagado = total_abonos(res)
    if pagado - nuevo_total > 0:
        return (
            "Dando de más: el nuevo total queda por debajo de lo ya pagado "
            f"(${pagado:,.2f}). Ajusta los montos o elimina un abono."
        )
    return None


def validar_anticipo(total: float, anticipo: float) -> Optional[str]:
    """Valida el anticipo del alta de una reserva (RF-6 + caso límite)."""
    if anticipo is None or float(anticipo) < 0:
        return "El anticipo no puede ser negativo."
    if float(anticipo) - float(total) > 0:
        return (
            f"Dando de más: el anticipo supera el total de la reserva "
            f"(${total:,.2f})."
        )
    return None


# ---------------------------------------------------------------------------
# Persistencia: Supabase (REST API)
# ---------------------------------------------------------------------------

class ErrorSupabase(Exception):
    """Error de comunicación o de respuesta con Supabase."""


class SupabaseBackend:
    """Cliente mínimo de la tabla `reservas` vía Supabase REST (PostgREST)."""

    TABLA = "reservas"

    def __init__(self, url: str, anon_key: str, timeout: int = 20):
        if not url or not anon_key:
            raise ErrorSupabase(
                "Faltan credenciales de Supabase (SUPABASE_URL y SUPABASE_ANON_KEY)."
            )
        self._url = url.rstrip("/") + f"/rest/v1/{self.TABLA}"
        self._timeout = timeout
        self._headers = {
            "apikey": anon_key,
            "Authorization": f"Bearer {anon_key}",
            "Content-Type": "application/json",
        }

    # -- helpers -----------------------------------------------------------

    def _chequear(self, respuesta: requests.Response) -> None:
        if respuesta.status_code >= 400:
            detalle = ""
            try:
                cuerpo = respuesta.json()
                if isinstance(cuerpo, dict):
                    detalle = cuerpo.get("message") or cuerpo.get("hint") or ""
                elif isinstance(cuerpo, list) and cuerpo:
                    detalle = cuerpo[0].get("message", "")
            except ValueError:
                detalle = respuesta.text[:200]
            raise ErrorSupabase(
                f"Error de Supabase (HTTP {respuesta.status_code}). {detalle}".strip()
            )

    # -- operaciones CRUD ----------------------------------------------------

    def listar(self) -> list[Reserva]:
        """SELECT: todas las reservas, ordenadas por fecha."""
        respuesta = requests.get(
            self._url,
            headers=self._headers,
            params={"select": "*", "order": "fecha.asc"},
            timeout=self._timeout,
        )
        self._chequear(respuesta)
        return [fila_a_reserva(fila) for fila in respuesta.json()]

    def crear(self, res: Reserva) -> Reserva:
        """POST: inserta una reserva nueva."""
        respuesta = requests.post(
            self._url,
            headers={**self._headers, "Prefer": "return=representation"},
            json=reserva_a_dict(res),
            timeout=self._timeout,
        )
        self._chequear(respuesta)
        filas = respuesta.json()
        return fila_a_reserva(filas[0]) if filas else res

    def actualizar(self, res: Reserva) -> None:
        """PUT: reemplaza la reserva existente (mismos campos + pagos)."""
        respuesta = requests.put(
            self._url,
            headers=self._headers,
            params={"id": f"eq.{res.id}"},
            json=reserva_a_dict(res),
            timeout=self._timeout,
        )
        self._chequear(respuesta)

    def eliminar(self, reserva_id: str) -> None:
        """DELETE: borra la reserva (con su historial de pagos)."""
        respuesta = requests.delete(
            self._url,
            headers=self._headers,
            params={"id": f"eq.{reserva_id}"},
            timeout=self._timeout,
        )
        self._chequear(respuesta)