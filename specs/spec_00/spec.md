# Spec 00 — Control de Reservas y Pagos
Estado: **aprobado** (2026-12-07) — ver "Notas de aprobación" al final.

## Contexto y objetivo
Gestionar reservas y pagos de dos espacios ("Quinta La Luz" y "Salón Gema") en una app web sencilla, fácil de usar para una persona no técnica. Permite registrar eventos, controlar pagos y saldos, y consultar todo desde un calendario mensual.

## Usuarios
- Administradora (uso principal): gestiona reservas y pagos de los espacios; no es experta en tecnología.

## Historias de usuario
- HU-1. Como administradora, quiero ver un calendario mensual que marque los días con reserva y los colorice según el saldo, para saber de un vistazo cuándo hay eventos y cuánto falta por cobrar.
- HU-2. Como administradora, quiero registrar una nueva reserva con los datos del cliente y los costos, para agendar un evento.
- HU-3. Como administradora, quiero ver el total y el saldo pendiente de cada reserva, para saber cuánto le queda debiendo a cada cliente.
- HU-4. Como administradora, quiero registrar abonos y ver el historial de pagos, para controlar qué se ha pagado.
- HU-5. Como administradora, quiero editar o eliminar una reserva si hay un error o el evento se cancela, para mantener el registro correcto.
- HU-6. Como administradora, quiero alternar entre "Quinta La Luz" y "Salón Gema", para gestionar cada espacio por separado.

## Definiciones
- Abono: pago que reduce la deuda (saldo) de una reserva.
- Saldo: Total de la reserva menos la suma de sus abonos.
- Paquetes: cada paquete equivale a 1 mesa / 10 sillas.
- Día ocupado: día en el que ya existe una reserva en el espacio seleccionado.

## Precios fijos por espacio
| Espacio | Costo Renta Base (por defecto) | Hora extra | Paquete (1 mesa / 10 sillas) |
|---|---|---|---|
| Quinta La Luz | $7500.00 | $1000.00 | $120.00 |
| Salón Gema | $9000.00 | $1500.00 | $120.00 |

## Requisitos funcionales
- RF-1: EL SISTEMA muestra el título "Control de Reservas y Pagos" y un selector para alternar entre "Quinta La Luz" y "Salón Gema".
- RF-2: EL SISTEMA muestra un calendario mensual que permita cambiar de mes. Los días con reserva en el espacio seleccionado quedan marcados según su saldo; los días sin reserva no se marcan:
  - Saldo = 0.00 → color "pagado".
  - 0.00 < saldo ≤ 1000.00 → color "deber poco".
  - Saldo > 1000.00 → color "deber mucho".
- RF-3: EL SISTEMA permite registrar una nueva reserva con: Nombre del Cliente (requerido), Teléfono de Contacto, fecha del evento (año/mes/día, requerida, solo presente o futura), Costo Renta Base (requerido, valor por defecto según el espacio: 7500.00 en Quinta La Luz y 9000.00 en Salón Gema), Horas Extras (por defecto 0), Paquetes (por defecto 0), Concepto Extra Personalizado, Monto Extra Personalizado (por defecto 0.00) y Anticipo/Primer Pago Recibido (por defecto 0.00).
- RF-4: EL SISTEMA calcula el Total como: Costo Renta Base + (Horas Extras × precio hora extra del espacio) + (Paquetes × 120.00) + Monto Extra Personalizado.
- RF-5: EL SISTEMA calcula el Saldo como: Total − (suma de abonos).
- RF-6: CUANDO se guarda una nueva reserva, EL SISTEMA registra el Anticipo/Primer Pago como el primer abono en el historial de pagos.
- RF-7: SI falta algún campo requerido (Nombre del Cliente, fecha del evento, Costo Renta Base) o tiene un valor inválido (montos negativos o fecha pasada), ENTONCES EL SISTEMA no guarda la reserva e indica qué campos están mal.
- RF-8: CUANDO el usuario selecciona una reserva, EL SISTEMA muestra sus datos, Total, Saldo y el historial completo de pagos.
- RF-9: EL SISTEMA permite registrar un nuevo abono con monto, fecha y nota opcional.
- RF-10: EL SISTEMA permite eliminar un abono específico del historial y recalcula el saldo.
- RF-11: EL SISTEMA permite editar los datos de una reserva (todos los campos) y recalcula Total y Saldo. Los campos de extras y montos se muestran por defecto; los demás (nombre, teléfono, fecha, costo base) se muestran detrás de un menú de "tres puntos" junto al botón de eliminar.
- RF-12: EL SISTEMA permite eliminar una reserva, solicitando confirmación antes de borrar.
- RF-13: EL SISTEMA muestra en el calendario las reservas del espacio seleccionado y del mes visible; el selector de "Ver Detalle / Gestionar Evento" muestra todas las reservas del espacio seleccionado (todos los meses).
- RF-14: MIENTRAS la app se usa, EL SISTEMA conserva todos los datos entre sesiones (nada se pierde al cerrarla).
- RF-15: SI se intenta registrar una reserva en un día ya ocupado en el espacio seleccionado, EL SISTEMA lo bloquea y avisa "día ya ocupado".
- RF-16: SI un abono haría el saldo negativo, EL SISTEMA lo bloquea y avisa que se está dando de más.

## Requisitos no funcionales
- NFR-1: La interfaz debe estar en español, con etiquetas claras y todos los campos obligatorios marcados como tales.
- NFR-2: Los montos deben mostrarse siempre con 2 decimales y separador de miles.
- NFR-3: La app debe poder correr en local y desplegarse en la nube.
- NFR-4: Los datos deben persistir y quedar versionados en el repositorio (Git) cuando se usa el almacenamiento local.

## Casos límite
- Un mes sin reservas (calendario vacío, sin errores).
- Varias reservas el mismo día en espacios distintos (permitido; solo se bloquea el repetido en el mismo espacio).
- Saldo que llega a 0 (evento pagado completo).
- Anticipo o abono mayor que el saldo (bloqueado con aviso "dando de más").
- Editar una reserva que ya tiene pagos (el saldo se recalcula; si el nuevo total queda por debajo de lo pagado, se bloquea con aviso).
- Eliminar una reserva que tiene pagos (se borra la reserva con su historial, con confirmación).

## Fuera de alcance
- Facturación, emails/notificaciones, pagos en línea, acceso multiusuario, créditos acumulables a favor del cliente para futuros eventos, reportes.

## Criterios de finalización
- Se puede crear una reserva y aparece en el calendario del mes correcto con su color según saldo.
- No se puede crear dos reservas el mismo día en el mismo espacio.
- El Total y el Saldo calculados coinciden con la fórmula para varios escenarios (con y sin extras).
- Se puede registrar un abono, eliminar un abono, editar y eliminar una reserva; todo persiste al relancar la app.
- Un abono que haría saldo negativo se bloquea con aviso.
- El flujo completo se usa solo con los campos marcados como necesarios.

## Dudas abiertas
- Ninguna. Todas las decisiones quedaron confirmadas con el usuario.

## Notas de aprobación
- 2026-12-07: spec y plan aprobados. El usuario confirmó que la app se
  desplegará en Streamlit Cloud con **Supabase como única base de datos**
  ("para que se actualice"). Consecuencias registradas en plan.md (decisión 1):
  se descartó la persistencia híbrida con JSON local, por lo que NFR-4
  (datos versionados en Git "cuando se usa el almacenamiento local") queda
  satisfecho por la persistencia en Supabase y la cláusula local no aplica.
