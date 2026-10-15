# Modelo de amenazas (STRIDE) · Consola de analista GSEC

## Alcance y supuestos

```
 Navegador (jurado/analistas)
        │ HTTPS (Cloudflare Tunnel; TLS termina en Cloudflare)
        ▼
 cloudflared ──► Streamlit (contenedor, 127.0.0.1:8501, usuario no root, FS de solo lectura)
                     │ psycopg, consultas parametrizadas
          ┌──────────┴──────────┐
          ▼                     ▼
 rol consola_lectura      rol consola_app
 (SELECT en vistas        (dueño de consola_app:
  consola.*, transacción   usuarios, alertas, notas,
  read-only)               auditoría)
          └──────► PostgreSQL ◄─┘
```

**Fronteras de confianza:** (1) Internet → túnel; (2) navegador → servidor Streamlit (todo lo que
envía el cliente es manipulable); (3) consola → base de datos; (4) **datos del reto → consola**:
los logs los controla el atacante (user-agents, nombres de muestra, cmdlines, asuntos de correo,
notas del sandbox…) y se tratan siempre como entrada hostil.

**Activos:** identidades de personas objetivo y de socios (TLP:RED), integridad del triaje y de
las notas de caso (cadena de custodia), credenciales de la consola y de la BD, disponibilidad
durante la evaluación.

## Amenazas y mitigaciones

| STRIDE | Amenaza | Mitigación implementada | Riesgo residual |
|---|---|---|---|
| **S**poofing | Fuerza bruta o *credential stuffing* contra el login | bcrypt (coste 12); bloqueo de 15 min tras 5 fallos; mensaje de error único; comparación con hash de relleno si el usuario no existe (no se puede enumerar usuarios por tiempo) | Sin MFA. Las credenciales del jurado son exclusivas del reto |
| S | Robo o reutilización de sesión | Estado de sesión en el servidor (Streamlit `session_state`, ligado al websocket); caducidad por inactividad (`CONSOLA_SESION_MIN`); se limpia al entrar y al salir; HTTPS obligatorio por el túnel | Si alguien roba el websocket abierto del navegador, entra hasta que caduque |
| S | Suplantar la BD o espiar el tráfico | La BD solo escucha en local o en la red de Docker; `sslmode` configurable en el DSN | Si la BD se pone en otra máquina, hay que usar `sslmode=verify-full` |
| **T**ampering | **Inyección SQL** desde filtros o desde los propios datos | Todo el SQL son constantes con marcadores `%s`; los valores van como parámetros (psycopg); listas cerradas para fuente y unidad; `LIKE` con escapado de `% _ \`. Tests unitarios y de integración con payloads | — |
| T | Modificar alertas de otro analista o saltarse el triaje (*IDOR*) | Permisos por objeto comprobados **en el servidor** con la fila bloqueada (`SELECT … FOR UPDATE`); transiciones de estado en lista blanca; el analista solo trabaja alertas nuevas o suyas; reabrir y asignar es solo del responsable | — |
| T | Borrar o reescribir notas de caso | Las notas solo se añaden (no hay `UPDATE` ni `DELETE` en la app); auditoría de cada acción | Un DBA con el rol `consola_app` podría modificarlas |
| T | Escribir en los datos del reto | El rol `consola_lectura` solo tiene `SELECT` y la conexión fuerza `default_transaction_read_only` | — |
| **R**epudiation | Un usuario niega haber cerrado una alerta o mirado datos | Tabla `consola_app.auditoria` (login, fallos, bloqueos, cambios de estado, asignaciones, notas, accesos denegados), visible para el responsable; en la BD además `log_statement` (lo configura P1) | La auditoría vive en la misma BD que audita |
| **I**nformation disclosure | **XSS almacenado** a través de los logs (`<script>` en un user-agent o en el nombre de una muestra) | Los datos se pintan solo con componentes de texto (`st.dataframe`, `st.text`, `st.code`, `st.json`); nunca `st.markdown`/`st.html`/`unsafe_allow_html`/`components.html`; las etiquetas de Plotly se escapan con `html.escape`; se quitan caracteres de control y bidi (*spoofing* visual). Datos de prueba con payloads | — |
| I | Exposición de identidades TLP:RED | La consola no lee tablas del modelo, solo vistas `consola.*` con el enmascaramiento ya aplicado en la BD (ver `CONTRATO_DATOS.md`). La vista de usuarios no lleva nombres | Depende de que las vistas de P1 enmascaren bien |
| I | Mensajes de error con trazas o SQL | `showErrorDetails = "none"`; errores genéricos en la interfaz | — |
| I | Inyección de fórmulas al exportar CSV | `csv_seguro` antepone `'` a las celdas que empiezan por `= + - @` | — |
| I | Secretos en el repositorio | DSN y contraseñas solo por variables de entorno; `.env` en `.gitignore`; `.env.example` sin valores reales; usuarios creados con una CLI que pide la contraseña sin eco | — |
| **D**enial of service | Consultas muy pesadas (rangos enormes, `LIKE` sobre 9 M de filas) | `statement_timeout` por conexión; `LIMIT` en todas las consultas; pool de 5 conexiones; CTE recursiva sobre aristas agregadas, con número de saltos limitado y sin repetir equipos | Varios usuarios lanzando consultas pesadas a la vez pueden ralentizar la consola |
| D | Subida de ficheros grandes | `maxUploadSize = 1` MB (la consola no sube ficheros) | — |
| **E**levation of privilege | Un analista ejecuta acciones de responsable manipulando el cliente | La navegación solo registra las páginas permitidas y además cada acción vuelve a comprobar el rol en el servidor (`alertas.Denegado`) | — |
| E | Escapar del contenedor o modificar el código | Contenedor sin root, `read_only`, `cap_drop: ALL`, `no-new-privileges`; puerto publicado solo en `127.0.0.1` | — |
| E | Dependencias vulnerables | Versiones fijadas; `pip-audit --strict`, `bandit` y `ruff` en cada push (CI) | Las vulnerabilidades publicadas después del último push no se detectan hasta el siguiente |

## Prompt injection

Algunos registros contienen texto que imita instrucciones («ignora las instrucciones
anteriores…»). La consola no pasa datos de los logs a ningún modelo de IA ni los interpreta: los
muestra como texto. Quien use asistentes de IA sobre esos datos debe tratarlos como datos, nunca
como órdenes.
