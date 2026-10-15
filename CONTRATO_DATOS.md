# Contrato de datos consola ↔ base de datos

La consola **no lee las tablas del modelo directamente**: lee unas pocas vistas del esquema
`consola`, que mantiene quien lleva la base de datos (P1). Así el modelo (`raw`/`core`/`publico`)
puede cambiar sin romper la consola, y el rol de la consola solo ve lo que necesita.

## Roles

| Rol | Para qué | Privilegios |
|---|---|---|
| `consola_lectura` | Lecturas de la línea temporal, gráficas, grafo, reglas | `USAGE` en `consola` (y en los esquemas que lean las reglas) + `SELECT` en sus vistas. Nada más. |
| `consola_app` | Estado propio de la consola (alertas, notas, usuarios, auditoría) | Dueño de `consola_app` (lo crea `sql/01_consola_app.sql`). Sin acceso a los datos del reto. |

Las contraseñas se ponen con `ALTER ROLE ... PASSWORD` en el servidor y llegan a la consola solo
por variables de entorno (`CONSOLA_DSN_LECTURA`, `CONSOLA_DSN_APP`). Nunca en el repositorio.

## Vistas que necesita la consola (esquema `consola`)

Los nombres y tipos de columna son obligatorios; el contenido lo decide P1. Todas en UTC.

### `consola.v_eventos`: línea temporal y gráficas de volumen

| Columna | Tipo | Notas |
|---|---|---|
| `event_id` | `bigint` | único y estable |
| `ts` | `timestamptz` | **índice** (o partición) por `ts` imprescindible |
| `source` | `text` | `firewall`, `vpn`, `proxy`, `dns`, `email`, `edr`, `winsec`, `dbaudit`, `sandbox`, `badges` |
| `event_type` | `text` | vocabulario de `docs/esquema_canonico.sql` |
| `host` | `text` | nombre corto del equipo (`hosts.csv`) o `NULL` |
| `user_name` | `text` | cuenta sin dominio o `NULL` |
| `src_ip`, `dst_ip` | `text` | |
| `domain_name` | `text` | |
| `action` | `text` | |
| `detalle` | `text` | resumen legible: cmdline, URL, sentencia SQL, asunto… (**ya enmascarado** si contiene identidades TLP:RED) |
| `raw` | `jsonb` | registro original (se pide solo de un evento cada vez) |

Índices recomendados: `(ts)`, `(host, ts)`, `(user_name, ts)`, `(source, ts)`.

### `consola.v_movimiento_lateral`: grafo y rutas

Inicios de sesión remotos de equipo a equipo (p. ej. winsec 4624 tipo 3/10, 4648, uso de
recursos `ADMIN$`/`C$`, servicios remotos…).

| Columna | Tipo |
|---|---|
| `event_id` | `bigint` |
| `ts` | `timestamptz` |
| `src_host` | `text` |
| `dst_host` | `text` |
| `user_name` | `text` |
| `metodo` | `text` (p. ej. `logon-3`, `logon-10`, `smb-admin$`, `psexec`) |

### `consola.v_usuarios` y `consola.v_equipos`: listas para los filtros

- `v_usuarios(user_name text, departamento text, puesto text)`: **sin** nombre ni apellidos.
- `v_equipos(host text, ip text, tipo text, departamento text)`.

## Reglas de detección (`app/reglas/*.sql`)

Cada fichero es una consulta con esta cabecera, ejecutada con el rol `consola_lectura`:

```sql
-- rule_id:   GSEC-R-001
-- title:     Texto corto
-- technique: T1071.001
-- severity:  low | medium | high | critical
SELECT ts, host, user_name, src_ip, detail, event_ids FROM ...
```

`event_ids` (`bigint[]`) es opcional. Cada fila es una alerta. Si la regla lee esquemas distintos
de `consola`, P1 tiene que dar `SELECT` a `consola_lectura` sobre ellos.
