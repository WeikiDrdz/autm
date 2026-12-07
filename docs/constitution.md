# Constitución del proyecto PAGOSAUT

## Principios
1. **Simplicidad primero.** La app la usará una persona no técnica: pocas decisiones, etiquetas claras, cero jerga.
2. **Los números mandan.** El Total y el Saldo siempre se calculan a partir de los datos de la reserva; nunca se editan a mano.
3. **No perder datos.** Toda reserva y pago debe persistir entre sesiones.
4. **Spec-driven.** Todo cambio pasa por: spec → plan → tareas → código. Lo que no está en la spec no se implementa.

## Reglas de diseño
- Preferir soluciones simples y mantenibles a soluciones complejas.
- Validar entradas en la fuente (campos requeridos, montos no negativos).
- Mostrar estados claros al usuario: éxito, error, confirmación.
- Cada requisito debe ser verificable (criterio medible, no "rápido" ni "bonito").
