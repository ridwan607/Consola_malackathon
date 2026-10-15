-- rule_id:   GSEC-R-002
-- title:     Volumen nocturno anomalo de eventos de auditoria de base de datos por una cuenta
-- technique: T1213
-- severity:  high
-- Hipotesis: una cuenta que genera mas de 1000 eventos de auditoria de base de datos
--   (fuente dbaudit) en una hora entre las 00:00 y las 06:00 UTC esta extrayendo datos
--   en masa de repositorios de informacion.
-- Falsos positivos: procesos batch nocturnos (copias logicas, cargas de informes, ETL,
--   replicacion) que usan una cuenta de servicio con mucho volumen. Antes de cerrar,
--   revisar el calendario de tareas de la cuenta. Las granjas de sandbox (hosts que empiezan
--   por sbx) se excluyen porque generan volumen por diseno.
-- Ventana: horas naturales en UTC. Las horas 00 a 05 cubren el intervalo [00:00, 06:00).
-- Eventos sin host: se mantienen (no hay evidencia de que sean sandbox).
-- event_ids: los primeros 1000 por id, para acotar el tamano de la alerta.
WITH eventos AS (
    SELECT event_id, ts, host, user_name, src_ip,
           date_trunc('hour', ts AT TIME ZONE 'UTC') AS hora
    FROM consola.v_eventos
    WHERE source = 'dbaudit'
      AND user_name IS NOT NULL
      AND COALESCE(host, '') NOT ILIKE 'sbx%'
)
SELECT min(ts) AS ts,
       min(host) AS host,
       user_name,
       min(src_ip) AS src_ip,
       'eventos dbaudit en la hora: ' || count(*)::text
           || ', equipos distintos: ' || count(DISTINCT host)::text AS detail,
       (array_agg(event_id ORDER BY event_id))[1:1000] AS event_ids
FROM eventos
WHERE extract(hour FROM hora) BETWEEN 0 AND 5
GROUP BY hora, user_name
HAVING count(*) > 1000
ORDER BY min(ts)
