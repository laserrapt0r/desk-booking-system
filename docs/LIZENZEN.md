# Lizenzen der Fremdbestandteile

Stand: Version 0.20.0. Maßgeblich sind die Lizenztexte der jeweiligen Projekte. Diese
Übersicht ist keine Rechtsberatung. Zur Lizenz des eigenen Quellcodes siehe
[README](../README.md#lizenz).

## Python-Pakete im Backend

Ausgelesen aus den Paketangaben der in `backend/requirements.lock` festgelegten Versionen.

| Paket | Lizenz |
|---|---|
| annotated-doc | MIT |
| annotated-types | MIT |
| anyio | MIT |
| APScheduler | MIT |
| argon2-cffi, argon2-cffi-bindings | MIT |
| cffi | MIT-0 |
| click | BSD-3-Clause |
| decorator | BSD-2-Clause |
| dnspython | ISC |
| email-validator | Unlicense |
| fastapi | MIT |
| gssapi | ISC |
| h11, httptools | MIT |
| idna | BSD-3-Clause |
| **ldap3** | **LGPL-3.0** |
| Markdown | BSD-3-Clause |
| opentelemetry-api | Apache-2.0 |
| **psycopg, psycopg-binary** | **LGPL-3.0** |
| pyasn1 | BSD-2-Clause |
| pycparser | BSD-3-Clause |
| pydantic, pydantic_core | MIT |
| python-dotenv | BSD-3-Clause |
| python-multipart | Apache-2.0 |
| PyYAML | MIT |
| SQLAlchemy | MIT |
| starlette | BSD-3-Clause |
| typing-inspection | MIT |
| typing_extensions | PSF-2.0 |
| tzlocal | MIT |
| uvicorn | BSD-3-Clause |
| uvloop | Apache-2.0 / MIT |
| watchfiles | MIT |
| websockets | BSD-3-Clause |

## Basis-Images

| Bestandteil | Lizenz |
|---|---|
| Python 3.12 (`python:3.12-slim`) | PSF License |
| nginx (`nginx:alpine`) | BSD-2-Clause |
| PostgreSQL 16 (`postgres:16-alpine`) | PostgreSQL License |
| MIT Kerberos (`krb5`) | MIT |
| Systempakete aus Debian und Alpine | je Paket, darunter GPL und LGPL |

## Oberfläche

Die Weboberfläche verwendet **keine fremden JavaScript- oder CSS-Bibliotheken** und keine
eingebetteten Schriften.

**Piktogramme:** Quellen und Lizenzen stehen in `frontend/public/js/plan-render.js`.

## Nur für Tests

Diese Werkzeuge sind nicht Teil der ausgelieferten Anwendung: pytest (MIT), Playwright
(Apache-2.0), Chromium (BSD-3-Clause und weitere), Samba (GPL-3.0), OpenLDAP (OpenLDAP
Public License).

## Bei Weitergabe beachten

- **LGPL-3.0 (`ldap3`, `psycopg`):** Beide Pakete werden unverändert als eigenständige
  Bibliotheken eingebunden. Bei einer Weitergabe müssen Lizenztext und Hinweis auf ihre
  Verwendung beiliegen, und Empfänger müssen sie austauschen können.
- **MIT, BSD, ISC, Apache-2.0:** Urheberrechtsvermerk und Lizenztext müssen erhalten bleiben.
- **Fertige Container-Images** enthalten zusätzlich Systempakete unter GPL und LGPL; dafür
  gelten deren Pflichten zur Bereitstellung des Quelltexts.

## Liste aktualisieren

Nach Änderungen an `requirements.lock` die Angaben im gebauten Backend-Image auslesen:

```bash
docker compose exec backend python -c "from importlib.metadata import distributions as d
for p in d(): print(p.metadata['Name'], p.metadata.get('License-Expression') or p.metadata.get('License'))"
```
