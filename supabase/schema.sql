-- ============================================================================
-- Esquema de la tabla `reservas` para Supabase — Spec 00 (Control de Reservas
-- y Pagos).
--
-- INSTRUCCIONES:
--   1. Abre tu proyecto en https://supabase.com
--   2. Ve a  SQL Editor  →  New query
--   3. Pega TODO este archivo y pulsa  Run
-- ============================================================================

create table if not exists public.reservas (
  id              text primary key,
  espacio         text not null check (espacio in ('quinta_la_luz', 'salon_gema')),
  nombre_cliente  text not null,
  telefono        text not null default '',
  fecha           text not null check (fecha ~ '^\d{4}-\d{2}-\d{2}$'),
  costo_base      numeric(12, 2) not null check (costo_base > 0),
  horas_extras    integer not null default 0 check (horas_extras >= 0),
  paquetes        integer not null default 0 check (paquetes >= 0),
  concepto_extra  text not null default '',
  monto_extra     numeric(12, 2) not null default 0 check (monto_extra >= 0),
  pagos           jsonb not null default '[]'::jsonb
);

-- Acelera la consulta "reservas de un espacio en un mes".
create index if not exists reservas_espacio_fecha_idx
  on public.reservas (espacio, fecha);

-- ----------------------------------------------------------------------------
-- Seguridad: la app usa una sola clave pública (anon) y no lleva login, así
-- que se habilita el acceso completo con esa clave mediante RLS.
--
-- ADVERTENCIA: cualquier persona con la URL de la app podrá ver y modificar
-- los datos. No compartas la URL pública de la app.
-- ----------------------------------------------------------------------------
alter table public.reservas enable row level security;

drop policy if exists "reservas_select" on public.reservas;
create policy "reservas_select" on public.reservas
  for select using (true);

drop policy if exists "reservas_insert" on public.reservas;
create policy "reservas_insert" on public.reservas
  for insert with check (true);

drop policy if exists "reservas_update" on public.reservas;
create policy "reservas_update" on public.reservas
  for update using (true) with check (true);

drop policy if exists "reservas_delete" on public.reservas;
create policy "reservas_delete" on public.reservas
  for delete using (true);