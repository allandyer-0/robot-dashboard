-- =====================================================================
-- 52 · Robot de actualización diaria (GitHub Actions)
-- Correr UNA vez, después del 51. Crea la tabla donde el robot anota la fecha de los datos
-- (el dashboard la muestra: "Datos del MEF al …").
-- =====================================================================
create table if not exists public.datos_actualizacion (
  fuente         text primary key,        -- 'MEF' o 'InfObras'
  fecha_datos    date,                    -- fecha de los datos publicados
  actualizado_at timestamptz,             -- cuándo los cargó el robot
  detalle        text
);
alter table public.datos_actualizacion enable row level security;
drop policy if exists "datos_actualizacion_leer" on public.datos_actualizacion;
create policy "datos_actualizacion_leer" on public.datos_actualizacion for select to authenticated using (true);
insert into public.datos_actualizacion (fuente, fecha_datos, actualizado_at, detalle) values
  ('MEF', '2026-11-30', now(), 'carga manual'), ('InfObras', '2026-12-02', now(), 'carga manual')
on conflict (fuente) do nothing;

-- ---------------------------------------------------------------------
-- Usuario propio del robot: SOLO puede reemplazar los datos del MEF e InfObras.
-- No puede leer ni tocar priorizaciones, pedidos, historial ni usuarios.
-- ANTES de correr: cambie CAMBIE_ESTA_CLAVE por una clave larga (letras y números, sin @ : / ?).
-- ---------------------------------------------------------------------
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'robot_carga') then
    create role robot_carga login password 'CAMBIE_ESTA_CLAVE';
  else
    alter role robot_carga login password 'CAMBIE_ESTA_CLAVE';
  end if;
end $$;
grant usage on schema public to robot_carga;
grant select, insert, truncate on public.racionalizar_obra, public.obra_fechas, public.obra_geo, public.obra_desactivada,
  public.obra_extra, public.obra_detalle, public.obra_recibida to robot_carga;
grant select, insert, update on public.datos_actualizacion to robot_carga;
-- Permiso para recalcular estadísticas (evita que la base se ponga lenta). Si su versión no lo admite, no pasa nada.
do $$ begin
  execute 'grant maintain on public.racionalizar_obra, public.obra_fechas, public.obra_geo, public.obra_desactivada, public.obra_extra, public.obra_detalle, public.obra_recibida to robot_carga';
exception when others then null; end $$;
-- RLS: permiso de escritura solo para el robot en estas tablas
do $$ declare t text; begin
  foreach t in array array['racionalizar_obra','obra_fechas','obra_geo','obra_desactivada','obra_extra','obra_detalle','obra_recibida','datos_actualizacion'] loop
    execute format('drop policy if exists robot_carga_todo on public.%I', t);
    execute format('create policy robot_carga_todo on public.%I for all to robot_carga using (true) with check (true)', t);
  end loop;
end $$;
