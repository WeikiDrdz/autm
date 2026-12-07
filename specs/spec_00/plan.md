# Plan 00 — Control de Reservas y Pagos
Estado: **aprobado** — el usuario confirmó (2026-12-07): la app se despliega en Streamlit Cloud y la base de datos es Supabase (única fuente de datos).

## Stack
- **App:** Streamlit (Python 3.11+), desplegada en Streamlit Cloud.
- **Persistencia:** Supabase (tabla `reservas`), vía REST API (`requests`). Única fuente de datos; no hay almacenamiento local.
- **Credenciales:** `SUPABASE_URL` y `SUPABASE_ANON_KEY`, leídas de `st.secrets` (Streamlit Cloud) o de variables de entorno (local, vía `.streamlit/secrets.toml`).
- **Tests:** `python -m unittest discover -s tests` (librería estándar, sin dependencias extra). El backend Supabase se prueba con `unittest.mock` (sin conexión real).

## Archivos y responsabilidades

| Archivo | Responsabilidad | RF cubiertos |
|---|---|---|
| `app.py` | Interfaz Streamlit: título, selector de espacio, calendario, formulario, detalle/gestión | RF-1, RF-2, RF-3, RF-6, RF-7, RF-8, RF-9, RF-10, RF-11, RF-12, RF-13, RF-15, RF-16, NFR-1, NFR-2 |
| `data.py` | Modelo de datos, cálculos, validaciones y cliente Supabase | RF-4, RF-5, RF-14, RF-15, RF-16, NFR-3, NFR-4 |
| `supabase/schema.sql` | Script SQL para crear la tabla `reservas` (con RLS) en Supabase | RF-14, NFR-3 |
| `tests/test_data.py` | Tests de unidad de la lógica y del backend Supabase (mocks) | RF-4, RF-5, RF-7, RF-14, RF-15, RF-16 |
| `requirements.txt` | Dependencias (streamlit, requests) | — |
| `README.md` | Cómo correr en local y desplegar (Streamlit Cloud + Supabase) | NFR-3 |
| `.gitignore` | venv, \_\_pycache\_\_, `.streamlit/secrets.toml`, `.env` | — |

## Modelo de datos

```python
@dataclass
class Pago:
    id: str          # uuid
    fecha: str       # YYYY-MM-DD
    monto: float
    nota: str        # opcional

@dataclass
class Reserva:
    id: str
    espacio: str     # "quinta_la_luz" | "salon_gema"
    nombre_cliente: str
    telefono: str
    fecha: str       # YYYY-MM-DD
    costo_base: float
    horas_extras: int
    paquetes: int
    concepto_extra: str
    monto_extra: float
    pagos: list[Pago]
```

## Tabla `reservas` en Supabase
- Una sola tabla con la columna `pagos` como JSON (los pagos son parte de la reserva).
- Columnas: `id` (text PK), `espacio`, `nombre_cliente`, `telefono`, `fecha`
  (YYYY-MM-DD), `costo_base`, `horas_extras`, `paquetes`, `concepto_extra`,
  `monto_extra`, `pagos` (jsonb).
- Script listo en `supabase/schema.sql` (incluye índices y políticas RLS).
- La app usa la clave `anon` sin login (fuera de alcance): RLS permisivo.
  Cualquier persona con la URL de la app podría leer/escribir → no se
  comparte la URL.

## Precios fijos (data.py)

```python
PRECIOS = {
    "quinta_la_luz": {"base": 7500.00, "hora_extra": 1000.00, "paquete": 120.00},
    "salon_gema":    {"base": 9000.00, "hora_extra": 1500.00, "paquete": 120.00},
}
```

## Funciones puras (con "hoy" como parámetro)

```python
def calcular_total(res: Reserva) -> float
def calcular_saldo(res: Reserva) -> float
def validar_reserva(res: Reserva, hoy: date) -> list[str]   # errores: nombre vacío, fecha sin presente/futura, montos negativos, costo_base <= 0
def dia_ocupado(reservas: list[Reserva], espacio: str, fecha: str, excluir_id: str | None = None) -> bool
def color_dia(saldo: float) -> str                            # "pagado" | "debe_poco" | "debe_mucho"
def validar_abono(res: Reserva, monto: float) -> str | None   # "dando de más" si saldo - monto < 0
def validar_edicion(res: Reserva) -> str | None               # "dando de más" si nuevo_total < suma(abonos); no exige fecha futura (permite corregir registros)
def validar_anticipo(total: float, anticipo: float) -> str | None
```

## Algoritmos en pseudocódigo

**Calendario (app.py):**
```
mes_visible = estado del usuario (mes, año)
Para cada día del mes_visible:
    res = buscar(reservas_del_espacio, fecha=día)
    Si res existe: color = color_dia(calcular_saldo(res))   # 🟢 / 🟡 / 🔴
    Si no: sin marcar
Pulsar un día con reserva abre su detalle; un día libre abre el alta.
```

