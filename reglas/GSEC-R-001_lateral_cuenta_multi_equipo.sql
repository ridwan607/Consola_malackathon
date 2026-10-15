-- rule_id:   GSEC-R-001
-- title:     Misma cuenta con inicios de sesion remotos a 3 o mas equipos en una hora
-- technique: T1021.002
-- severity:  high
-- Hipotesis: una cuenta que entra por red (logon tipo 3 o 10) en varios equipos distintos
--   dentro de la misma hora se comporta como movimiento lateral, por ejemplo con
--   credenciales robadas o herramientas que recorren la red.
-- Falsos positivos: cuentas de administracion que hacen mantenimiento legitimo (inventario,
--   parcheo, copias de seguridad) y cuentas de servicio que atienden varios servidores.
--   Antes de cerrar, comprobar si la cuenta tiene una tarea programada conocida. Si lo es,
--   puede excluirse aqui por nombre de cuenta, pero dejarlo documentado en la alerta.
-- Ventana: horas naturales en UTC. Un salto que cae a caballo entre dos horas puede quedar
--   partido. Es una limitacion aceptada para mantener la regla simple y reproducible.
-- Columna host: origen del primer salto de la hora. El detalle lista todos los destinos.
-- event_ids: se ordenan por id para que la huella de la alerta sea estable entre ejecuciones.
WITH saltos AS (
    SELECT date_trunc('hour', ts AT TIME ZONE 'UTC') AS hora,
           user_name, src_host, dst_host, event_id, ts
    FROM consola.v_movimiento_lateral
    WHERE metodo IN ('logon-3', 'logon-10')
      AND user_name IS NOT NULL
      AND src_host IS NOT NULL
      AND dst_host IS NOT NULL
      AND src_host <> dst_host
)
SELECT min(ts) AS ts,
       min(src_host) AS host,
       user_name,
       NULL::text AS src_ip,
       'destinos distintos en la hora: ' || count(DISTINCT dst_host)::text
           || ' (' || string_agg(DISTINCT dst_host, ', ' ORDER BY dst_host) || ')' AS detail,
       array_agg(event_id ORDER BY event_id) AS event_ids
FROM saltos
GROUP BY hora, user_name
HAVING count(DISTINCT dst_host) >= 3
ORDER BY min(ts)
