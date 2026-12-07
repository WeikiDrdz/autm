# Control de Reservas y Pagos

App web sencilla para gestionar las reservas y pagos de dos espacios:
**Quinta La Luz** y **Salón Gema**. Pensada para una sola administradora,
no técnica: calendario mensual con colores según el saldo, alta de reservas,
abonos, edición y borrado.

- **App:** [Streamlit](https://streamlit.io) (Python 3.11+)
- **Base de datos:** [Supabase](https://supabase.com) (tabla `reservas`, acceso por REST)

## Funcionalidad

- Calendario mensual por espacio, con navegación entre meses. Botones para
  cambiar entre espacios (el activo queda resaltado).
- Días con reserva coloreados según el saldo pendiente (el cuadro se pinta,
  sin emojis): verde pagado · amarillo debe poco (hasta $1,000.00) · rojo
  debe mucho (más de $1,000.00). El monto se ve al pasar el mouse.
- Botón «➕ Agregar fecha»: abre el formulario con la siguiente fecha libre
  y la página baja automáticamente hasta él, sin buscar el día en el
  calendario.
- Los días pasados sin reserva muestran un aviso de «sin evento registrado»
  (las reservas no aceptan fechas pasadas).
- Alta de reservas con cliente, teléfono, fecha, renta base, horas extras,
  paquetes, concepto/monto extra y anticipo (que queda registrado como el
  primer abono).
- Total y saldo calculados automáticamente (nunca se editan a mano).
- Registro y borrado de abonos con historial; bloqueo de abonos que dejarían
  el saldo negativo ("dando de más").
- Edición y borrado de reservas con confirmación; un día no puede tener dos
  reservas en el mismo espacio.

## Requisitos previos

- Python 3.11 o superior.
- Un proyecto en Supabase (gratis) — los pasos están abajo.

## 1. Configurar Supabase (una sola vez)

1. Entra a [supabase.com](https://supabase.com) y crea un proyecto
   (plan gratuito basta).
2. En el menú lateral, abre **SQL Editor** → **New query**.
3. Copia y pega todo el contenido del archivo
   [`supabase/schema.sql`](supabase/schema.sql) y pulsa **Run**.
   Esto crea la tabla `reservas` con sus políticas de acceso.
4. Copia tus credenciales desde **Project Settings → API**:
   - **Project URL** → será tu `SUPABASE_URL`
     (algo como `https://abcxyz.supabase.co`).
   - **anon public** → será tu `SUPABASE_ANON_KEY` (clave larga que empieza
     con `eyJ...`).

> ⚠️ La app no lleva login: cualquiera con la URL de la app podrá ver y
> editar los datos. No compartas la URL pública.

## 2. Configurar las credenciales

En local, crea el archivo `.streamlit/secrets.toml` (no se sube a Git):

```toml
SUPABASE_URL = "https://TU-PROYECTO.supabase.co"
SUPABASE_ANON_KEY = "TU-CLAVE-ANON"
```

(Sustituye los valores por los que copiaste; déjalos entre comillas.)

## 3. Correr en local

```bash
python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Se abre en `http://localhost:8501`.

### Ver una demo visual (antes de configurar Supabase)

Si solo quieres ver cómo se ve la app, con reservas de ejemplo y sin
necesitar credenciales:

```bash
streamlit run demo_app.py
```

Se abre la misma interfaz con datos falsos **en memoria** (no se guarda
nada). La versión real sigue siendo `streamlit run app.py`.

## 4. Desplegar en Streamlit Cloud

1. Sube este repositorio a GitHub (el archivo `.streamlit/secrets.toml` y
   `.venv/` están en `.gitignore`, nunca se subirán).
2. Entra a [share.streamlit.io](https://share.streamlit.io) y crea una nueva
   app apuntando al repositorio (archivo principal: `app.py`).
3. En la app desplegada: **Settings → Secrets** y pega el mismo contenido de
   `secrets.toml`:

   ```toml
   SUPABASE_URL = "https://TU-PROYECTO.supabase.co"
   SUPABASE_ANON_KEY = "TU-CLAVE-ANON"
   ```

4. Despliega. La app leerá los secretos automáticamente y todos los datos
   quedarán en tu Supabase (persisten entre sesiones y dispositivos).

## Ejecutar los tests

```bash
python -m unittest discover -s tests
```

## Estructura del proyecto

```
app.py               Interfaz Streamlit (calendario, formularios, gestión)
demo_app.py          Demo visual sin Supabase (datos de ejemplo en memoria)
data.py              Modelo, cálculos, validaciones y cliente Supabase
supabase/schema.sql  Esquema de la tabla `reservas` para Supabase
tests/test_data.py   Tests de unidad (lógica y backend con mocks)
requirements.txt     Dependencias
```