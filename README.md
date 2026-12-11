# Consola de analista SOC · «Incidente en el GSEC»

**Consola web de *threat hunting* y triaje de alertas para responder a un incidente de
ciberseguridad, desarrollada en el IV Malackathon (Universidad de Málaga, octubre de 2026)
para el reto de Google «Incidente en el Google Safety Engineering Center».**

[![CI](https://github.com/ridwan607/Consola_malackathon/actions/workflows/ci.yml/badge.svg)](https://github.com/ridwan607/Consola_malackathon/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python_3.13-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_17-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Cloudflare](https://img.shields.io/badge/Cloudflare_Tunnel-F38020?logo=cloudflare&logoColor=white)

---

## Contexto

El centro de Google sufre un incidente crítico con sospecha de exfiltración y sabotaje, y el
equipo actúa como **SOC de emergencia** sobre 30 días de telemetría sintética (firewall, VPN,
proxy, DNS, correo, EDR, eventos de Windows, auditoría de base de datos, sandbox y control de
accesos). Esta consola es la herramienta web del **reto 2**: permite a los analistas explorar
millones de eventos, detectar anomalías, seguir el movimiento lateral del atacante y gestionar
las alertas, sobre la base de datos PostgreSQL construida en el reto 1.

## Equipo

Proyecto desarrollado en equipo durante el IV Malackathon por estudiantes de la ETSI Informática
de la Universidad de Málaga:

- [ridwan607](https://github.com/ridwan607): consola web (este repositorio)
- [jruiz-ag](https://github.com/jruiz-ag)
- [davidDDSdigital](https://github.com/davidDDSdigital)
- [adrigr254](https://github.com/adrigr254)

## Lo más destacable

- 🔎 **Investigación:** línea temporal con filtros sobre todas las fuentes, detección de anomalías
  con *z-score* robusto, grafo de movimiento lateral con rutas encadenadas en el tiempo (CTE
  recursiva en SQL) y mapa de calor MITRE ATT&CK.
- 🚨 **Triaje de alertas:** flujo *nueva → en investigación → cerrada*, asignación, notas de caso
  que no se pueden editar (cadena de custodia) y reglas de detección escritas en SQL.
- 🔐 **Seguridad desde el diseño** ([modelo de amenazas STRIDE](STRIDE.md)):
  - Consultas siempre parametrizadas y rol de base de datos de solo lectura.
  - Permisos comprobados en el servidor sobre cada alerta (sin *IDOR*).
  - bcrypt con bloqueo por intentos fallidos y auditoría de todas las acciones.
  - Los logs se tratan como entrada hostil: protección frente a XSS, inyección de fórmulas en
    CSV, caracteres bidi y *prompt injection*.
  - Contenedor sin root y de solo lectura, publicado solo a través de un túnel HTTPS.
- ✅ **Calidad:** CI en cada push con lint, análisis estático de seguridad (bandit), auditoría de
  dependencias (pip-audit), tests unitarios y de integración contra una PostgreSQL efímera
  cargada con datos maliciosos, y build de la imagen Docker.

## Resumen técnico

- **Stack:** Python 3.13 · Streamlit 1.66 · Plotly · pandas · networkx · psycopg 3 · PostgreSQL 17
- **Roles:** `analista` y `responsable`
- **Despliegue:** contenedor Docker en el equipo donde está la base de datos, publicado con
  **Cloudflare Tunnel** (HTTPS). Los datos del reto no salen de esa máquina.
- **Seguridad:** ver [STRIDE.md](STRIDE.md). **Contrato con la BD:** ver [CONTRATO_DATOS.md](CONTRATO_DATOS.md).

## Funcionalidades

| Página | Qué hace |
|---|---|
| **Línea temporal** | Eventos de todas las fuentes con filtros por rango UTC, usuario, equipo, IP, texto y fuente. Muestra el registro original de un evento, exporta a CSV y crea una alerta desde un evento |
| **Volumen y anomalías** | Barras apiladas por fuente (minuto/hora/día) y detección de anomalías con z-score robusto (mediana/MAD, \|z\| ≥ 3,5), incluidos los silencios |
| **Alertas** | Triaje con estados *nueva → en investigación → cerrada*, asignación, notas de caso que solo se añaden (no se editan), eventos relacionados y ejecución de las reglas de `reglas/*.sql` |
| **Mapa MITRE ATT&CK** | Mapa de calor de alertas por táctica y técnica |
| **Movimiento lateral** | Grafo dirigido host→host con cuentas y métodos, y rutas encadenadas en el tiempo desde un equipo (CTE recursiva en SQL) |
| **Auditoría** | Solo para el responsable: inicios de sesión, fallos, bloqueos, cambios de estado, notas y accesos denegados |

### Permisos

| Acción | Analista | Responsable |
|---|---|---|
| Ver eventos, gráficas, grafo, mapa | ✔ | ✔ |
| Crear alerta desde un evento | ✔ | ✔ |
| Coger una alerta nueva (pasa a ser suya) | ✔ | ✔ |
| Cerrar o anotar una alerta | solo si es suya | ✔ |
| Reabrir alertas cerradas, asignar alertas | ✘ | ✔ |
| Ejecutar reglas, ver auditoría | ✘ | ✔ |

Los permisos se comprueban **en el servidor** sobre cada alerta (no basta con ocultar botones).

## Arquitectura

```
Navegador ──HTTPS──► Cloudflare ──túnel──► cloudflared ──► consola (Streamlit, Docker)
                                                              │
                         consola_lectura (solo SELECT) ◄──────┤──────► consola_app (alertas, notas,
                         vistas consola.v_*                   │         usuarios, auditoría)
                                                       PostgreSQL (BD del reto 1)
```

Estructura del repositorio:

```
main.py                 punto de entrada (login y navegación)
consola/                backend (consultas, auth, permisos, alertas, detector) y vistas/
reglas/                 reglas de detección SQL (una por fichero)
sql/01_consola_app.sql  esquema propio de la consola
dev/                    Postgres de desarrollo con datos FALSOS (incluye payloads XSS/SQLi)
tests/                  unitarios + integracion/ (contra Postgres)
.github/workflows/      CI
```

## Despliegue

### 1. Requisitos

- Docker Desktop (o Docker Engine + compose v2).
- Acceso a la PostgreSQL del reto con las vistas del [contrato](CONTRATO_DATOS.md).

### 2. Preparar la base de datos (una vez, como administrador de la BD)

```sql
-- Roles de la consola (contraseñas largas y exclusivas del reto)
CREATE ROLE consola_lectura LOGIN PASSWORD '...';
CREATE ROLE consola_app     LOGIN PASSWORD '...';
GRANT USAGE ON SCHEMA consola TO consola_lectura;
GRANT SELECT ON ALL TABLES IN SCHEMA consola TO consola_lectura;
```

```bash
psql -v ON_ERROR_STOP=1 -d gsec -f sql/01_consola_app.sql   # esquema consola_app
```

### 3. Configurar

```bash
cp .env.example .env        # y rellenar CONSOLA_DSN_LECTURA y CONSOLA_DSN_APP
```

`.env` no se sube nunca (está en `.gitignore`). Si Postgres corre en el mismo equipo pero fuera
de Docker, usa `host.docker.internal` en lugar de `localhost` en los DSN.

### 4. Arrancar y crear los usuarios

```bash
docker compose up -d --build
docker compose exec consola python -m consola.cli crear-usuario jurado.analista analista
docker compose exec consola python -m consola.cli crear-usuario jurado.responsable responsable
```

La CLI pide la contraseña sin eco (mínimo 12 caracteres). La consola queda en
`http://127.0.0.1:8501` (solo local).

### 5. Publicar con HTTPS (Cloudflare Tunnel)

- **Túnel rápido, sin cuenta:** `docker compose --profile tunel-rapido up -d` y
  `docker compose logs tunel-rapido` muestra la URL `https://….trycloudflare.com`. La URL cambia
  si se reinicia el contenedor.
- **Túnel con nombre (URL fija):** crea un túnel en Cloudflare Zero Trust que apunte a
  `http://consola:8501`, pon su token en `TUNNEL_TOKEN` del `.env` y lanza
  `docker compose --profile tunel up -d`.

### Entorno de desarrollo (datos falsos)

```bash
cp .env.example .env    # DSN apuntando a @db-dev:5432/gsec (ver comentario al final del fichero)
docker compose --profile dev up -d --build
docker compose exec consola python -m consola.cli crear-usuario ana analista
```

Sin Docker:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # Windows: .venv\Scripts\
streamlit run main.py
```

## Pruebas e integración continua

```bash
pip install -r requirements-dev.txt
ruff check .                                   # estilo + reglas de seguridad (flake8-bandit)
bandit -c pyproject.toml -r consola main.py    # análisis estático de seguridad
pip-audit -r requirements.txt --strict         # dependencias con vulnerabilidades conocidas
pytest -m "not integracion"                    # unitarios + prueba de humo de la interfaz
# integración (necesita la Postgres de desarrollo):
CONSOLA_TEST_DSN_LECTURA=... CONSOLA_TEST_DSN_APP=... pytest -m integracion
```

La CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) ejecuta todo esto en cada push:
lint, bandit, pip-audit, tests unitarios, tests de integración contra una Postgres 17 efímera
cargada con datos hostiles, y build de la imagen Docker.

Los tests cubren en particular que los payloads de inyección SQL nunca llegan al texto SQL, que
el rol de lectura no puede escribir, la matriz de permisos por objeto, el bloqueo por intentos
fallidos, el escapado de XSS e inyección de fórmulas en CSV y que el detector es idempotente.

## Reglas de detección

Cada fichero `reglas/*.sql` es una consulta con cabecera:

```sql
-- rule_id:   GSEC-R-003
-- title:     Texto corto
-- technique: T1071.004
-- severity:  high
SELECT ts, host, user_name, src_ip, detail, event_ids FROM ...
```

Se ejecutan con el rol de solo lectura desde la página **Alertas** (responsable) o con
`python -m consola.cli ejecutar-reglas`. Cada fila se convierte en una alerta, sin duplicados.
