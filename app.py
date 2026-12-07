"""Interfaz Streamlit — Control de Reservas y Pagos (Spec 00).

App de un solo usuario (la administradora) para gestionar reservas y pagos
de "Quinta La Luz" y "Salón Gema". Los datos viven en Supabase.
"""

from __future__ import annotations

import calendar as cal
import json
import os
from dataclasses import replace
from datetime import date, timedelta

import streamlit as st
import streamlit.components.v1 as components

from data import (
    ESPACIOS,
    PRECIOS,
    ErrorSupabase,
    Reserva,
    SupabaseBackend,
    calcular_saldo,
    calcular_total,
    color_dia,
    dia_ocupado,
    nuevo_id,
    nuevo_pago,
    total_abonos,
    validar_abono,
    validar_anticipo,
    validar_edicion,
    validar_reserva,
)

st.set_page_config(
    page_title="Control de Reservas y Pagos",
    page_icon="📅",
    layout="wide",
)

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
DIAS_SEMANA_LARGO = [
    "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo",
]
# Color del día según el saldo (RF-2): (fondo, borde, texto para leyenda/tooltip)
COLORES_SALDO = {
    "pagado": ("#2f9e44", "#2b8a3e", "Pagado"),
    "debe_poco": ("#f59f00", "#e8590c", "Debe poco (hasta $1,000.00)"),
    "debe_mucho": ("#e03131", "#c92a2a", "Debe mucho (más de $1,000.00)"),
}
# Color del texto dentro de los cuadros coloreados (contraste legible).
_COLOR_TEXTO_BOTON = {
    "pagado": "#ffffff",
    "debe_poco": "#212529",
    "debe_mucho": "#ffffff",
}


def _mapa_colores(colores: dict) -> dict:
    """Convierte {"12": "debe_poco", ...} en datos listos para el JS."""
    mapa = {}
    for dia, clave in colores.items():
        fondo, borde, _ = COLORES_SALDO[clave]
        mapa[dia] = {
            "bg": fondo,
            "bd": borde,
            "fg": _COLOR_TEXTO_BOTON[clave],
        }
    return mapa

# CSS para compactar la página y el calendario (celdas más bajas, menos aire).
_CSS_COMPACTA = """
<style>
div[data-testid="stVerticalBlock"] { gap: 0.5rem; }
hr { margin: 0.25rem 0; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(7)) button {
    padding: 0.12rem 0.3rem;
    font-size: 0.87rem;
    line-height: 1.35;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(7)) [data-testid="stMarkdownContainer"] p {
    font-size: 0.85rem;
    margin-bottom: 0;
}
</style>
"""

# Pinta el fondo de los botones de día según el saldo con estilos en línea
# (sin clases CSS: se aplica color directo al botón, nada se desincroniza).
# El mapa llega de Python: {"12": {"bg": ..., "bd": ..., "fg": ...}, ...}
# y el día seleccionado (o null).
_JS_PINTAR_DIAS = r"""<script>
(function () {
  const MAP = __MAP__;
  const SEL = __SEL__;
  const ANILLO = "0 0 0 3px #ffffff, 0 0 0 5px rgba(0, 0, 0, 0.45)";
  function limpiar(btn) {
    btn.style.removeProperty("background-color");
    btn.style.removeProperty("border-color");
    btn.style.removeProperty("color");
    btn.style.removeProperty("box-shadow");
  }
  function aplicar() {
    try {
      const doc = window.parent.document;
      // Las filas del calendario son las únicas con 7 columnas.
      const filas = Array.from(doc.querySelectorAll('div[data-testid="stHorizontalBlock"]'))
        .filter(function (hb) {
          return hb.querySelectorAll(":scope > div[data-testid='stColumn']").length === 7;
        });
      if (filas.length === 0) return false;
      for (const hb of filas) {
        for (const btn of hb.querySelectorAll("button")) {
          const t = btn.textContent.trim();
          const info = /^\d{1,2}$/.test(t) ? MAP[t] : null;
          limpiar(btn);
          if (info) {
            btn.style.setProperty("background-color", info.bg, "important");
            btn.style.setProperty("border-color", info.bd, "important");
            btn.style.setProperty("color", info.fg, "important");
            if (SEL !== null && t === SEL) {
              btn.style.setProperty("box-shadow", ANILLO, "important");
            }
          }
        }
      }
      return true;
    } catch (e) {
      return false;
    }
  }
  let intentos = 0;
  const id = setInterval(function () {
    intentos += 1;
    if (aplicar() || intentos >= 30) clearInterval(id);
  }, 60);
})();
</script>"""

