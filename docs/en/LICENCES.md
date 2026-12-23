# Licences of third-party components

As of version 0.28.0. The licence texts of the respective projects are authoritative. This
overview is not legal advice. The project's own source code is licensed under the
[MIT License](../../LICENSE).

## Python packages in the backend

Read from the package metadata of the versions pinned in `backend/requirements.lock`.

| Package | Licence |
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
| holidays | MIT |
| idna | BSD-3-Clause |
| **ldap3** | **LGPL-3.0** |
| Markdown | BSD-3-Clause |
| opentelemetry-api | Apache-2.0 |
| **psycopg, psycopg-binary** | **LGPL-3.0** |
| pyasn1 | BSD-2-Clause |
| pycparser | BSD-3-Clause |
| pydantic, pydantic_core | MIT |
| python-dateutil | BSD-3-Clause |
| python-dotenv | BSD-3-Clause |
| python-multipart | Apache-2.0 |
| PyYAML | MIT |
| SQLAlchemy | MIT |
| starlette | BSD-3-Clause |
| typing-inspection | MIT |
| typing_extensions | PSF-2.0 |
| tzdata | Apache-2.0 |
| tzlocal | MIT |
| uvicorn | BSD-3-Clause |
| uvloop | Apache-2.0 / MIT |
| watchfiles | MIT |
| websockets | BSD-3-Clause |

## Base images

| Component | Licence |
|---|---|
| Python 3.12 (`python:3.12-slim`) | PSF License |
| nginx (`nginx:alpine`) | BSD-2-Clause |
| PostgreSQL 16 (`postgres:16-alpine`) | PostgreSQL License |
| MIT Kerberos (`krb5`) | MIT |
| System packages from Debian and Alpine | varies by package, including GPL and LGPL |

## User interface

The web interface uses **no third-party JavaScript or CSS libraries** and no embedded fonts.

### Pictograms

The emergency and fire safety signs in `frontend/public/js/plan-render.js` come from Wikimedia
Commons (retrieved on 22 December 2026). They were simplified for embedding; the signs themselves
are unchanged.

| Sign | Source | Author | Licence |
|---|---|---|---|
| Emergency exit (E002) | [ISO 7010 E002.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E002.svg) | MaxxL | public domain |
| elements it contains | [ISO 7010 E062.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E062.svg) | Clemenspool | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.en) |
| First aid (E003) | [ISO 7010 E003 - First aid sign.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E003_-_First_aid_sign.svg) | MaxxL, edited by AnonMoos | public domain |
| Defibrillator (E010) | [ISO 7010 E010.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E010.svg) | M!dgard | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.en) |
| Fire extinguisher (F001) | [ISO 7010 F001.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_F001.svg) | MaxxL | public domain |

The arrow panel of the emergency exit signs, the toilet signs and all other symbols were drawn for
this project and are licensed under the MIT License.

## For tests only

These tools are not part of the delivered application: pytest (MIT), Playwright (Apache-2.0),
Chromium (BSD-3-Clause and others), axe-core (MPL-2.0), Samba (GPL-3.0), OpenLDAP (OpenLDAP Public License).

## When redistributing

- **LGPL-3.0 (`ldap3`, `psycopg`):** both packages are included unmodified as separate libraries.
  When redistributing, the licence text and a notice that they are used must be included, and
  recipients must be able to replace them.
- **MIT, BSD, ISC, Apache-2.0:** the copyright notice and licence text must be retained.
- **Ready-made container images** additionally contain system packages under the GPL and LGPL;
  the obligations of those licences to provide the source code apply to them.

## Updating the list

After changes to `requirements.lock`, read the details from the built backend image:

```bash
docker compose exec backend python -c "from importlib.metadata import distributions as d
for p in d(): print(p.metadata['Name'], p.metadata.get('License-Expression') or p.metadata.get('License'))"
```
