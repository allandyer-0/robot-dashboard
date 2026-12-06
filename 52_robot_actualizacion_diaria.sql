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
-- La clave se genera aquí mismo al azar y se muestra al final (no hay que escribir nada).
-- ---------------------------------------------------------------------
drop table if exists pg_temp.clave_robot;
create temp table clave_robot as select md5(random()::text || clock_timestamp()::text) || substr(md5(random()::text), 1, 8) as clave;
do $$ declare c text := (select clave from clave_robot); begin
  if not exists (select 1 from pg_roles where rolname = 'robot_carga') then
    execute format('create role robot_carga login password %L', c);
  else
    execute format('alter role robot_carga login password %L', c);
  end if;
end $$;
grant usage on schema public to robot_carga;
grant select, insert, update, delete, truncate on public.racionalizar_obra, public.obra_fechas, public.obra_geo, public.obra_desactivada,
  public.obra_extra, public.obra_detalle, public.obra_recibida to robot_carga;
grant select, insert, update on public.datos_actualizacion to robot_carga;
-- Solo puede VER el CUI de las obras priorizadas (para no retirarlas nunca), nada más de esas tablas
grant select (cui) on public.priorizacion_libre, public.pedido to robot_carga;
drop policy if exists robot_carga_ver_cui on public.priorizacion_libre;
create policy robot_carga_ver_cui on public.priorizacion_libre for select to robot_carga using (true);
drop policy if exists robot_carga_ver_cui on public.pedido;
create policy robot_carga_ver_cui on public.pedido for select to robot_carga using (true);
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

-- Copie esta clave: va en la conexión del robot (GitHub → secret SUPABASE_DB_URL)
select clave as "CLAVE DEL ROBOT" from clave_robot;