# Baja la página hasta el formulario de nueva reserva.
_JS_SCROLL_FORM = r"""<script>
(function () {
  function buscar() {
    try {
      const doc = window.parent.document;
      // 1) Ancla explícita; 2) título del formulario; respaldo: final página.
      let el = doc.getElementById("form-nueva");
      if (!el) {
        const titulos = Array.from(doc.querySelectorAll("h1, h2, h3, h4, h5, h6"));
        el = titulos.find(function (h) {
          return h.textContent.trim().indexOf("Nueva reserva") === 0;
        });
      }
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
        return true;
      }
    } catch (e) {}
    return false;
  }
  let intentos = 0;
  const id = setInterval(function () {
    intentos += 1;
    if (buscar()) {
      clearInterval(id);
    } else if (intentos >= 25) {
      // Respaldo: si no se encuentra el título, baja al final de la página.
      clearInterval(id);
      try {
        const doc = window.parent.document;
        const cont = doc.querySelector("section[data-testid='stMain']")
          || doc.querySelector("div[data-testid='stMain']")
          || doc.querySelector("section.main");
        if (cont) cont.scrollTo({ top: cont.scrollHeight, behavior: "smooth" });
      } catch (e) {}
    }
  }, 60);
})();
</script>"""

# Pinta de rojo los botones destructivos ("Eliminar reserva", "Sí, eliminar").
# Solo AGREGA rojo; nunca toca otros botones (no pisa los colores del
# calendario, que usan estilos en línea).
_JS_BOTON_ROJO = r"""<script>
(function () {
  function aplicar() {
    try {
      const doc = window.parent.document;
      const bots = Array.from(doc.querySelectorAll("button"));
      let encontrados = 0;
      for (const b of bots) {
        const t = b.textContent.trim().toLowerCase();
        if (t.indexOf("eliminar") !== -1) {
          b.style.setProperty("background-color", "#e03131", "important");
          b.style.setProperty("border-color", "#c92a2a", "important");
          b.style.setProperty("color", "#ffffff", "important");
          encontrados += 1;
        }
      }
      return encontrados > 0;
    } catch (e) {
      return false;
    }
  }
  let intentos = 0;
  const id = setInterval(function () {
    intentos += 1;
    if (aplicar() || intentos >= 30) clearInterval(id);
  }, 60);
})();
</script>"""


# ---------------------------------------------------------------------------
# Helpers de formato y estado
# ---------------------------------------------------------------------------

def fmt_monto(monto: float) -> str:
    """NFR-2: montos con 2 decimales y separador de miles."""
    return f"${monto:,.2f}"


def _fecha(iso: str) -> date:
    return date.fromisoformat(iso)


def fmt_fecha_corta(iso: str) -> str:
    return _fecha(iso).strftime("%d/%m/%Y")


def fmt_fecha_larga(iso: str) -> str:
    d = _fecha(iso)
    return f"{DIAS_SEMANA_LARGO[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"


def _iniciar_estado() -> None:
    ss = st.session_state
    if "mes_visible" not in ss:
        hoy = date.today()
        ss.mes_visible = (hoy.year, hoy.month)
    ss.setdefault("espacio_sel", ESPACIOS[0])
    ss.setdefault("dia_sel", None)
    ss.setdefault("reserva_sel", None)
    ss.setdefault("edit_avanzado", False)
    ss.setdefault("confirmar_pago", None)
    ss.setdefault("confirmar_reserva", False)
    ss.setdefault("info_sin_evento", None)
    ss.setdefault("scroll_a_form", False)


def _limpiar_selecciones() -> None:
    """Olvida día/reserva/mensajes abiertos (p. ej. al cambiar de espacio)."""
    st.session_state.update({
        "dia_sel": None,
        "reserva_sel": None,
        "confirmar_pago": None,
        "confirmar_reserva": False,
        "edit_avanzado": False,
        "info_sin_evento": None,
    })


def _mostrar_flash() -> None:
    """Muestra y limpia el mensaje pendiente de la acción anterior."""
    flash = st.session_state.pop("flash", None)
    if not flash:
        return
    tipo, mensaje = flash
    if tipo == "ok":
        st.success(mensaje)
    else:
        st.error(mensaje)