**Crear reserva (app.py + data.py):**
```
Si validar_reserva(res, hoy) != []: mostrar errores y no guardar
Si dia_ocupado(reservas, espacio, fecha): avisar "día ya ocupado" y no guardar
Si anticipo > calcular_total(res): avisar "dando de más" y no guardar
Si no hay errores: guardar la reserva; el anticipo es el primer pago (si anticipo > 0)
```

**Registrar abono (app.py + data.py):**
```
Si validar_abono(res, monto) != None: avisar "dando de más" y no guardar
Si no: agregar pago {fecha, monto, nota} al historial y guardar
```

**Editar reserva (app.py + data.py):**
```
Si validar_edicion(res) != None: avisar "dando de más" y no guardar
Si la nueva fecha cae en un día ya ocupado (otra reserva): avisar y no guardar
Si no: guardar los cambios; Total y Saldo se recalculan
```

## Persistencia (Supabase)
- Cliente REST en `data.py` (`SupabaseBackend`): `requests` con header
  `Authorization: Bearer <anon_key>` contra `{SUPABASE_URL}/rest/v1/reservas`.
- Operaciones: SELECT (listar), POST (crear), PUT (actualizar), DELETE (eliminar).
- Errores HTTP se traducen a `ErrorSupabase` con mensaje legible; la app los
  muestra y sugiere revisar credenciales/esquema.
- Si faltan credenciales, la app muestra la pantalla de configuración (pasos
  del README) en lugar de fallar.
- Los montos y fechas se validan en la app **y** con constraints en la tabla.

## Decisiones justificadas (con alternativa descartada)

1. **Supabase como única base de datos.**
   - Descartada: persistencia híbrida (JSON local + Supabase conmutable con
     `STORAGE_BACKEND`).
   - Justificación: el usuario confirmó (2026-12-07) que la app se sube a
     Streamlit Cloud con la base en Supabase "para que se actualice". Un solo
     backend = menos código, menos confusión para la administradora (constitución:
     simplicidad primero). NFR-4 (datos versionados en Git) queda satisfecho por
     la persistencia en la nube: los datos ya no viven en el repositorio.
2. **JSON local descartado** (como formato de persistencia). La tabla `reservas`
   guarda los pagos como columna JSON, que sí aprovecha Postgres.
3. **Streamlit.** Descartada: Flask/Django (más boilerplate para una app de un
   solo usuario). Justificación: es un dashboard simple y el destino es
   Streamlit Cloud.
4. **Sin tipo de pago "reverso".** Descartada: registrar reversos como pagos
   negativos. Justificación: el usuario especificó que solo debe existir la
   opción de eliminar un pago del historial.
5. **Tests con `python -m unittest` (librería estándar).** Descartada: pytest
   (dependencia extra sin beneficio aquí).
6. **La UI se verifica ejecutando la app, no con tests automatizados de
   widgets.** Justificación: la lógica de negocio vive en `data.py` y sí se
   prueba (51 tests); los criterios de finalización del spec cubren la
   verificación manual. (Se usó `streamlit.testing.AppTest` como smoke test
   puntual del desarrollo, fuera de la suite del repo.)
7. **`pagos` como columna JSON dentro de `reservas` en Supabase.** Descartada:
   tabla `pagos` separada con FK. Justificación: una sola tabla simplifica el
   cliente REST y el volumen de datos es pequeño.
8. **RLS permisivo con la clave anon.** Descartada: autenticación de usuarios.
   Justificación: fuera de alcance (spec); la advertencia de seguridad queda en
   el README y en los comentarios del schema.

## Estrategia de tests

- `python -m unittest discover -s tests` — se ejecuta antes de marcar cualquier tarea como hecha.
- **Tests de unidad (tests/test_data.py):** cálculos, validaciones y serialización.
- **Tests del backend Supabase:** con `unittest.mock` sobre `requests` (sin conexión real).
- **UI:** verificación manual al ejecutar la app (criterios observables del spec).

## Mapa de cobertura de RF

| RF | Cubierto por |
|---|---|
| RF-1, RF-2, RF-13 | app.py (título, selector, calendario) |
| RF-3, RF-6, RF-7, RF-15, RF-16 | app.py (formulario) + data.py (validaciones) |
| RF-4, RF-5 | data.py (calcular_total / calcular_saldo) |
| RF-8, RF-9, RF-10 | app.py (detalle) + data.py (abono) |
| RF-11, RF-12 | app.py (editar/eliminar) + data.py (validar_edicion) |
| RF-14, NFR-3, NFR-4 | data.py (SupabaseBackend) + supabase/schema.sql + README |
| NFR-1, NFR-2 | app.py (etiquetas en español, formato de montos) |