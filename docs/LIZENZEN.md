# Lizenzen der Fremdbestandteile

Stand: Version 0.29.1. Maßgeblich sind die Lizenztexte der jeweiligen Projekte. Diese
Übersicht ist keine Rechtsberatung. Der eigene Quellcode steht unter der
[MIT-Lizenz](../LICENSE).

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
| holidays | MIT |
| idna | BSD-3-Clause |
| **ldap3** | **LGPL-3.0** |
| Markdown | BSD-3-Clause |
| opentelemetry-api | Apache-2.0 |
| Pillow | MIT-CMU |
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

## Basis-Images

| Bestandteil | Lizenz |
|---|---|
| Python 3.12 (`python:3.12-slim`) | PSF License |
| nginx (`nginx:alpine`) | BSD-2-Clause |
| PostgreSQL 16 (`postgres:16-alpine`) | PostgreSQL License |
| MIT Kerberos (`krb5`) | MIT |
| ClamAV (`clamav/clamav:stable`, nur auf Wunsch, wird nicht mitgeliefert) | GPL-2.0 |
| Systempakete aus Debian und Alpine | je Paket, darunter GPL und LGPL |

## Oberfläche

Die Weboberfläche verwendet **keine fremden JavaScript- oder CSS-Bibliotheken** und keine
eingebetteten Schriften.

### Piktogramme

Die Rettungs- und Brandschutzzeichen in `frontend/public/js/plan-render.js` und
`pictograms.js` stammen von Wikimedia Commons (abgerufen am 22. und 23.12.2026). Sie wurden für die Einbettung vereinfacht, die
Zeichen selbst sind unverändert.

| Zeichen | Quelle | Urheber | Lizenz |
|---|---|---|---|
| Fluchtweg (E002) | [ISO 7010 E002.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E002.svg) | MaxxL | gemeinfrei |
| darin enthaltene Elemente | [ISO 7010 E062.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E062.svg) | Clemenspool | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.de) |
| Erste Hilfe (E003) | [ISO 7010 E003 - First aid sign.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E003_-_First_aid_sign.svg) | MaxxL, bearbeitet von AnonMoos | gemeinfrei |
| Defibrillator (E010) | [ISO 7010 E010.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E010.svg) | M!dgard | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.de) |
| Feuerlöscher (F001) | [ISO 7010 F001.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_F001.svg) | MaxxL | gemeinfrei |
| Brandmelder (F005) | [ISO 7010 F005.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_F005.svg) | MaxxL | gemeinfrei |
| Löschschlauch (F002) | [ISO 7010 F002.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_F002.svg) | MaxxL | gemeinfrei |
| Sammelstelle (E007) | [ISO 7010 E007.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E007.svg) | MaxxL | gemeinfrei |
| Notruftelefon (E004) | [ISO 7010 E004.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E004.svg) | MaxxL | gemeinfrei |
| Augenspülung (E011) | [ISO 7010 E011.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E011.svg) | MaxxL | gemeinfrei |
| Notdusche (E012) | [ISO 7010 E012.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_E012.svg) | unbekannt, Vektorisierung: MaxxL | gemeinfrei |

Die übrigen Piktogramme in `frontend/public/js/pictograms.js` stammen aus zwei Symbolsammlungen für Karten, beide unter
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.de) (abgerufen am 23.12.2026). Sie stehen hier auf einem
weißen Feld mit Rahmen.

- [Maki](https://github.com/mapbox/maki) 8.2.0, Mapbox: Empfang (`information`), Telefonkabine (`telephone`), Kantine
  (`restaurant`), Bibliothek (`library`), Poststelle (`post`), Abfalleimer (`waste-basket`), Wertstoffe (`recycling`),
  WC für alle (`toilet`), Parkplatz (`parking`), E-Ladestation (`charging-station`).
- [Temaki](https://github.com/rapideditor/temaki) 5.13.0, Projekt Rapid: Garderobe (`clothes_hanger`), Ruheraum
  (`lounging`), Pinnwand (`bulletin_board`), Snackautomat (`vending_machine`), Getränkeautomat (`vending_cold_drink`),
  Pflanze (`plant`), Fahrradstellplatz (`bicycle_parked`).

Das Pfeilfeld der Fluchtweg-Schilder, die WC-Schilder und die übrigen Symbole wurden für
dieses Projekt gezeichnet und stehen unter der MIT-Lizenz.

## Nur für Tests

Diese Werkzeuge sind nicht Teil der ausgelieferten Anwendung: pytest (MIT), Playwright
(Apache-2.0), Chromium (BSD-3-Clause und weitere), axe-core (MPL-2.0), Samba (GPL-3.0),
OpenLDAP (OpenLDAP Public License).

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