def _abrir_reserva(reserva_id: str) -> None:
    """Abre el detalle de una reserva y limpia estados de selección."""
    ss = st.session_state
    ss.reserva_sel = reserva_id
    ss.dia_sel = None
    ss.edit_avanzado = False
    ss.confirmar_pago = None
    ss.confirmar_reserva = False
    ss.info_sin_evento = None


def obtener_credenciales() -> tuple[str | None, str | None]:
    """Credenciales desde st.secrets (Streamlit Cloud) o variables de entorno."""
    url = None
    key = None
    try:
        url = st.secrets.get("SUPABASE_URL")
        key = st.secrets.get("SUPABASE_ANON_KEY")
    except Exception:
        pass
    if not url:
        url = os.environ.get("SUPABASE_URL")
    if not key:
        key = os.environ.get("SUPABASE_ANON_KEY")
    return url, key


def _pantalla_configuracion() -> None:
    st.warning(
        "Faltan las credenciales de Supabase, así que la app no puede "
        "conectar con la base de datos."
    )
    st.markdown(
        """
**Pasos para configurarlas:**

1. Crea un proyecto gratuito en [supabase.com](https://supabase.com).
2. Abre el **SQL Editor**, pega el contenido del archivo `supabase/schema.sql`
   y pulsa **Run** (esto crea la tabla `reservas`).
3. Ve a **Project Settings → API** y copia:
   - *Project URL* → `SUPABASE_URL`
   - la clave *anon public* → `SUPABASE_ANON_KEY`
4. En local, crea el archivo `.streamlit/secrets.toml`:

   ```toml
   SUPABASE_URL = "https://TU-PROYECTO.supabase.co"
   SUPABASE_ANON_KEY = "TU-CLAVE-ANON"
   ```

   En Streamlit Cloud, agrégalo en **Settings → Secrets** con el mismo contenido.
5. Recarga esta página.
        """
    )


# ---------------------------------------------------------------------------
# Calendario (RF-2, RF-13)
# ---------------------------------------------------------------------------

def _mes_anterior(anio: int, mes: int) -> tuple[int, int]:
    return (anio - 1, 12) if mes == 1 else (anio, mes - 1)


def _mes_siguiente(anio: int, mes: int) -> tuple[int, int]:
    return (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def _cuadrito(color_fondo: str, color_borde: str) -> str:
    """Un cuadrito de color en HTML, para la leyenda."""
    return (
        f"<span style=\"display:inline-block; width:0.85rem; height:0.85rem; "
        f"border-radius:0.2rem; background:{color_fondo}; "
        f"border:1px solid {color_borde}; vertical-align:-0.12rem; "
        f"margin-right:0.4rem;\"></span>"
    )


def _primera_fecha_libre(reservas_espacio: list[Reserva], espacio: str) -> date:
    """Primera fecha desde hoy sin reserva en este espacio."""
    ocupados = {r.fecha for r in reservas_espacio}
    hoy = date.today()
    for k in range(366):
        dia = hoy + timedelta(days=k)
        if dia.isoformat() not in ocupados:
            return dia
    return hoy


def _leyenda_y_boton_alta(reservas_espacio: list[Reserva],
                          espacio: str) -> None:
    """Leyenda de colores + botón que abre el formulario y baja hasta él."""
    col_leg, col_boton = st.columns([5, 2])
    piezas = "".join(
        f"<span>{_cuadrito(fondo, borde)}{texto}</span>"
        for fondo, borde, texto in COLORES_SALDO.values()
    )
    col_leg.markdown(
        "<div style='display:flex; flex-wrap:wrap; gap:0.2rem 1.1rem; "
        "align-items:center; font-size:0.8rem; padding-top:0.2rem;'>"
        + piezas + "</div>",
        unsafe_allow_html=True,
    )
    if col_boton.button(
        "➕ Agregar fecha",
        key="alta_boton",
        type="primary",
        use_container_width=True,
        help="Abre el formulario con la siguiente fecha libre y baja hasta él",
    ):
        st.session_state.dia_sel = _primera_fecha_libre(reservas_espacio, espacio)
        st.session_state.reserva_sel = None
        st.session_state.info_sin_evento = None
        st.session_state.scroll_a_form = True
        st.rerun()


def _pintar_colores_dias(colores: dict, seleccionado: str | None) -> None:
    """Inyecta el JS que colorea los cuadros del calendario según el saldo."""
    js = (_JS_PINTAR_DIAS
          .replace("__MAP__", json.dumps(_mapa_colores(colores)))
          .replace("__SEL__", json.dumps(seleccionado)))
    components.html(js, height=0)


def _calendario(reservas_espacio: list[Reserva], espacio: str) -> None:
    anio, mes = st.session_state.mes_visible

    col_prev, col_titulo, col_next = st.columns([1, 3, 1])
    if col_prev.button("◀ Mes anterior", use_container_width=True):
        st.session_state.mes_visible = _mes_anterior(anio, mes)
        st.rerun()
    col_titulo.markdown(
        f"<h3 style='text-align:center; margin:0; padding:2px 0;'>"
        f"{MESES[mes - 1].capitalize()} de {anio}</h3>",
        unsafe_allow_html=True,
    )
    if col_next.button("Mes siguiente ▶", use_container_width=True):
        st.session_state.mes_visible = _mes_siguiente(anio, mes)
        st.rerun()

    por_fecha = {r.fecha: r for r in reservas_espacio}

    cab = st.columns(7)
    for col, nombre in zip(cab, DIAS_SEMANA):
        col.markdown(f"**{nombre}**")

    colores_dias: dict[str, str] = {}
    dia_seleccionado: str | None = None
    for semana in cal.Calendar(firstweekday=0).monthdatescalendar(anio, mes):
        cols = st.columns(7)
        for col, dia in zip(cols, semana):
            if dia.month != mes:
                continue  # celda vacía fuera del mes
            with col:
                res = por_fecha.get(dia.isoformat())
                etiqueta = str(dia.day)
                if res is not None:
                    saldo = calcular_saldo(res)
                    clave_color = color_dia(saldo)
                    colores_dias[etiqueta] = clave_color
                    ayuda = (
                        f"{res.nombre_cliente} — {COLORES_SALDO[clave_color][2]}"
                        f" — Saldo: {fmt_monto(saldo)}"
                    )
                else:
                    ayuda = "Sin reserva — pulsa para crear una"
                seleccionado = st.session_state.dia_sel == dia
                if seleccionado:
                    dia_seleccionado = etiqueta
                if st.button(
                    etiqueta,
                    key=f"dia_{espacio}_{anio}_{mes}_{dia.day}",
                    type="primary" if seleccionado else "secondary",
                    use_container_width=True,
                    help=ayuda,
                ):
                    if res is not None:
                        _abrir_reserva(res.id)
                    elif dia < date.today():
                        # Día pasado sin reserva: no hay nada que mostrar ni
                        # que crear (las reservas no aceptan fechas pasadas).
                        st.session_state.info_sin_evento = dia
                        st.session_state.dia_sel = None
                        st.session_state.reserva_sel = None
                    else:
                        st.session_state.dia_sel = dia
                        st.session_state.reserva_sel = None
                        st.session_state.info_sin_evento = None
                        st.session_state.confirmar_pago = None
                        st.session_state.confirmar_reserva = False
                    st.rerun()

    _leyenda_y_boton_alta(reservas_espacio, espacio)
    _pintar_colores_dias(colores_dias, dia_seleccionado)


def _selector_espacio() -> str:
    """Botones para cambiar de espacio; el activo queda resaltado."""
    cols = st.columns(len(ESPACIOS))
    for col, esp in zip(cols, ESPACIOS):
        activo = st.session_state.espacio_sel == esp
        if col.button(
            PRECIOS[esp]["nombre"],
            key=f"esp_bot_{esp}",
            type="primary" if activo else "secondary",
            use_container_width=True,
        ):
            if not activo:
                st.session_state.espacio_sel = esp
                _limpiar_selecciones()
                st.rerun()
    return st.session_state.espacio_sel


def _scroll_a_formulario() -> None:
    """Inyecta el JS que baja hasta el formulario de nueva reserva."""
    components.html(_JS_SCROLL_FORM, height=0)


# ---------------------------------------------------------------------------
# Selector de todos los eventos del espacio (RF-13)
# ---------------------------------------------------------------------------

def _al_cambiar_evento() -> None:
    # El callback lee el valor actualizado del widget directamente del estado.
    espacio = st.session_state.espacio_sel
    _abrir_reserva(st.session_state[f"sel_evento_{espacio}"])


def _selector_eventos(reservas_espacio: list[Reserva], espacio: str) -> None:
    if not reservas_espacio:
        return
    ids = [r.id for r in reservas_espacio]  # el backend ya viene ordenado por fecha
    por_id = {r.id: r for r in reservas_espacio}
    clave = f"sel_evento_{espacio}"

    # Evita valores obsoletos en el estado (p. ej. una reserva eliminada).
    # Esto se hace ANTES de instanciar el selectbox, por eso es seguro.
    if st.session_state.get(clave) not in ids:
        st.session_state[clave] = ids[0]

    st.selectbox(
        "Ver Detalle / Gestionar Evento",
        options=ids,
        format_func=lambda rid: (
            f"{fmt_fecha_corta(por_id[rid].fecha)} · {por_id[rid].nombre_cliente} "
            f"· Saldo {fmt_monto(calcular_saldo(por_id[rid]))}"
        ),
        key=clave,
        on_change=_al_cambiar_evento,
    )


# ---------------------------------------------------------------------------
# Detalle y gestión de una reserva (RF-8 a RF-12)
# ---------------------------------------------------------------------------

def _detalle(res: Reserva, backend: SupabaseBackend,
             reservas_espacio: list[Reserva]) -> None:
    espacio = res.espacio

    if st.button("← Volver al calendario"):
        st.session_state.reserva_sel = None
        st.session_state.dia_sel = None
        st.rerun()

    total = calcular_total(res)
    saldo = calcular_saldo(res)
    pagado = total_abonos(res)

    st.header(f"Reserva de {res.nombre_cliente}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fecha del evento", fmt_fecha_corta(res.fecha))
    c2.metric("Total", fmt_monto(total))
    c3.metric("Pagado", fmt_monto(pagado))
    c4.metric("Saldo pendiente", fmt_monto(saldo))

    with st.container(border=True):
        st.write(
            f"**Espacio:** {PRECIOS[espacio]['nombre']}  ·  "
            f"**Teléfono:** {res.telefono or '—'}"
        )
        st.write(
            f"**Costo Renta Base:** {fmt_monto(res.costo_base)}  ·  "
            f"**Horas Extras:** {res.horas_extras} "
            f"({fmt_monto(res.horas_extras * PRECIOS[espacio]['hora_extra'])})  ·  "
            f"**Paquetes:** {res.paquetes} "
            f"({fmt_monto(res.paquetes * PRECIOS[espacio]['paquete'])})"
        )
        st.write(
            f"**Concepto Extra:** {res.concepto_extra or '—'}  ·  "
            f"**Monto Extra:** {fmt_monto(res.monto_extra)}"
        )

    # -- Historial de pagos (RF-8, RF-9, RF-10) -----------------------------
    st.subheader("Historial de pagos")
    if not res.pagos:
        st.caption("Sin abonos registrados.")
    else:
        h1, h2, h3, h4 = st.columns([2, 2, 4, 1])
        h1.markdown("**Fecha**")
        h2.markdown("**Monto**")
        h3.markdown("**Nota**")
        h4.markdown("")
        for pago in res.pagos:
            c_fecha, c_monto, c_nota, c_boton = st.columns([2, 2, 4, 1])
            c_fecha.write(fmt_fecha_corta(pago.fecha))
            c_monto.write(fmt_monto(pago.monto))
            c_nota.write(pago.nota or "—")
            if c_boton.button(
                "🗑",
                key=f"del_pago_{pago.id}",
                help="Eliminar este abono",
            ):
                st.session_state.confirmar_pago = pago.id
                st.rerun()

    if st.session_state.confirmar_pago:
        pid = st.session_state.confirmar_pago
        pago = next((p for p in res.pagos if p.id == pid), None)
        if pago is None:
            st.session_state.confirmar_pago = None
        else:
            st.warning(
                f"¿Eliminar el abono de {fmt_monto(pago.monto)} "
                f"del {fmt_fecha_corta(pago.fecha)}? El saldo se recalculará."
            )
            b1, b2, _ = st.columns([1, 1, 6])
            if b1.button("Sí, eliminar", type="primary", key="conf_pago_si"):
                res.pagos = [p for p in res.pagos if p.id != pid]
                try:
                    backend.actualizar(res)
                except ErrorSupabase as exc:
                    res.pagos.append(pago)
                    st.session_state.flash = (
                        "error", f"No se pudo eliminar el abono: {exc}"
                    )
                else:
                    st.session_state.flash = (
                        "ok", "Abono eliminado. Saldo recalculado."
                    )
                st.session_state.confirmar_pago = None
                st.rerun()
            if b2.button("Cancelar", key="conf_pago_no"):
                st.session_state.confirmar_pago = None
                st.rerun()

    # -- Registrar abono (RF-9): solo si queda saldo pendiente -----------------
    # Si la reserva está liquidada (o sobra dinero), no se muestra; si se
    # editan los detalles y queda un saldo, reaparece automáticamente.
    if saldo > 0:
        st.subheader("Registrar abono")
        # La clave del formulario incluye una versión que avanza tras cada
        # abono exitoso: así el formulario se muestra vacío la próxima vez.
        version_key = f"abono_version_{res.id}"
        version = st.session_state.get(version_key, 0)
        prefijo = f"abono_{res.id}_v{version}"
        with st.form("form_abono"):
            monto = st.number_input(
                "Monto del abono *",
                min_value=0.0, step=100.0, format="%.2f",
                key=f"{prefijo}_monto",
            )
            fecha_pago = st.date_input(
                "Fecha del abono *", value=date.today(),
                key=f"{prefijo}_fecha",
            )
            nota = st.text_input(
                "Nota (opcional)", key=f"{prefijo}_nota",
            )
            enviado = st.form_submit_button("Registrar abono", type="primary")
        if enviado:
            error = validar_abono(res, float(monto))
            if error:
                st.session_state.flash = ("error", error)
            else:
                res.pagos.append(
                    nuevo_pago(fecha_pago.isoformat(), float(monto), nota.strip())
                )
                try:
                    backend.actualizar(res)
                except ErrorSupabase as exc:
                    res.pagos.pop()
                    st.session_state.flash = (
                        "error", f"No se pudo registrar el abono: {exc}"
                    )
                else:
                    # Avanza la versión del formulario: se mostrará vacío.
                    st.session_state[version_key] = version + 1
                    st.session_state.flash = (
                        "ok", f"Abono de {fmt_monto(monto)} registrado. "
                        f"Saldo restante: {fmt_monto(calcular_saldo(res))}."
                    )
            st.rerun()

    # -- Editar reserva (RF-11) ------------------------------------------------
    st.subheader("Editar reserva")
    st.caption("* Campos obligatorios")

    if st.button(
        "⋮",
        key=f"toggle_avanzado_{res.id}",
        help="Mostrar u ocultar nombre, teléfono, fecha y costo base",
    ):
        st.session_state.edit_avanzado = not st.session_state.edit_avanzado
        st.rerun()

    prefijo_edit = f"edit_{res.id}"
    with st.form("form_editar"):
        if st.session_state.edit_avanzado:
            nombre = st.text_input(
                "Nombre del Cliente *", value=res.nombre_cliente,
                key=f"{prefijo_edit}_nombre",
            )
            telefono = st.text_input(
                "Teléfono de Contacto", value=res.telefono,
                key=f"{prefijo_edit}_tel",
            )
            fecha_evt = st.date_input(
                "Fecha del evento *", value=_fecha(res.fecha),
                key=f"{prefijo_edit}_fecha",
            )
            costo_base = st.number_input(
                "Costo Renta Base *",
                min_value=0.0, step=100.0, format="%.2f",
                value=float(res.costo_base),
                key=f"{prefijo_edit}_base",
            )
        else:
            nombre = res.nombre_cliente
            telefono = res.telefono
            fecha_evt = _fecha(res.fecha)
            costo_base = res.costo_base

        horas = st.number_input(
            "Horas Extras", min_value=0, step=1, value=int(res.horas_extras),
            key=f"{prefijo_edit}_horas",
        )
        paquetes = st.number_input(
            "Paquetes (1 mesa / 10 sillas)",
            min_value=0, step=1, value=int(res.paquetes),
            key=f"{prefijo_edit}_paquetes",
        )
        concepto = st.text_input(
            "Concepto Extra Personalizado", value=res.concepto_extra,
            key=f"{prefijo_edit}_concepto",
        )
        monto_extra = st.number_input(
            "Monto Extra Personalizado",
            min_value=0.0, step=50.0, format="%.2f",
            value=float(res.monto_extra),
            key=f"{prefijo_edit}_monto_extra",
        )
        guardar = st.form_submit_button("Guardar cambios", type="primary")

    if guardar:
        nueva = replace(
            res,
            nombre_cliente=nombre.strip(),
            telefono=telefono.strip(),
            fecha=fecha_evt.isoformat(),
            costo_base=float(costo_base),
            horas_extras=int(horas),
            paquetes=int(paquetes),
            concepto_extra=concepto.strip(),
            monto_extra=float(monto_extra),
        )
        error = validar_edicion(nueva)
        if error is None and dia_ocupado(
            reservas_espacio, nueva.espacio, nueva.fecha, excluir_id=nueva.id
        ):
            error = (
                "El día ya está ocupado en este espacio: ya existe otra "
                "reserva en esa fecha."
            )
        if error:
            st.session_state.flash = ("error", f"No se guardaron los cambios: {error}")
        else:
            try:
                backend.actualizar(nueva)
            except ErrorSupabase as exc:
                st.session_state.flash = (
                    "error", f"No se pudieron guardar los cambios: {exc}"
                )
            else:
                st.session_state.flash = (
                    "ok", "Cambios guardados. Total y saldo recalculados."
                )
        st.rerun()

    # -- Eliminar reserva (RF-12): al final, en rojo, con confirmación ---------
    if st.button(
        "🗑 Eliminar reserva",
        key=f"pedir_borrar_{res.id}",
        help="Eliminar la reserva y todo su historial de pagos",
    ):
        st.session_state.confirmar_reserva = True
        st.rerun()

    if st.session_state.confirmar_reserva:
        st.warning(
            "¿Eliminar esta reserva **y todo su historial de pagos**? "
            "Esta acción no se puede deshacer."
        )
        b1, b2, _ = st.columns([1, 1, 6])
        if b1.button("Sí, eliminar", type="primary", key="conf_res_si"):
            try:
                backend.eliminar(res.id)
            except ErrorSupabase as exc:
                st.session_state.flash = (
                    "error", f"No se pudo eliminar la reserva: {exc}"
                )
            else:
                st.session_state.reserva_sel = None
                st.session_state.dia_sel = None
                st.session_state.flash = (
                    "ok", f"Reserva de {res.nombre_cliente} eliminada."
                )
            st.session_state.confirmar_reserva = False
            st.rerun()
        if b2.button("Cancelar", key="conf_res_no"):
            st.session_state.confirmar_reserva = False
            st.rerun()

    components.html(_JS_BOTON_ROJO, height=0)


# ---------------------------------------------------------------------------
# Nueva reserva (RF-3, RF-6, RF-7, RF-15)
# ---------------------------------------------------------------------------

def _formulario_nueva(dia: date, backend: SupabaseBackend,
                     reservas_espacio: list[Reserva], espacio: str) -> None:
    precio = PRECIOS[espacio]
    hoy = date.today()

    # Ancla para el autoscroll del botón «Agregar fecha».
    st.markdown('<div id="form-nueva"></div>', unsafe_allow_html=True)
    st.header(f"Nueva reserva — {fmt_fecha_larga(dia.isoformat())}")
    if st.button("✖ Cancelar"):
        st.session_state.dia_sel = None
        st.rerun()

    st.caption("* Campos obligatorios")
    prefijo = f"nueva_{espacio}_{dia.isoformat()}"
    with st.form("form_nueva"):
        nombre = st.text_input(
            "Nombre del Cliente *", key=f"{prefijo}_nombre",
        )
        telefono = st.text_input(
            "Teléfono de Contacto", key=f"{prefijo}_tel",
        )
        fecha_evt = st.date_input(
            "Fecha del evento *", value=dia, min_value=hoy,
            key=f"{prefijo}_fecha",
        )
        costo_base = st.number_input(
            "Costo Renta Base *",
            min_value=0.0, step=100.0, format="%.2f",
            value=float(precio["base"]),
            key=f"{prefijo}_base",
        )
        horas = st.number_input(
            "Horas Extras", min_value=0, step=1, value=0,
            key=f"{prefijo}_horas",
        )
        paquetes = st.number_input(
            "Paquetes (1 mesa / 10 sillas)",
            min_value=0, step=1, value=0,
            key=f"{prefijo}_paquetes",
        )
        concepto = st.text_input(
            "Concepto Extra Personalizado", key=f"{prefijo}_concepto",
        )
        monto_extra = st.number_input(
            "Monto Extra Personalizado",
            min_value=0.0, step=50.0, format="%.2f", value=0.0,
            key=f"{prefijo}_monto_extra",
        )
        anticipo = st.number_input(
            "Anticipo / Primer Pago Recibido",
            min_value=0.0, step=100.0, format="%.2f", value=0.0,
            key=f"{prefijo}_anticipo",
        )
        enviado = st.form_submit_button("Guardar reserva", type="primary")

    if not enviado:
        return

    res = Reserva(
        id=nuevo_id(),
        espacio=espacio,
        nombre_cliente=nombre.strip(),
        telefono=telefono.strip(),
        fecha=fecha_evt.isoformat(),
        costo_base=float(costo_base),
        horas_extras=int(horas),
        paquetes=int(paquetes),
        concepto_extra=concepto.strip(),
        monto_extra=float(monto_extra),
        pagos=[],
    )

    errores = validar_reserva(res, hoy)
    if dia_ocupado(reservas_espacio, res.espacio, res.fecha):
        errores.append(
            "Día ya ocupado: ya existe una reserva en ese espacio para esa fecha."
        )
    if not errores:
        error_anticipo = validar_anticipo(calcular_total(res), float(anticipo))
        if error_anticipo:
            errores.append(error_anticipo)

    if errores:
        # Sin recargar: el formulario conserva lo escrito y se muestra el error.
        st.error(
            "No se guardó la reserva:\n\n"
            + "\n".join(f"- {e}" for e in errores)
        )
        return

    if float(anticipo) > 0:
        res.pagos.append(nuevo_pago(hoy.isoformat(), float(anticipo), "Anticipo"))

    try:
        backend.crear(res)
    except ErrorSupabase as exc:
        st.error(f"No se pudo guardar la reserva: {exc}")
        return

    # Abre el detalle de la reserva creada. (El formulario no se limpiará a
    # mano: ese día ya queda ocupado, así que nunca se volverá a abrir.)
    st.session_state.dia_sel = None
    st.session_state.confirmar_pago = None
    st.session_state.confirmar_reserva = False
    st.session_state.edit_avanzado = False
    _abrir_reserva(res.id)
    st.session_state.flash = (
        "ok",
        f"Reserva de {res.nombre_cliente} guardada. "
        f"Total {fmt_monto(calcular_total(res))}.",
    )
    st.rerun()


# ---------------------------------------------------------------------------
# Aplicación
# ---------------------------------------------------------------------------

def main() -> None:
    _iniciar_estado()
    st.markdown(_CSS_COMPACTA, unsafe_allow_html=True)
    st.title("Control de Reservas y Pagos")
    _mostrar_flash()

    url, anon_key = obtener_credenciales()
    if not url or not anon_key:
        _pantalla_configuracion()
        return

    espacio = _selector_espacio()

    try:
        backend = SupabaseBackend(url, anon_key)
        reservas = backend.listar()
    except ErrorSupabase as exc:
        st.error(f"No se pudieron cargar las reservas: {exc}")
        st.caption(
            "Revisa que `SUPABASE_URL` y `SUPABASE_ANON_KEY` sean correctos "
            "y que la tabla `reservas` exista (archivo `supabase/schema.sql`)."
        )
        return

    reservas_espacio = [r for r in reservas if r.espacio == espacio]

    _selector_eventos(reservas_espacio, espacio)
    st.divider()
    _calendario(reservas_espacio, espacio)
    st.divider()

    # Zona principal: detalle, formulario de nueva reserva o ayuda.
    if st.session_state.reserva_sel:
        res = next(
            (r for r in reservas_espacio if r.id == st.session_state.reserva_sel),
            None,
        )
        if res is None:
            st.session_state.reserva_sel = None
            st.rerun()
        else:
            _detalle(res, backend, reservas_espacio)
    elif st.session_state.dia_sel:
        _formulario_nueva(
            st.session_state.dia_sel, backend, reservas_espacio, espacio
        )
    elif st.session_state.info_sin_evento:
        dia = st.session_state.info_sin_evento
        st.info(
            f"No hay información de esta fecha "
            f"({fmt_fecha_larga(dia.isoformat())}): no hubo evento registrado."
        )
    else:
        st.info(
            "Pulsa un día del calendario o el botón «➕ Agregar fecha» para "
            "**crear una reserva**, o usa «Ver Detalle / Gestionar Evento» "
            "para abrir una reserva existente."
        )

    # Auto-scroll al formulario cuando se creó una reserva con «Agregar fecha».
    scroll = st.session_state.scroll_a_form
    st.session_state.scroll_a_form = False
    if scroll and st.session_state.dia_sel:
        _scroll_a_formulario()


if __name__ == "__main__":
    main()