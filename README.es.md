# Reserva de escritorios – sistema autoalojado para puestos compartidos

[English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Português (Brasil)](README.pt-BR.md)

**Sistema de código abierto para reservar escritorios en oficinas con puestos compartidos**
(hot desking, desk sharing): la plantilla reserva su sitio en un plano interactivo y la
administración dibuja los planos en un editor gráfico. Funciona en su propio servidor con Docker
Compose, con inicio de sesión mediante Active Directory (LDAP, SSO con Kerberos) o cuentas locales.
Resumen para la dirección: [visión general de las funciones](docs/en/FEATURES.md) (en inglés).

![Página de reservas con las reservas de hoy, la presencia, la selección de fecha y el plano de un pasillo](docs/bilder/en-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/en-editor.png" alt="Editor gráfico de planos con una sala seleccionada y sus propiedades"></td>
<td width="37%" valign="top"><img src="docs/bilder/en-meine-buchungen.png" alt="Mis reservas: lista para cancelar o añadir al calendario"><br><img src="docs/bilder/en-einstellungen.png" alt="Administración: ajustes de reservas y del sistema"></td>
<td width="23%" valign="top"><img src="docs/bilder/en-handy.png" alt="Página de reservas en un móvil"></td>
</tr>
<tr><td align="center">Editor de planos</td><td align="center">Mis reservas y ajustes</td><td align="center">En el móvil</td></tr>
</table>

## Funciones

### Reservas

- **Plano interactivo** con zoom; cada escritorio muestra su estado con color y texto
- **Vista de lista** con búsqueda y filtros: dos monitores, estación de acoplamiento, altura regulable, cámara web, proyector, despacho individual
- Reserva por días o por horas: para uno mismo, para compañeros o para personas externas
- **Reservas en serie** en los días elegidos, cada una a cuatro semanas, con vista previa
- «Mis reservas» con cancelación, **archivo o suscripción de calendario**, correos de recordatorio
- **Lista de presencia** voluntaria con número de sala, que se vacía cada noche

### Editor de planos

- Dibujar oficinas **a escala**: salas con cualquier número de esquinas, pasillos, paredes, puertas, ventanas, mobiliario; más de 50 tipos de objeto, además de los propios con imagen
- Arrastrar y soltar con **ajuste automático, líneas guía, alineación y distancias iguales**, también en salas inclinadas
- Valores exactos en metros y grados, selección múltiple, copiar y pegar, deshacer
- Comprueba el plano: escritorios solo dentro de salas, sin muebles superpuestos
- **Borradores** que solo se ven al publicarlos; importación y exportación en JSON

### Sedes y calendario

- Sedes, plantas y zonas; cada sede tiene su propio **país, región y zona horaria**
- **Días festivos** de más de 200 países, además de días libres propios
- Horario reservable, antelación máxima y límites diarios configurables

### Administración

- Usuarios, **roles con permisos individuales** y asignación de grupos de Active Directory
- **Puestos fijos** para personas concretas, catálogo de equipamiento, mesas de reunión
- **Ocupación** por zona y día de la semana, sin datos personales
- Sugerencias con votación (opcional, activable por rol), avisos de errores con capturas de pantalla
- Servidor de correo, también con certificado de cliente; ajustes exportables e importables
- **Logotipo** propio, aviso legal y política de privacidad; **antivirus** (ClamAV) opcional para las imágenes subidas

### Inicio de sesión

- Cuentas locales con restablecimiento de contraseña por correo
- **Active Directory** mediante LDAP/LDAPS e **inicio de sesión único de Windows** (Kerberos)

### Seguridad, privacidad y accesibilidad

- Contraseñas con hash Argon2, sesiones en el servidor, protección CSRF, política de seguridad de contenido estricta, bloqueo tras intentos fallidos
- Privacidad por defecto: los nombres se pueden ocultar, las reservas se eliminan 30 días después de terminar y no se carga nada de servidores de terceros
- Diseñado según las **WCAG 2.1 AA** y la BITV 2.0 (normativa alemana de accesibilidad); funciona en ordenador y móvil
- **Seis idiomas**: español, inglés, alemán, francés, italiano y portugués (Brasil), a elegir por persona, rol o instalación

## Arquitectura

| Contenedor | Tecnología | Función |
|-----------|------------|---------|
| `frontend` | nginx + aplicación web estática (HTML/CSS/JS, módulos ES) | Interfaz de usuario, proxy inverso hacia la API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | API REST, autenticación, lógica de negocio |
| `db` | PostgreSQL 16 (código abierto) | Almacenamiento de datos |

## Inicio rápido

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # ¡defina las tres contraseñas/claves en este archivo!
docker compose up -d --build
```

Aplicación: **http://localhost:8080**. Para el primer inicio de sesión y el funcionamiento diario, consulte
[docs/en/OPERATIONS.md](docs/en/OPERATIONS.md) (en inglés; contraseña inicial, copias de seguridad, HTTPS, Kerberos).

Defina `APP_LANGUAGE=es` en `.env` antes del primer arranque para obtener datos de ejemplo en español y el
español como idioma predeterminado; si no, los datos de ejemplo se crean en alemán. `TIMEZONE` define la zona
horaria (predeterminada: `Europe/Berlin`; en España, `Europe/Madrid`); cada sede puede tener la suya.

En el primer arranque se crean dos pasillos de ejemplo con 14 salas cada uno. Puede modificarlos en el editor
gráfico, en *Administración*.

## Documentación

- [Guía del usuario](docs/es/GUIA_USUARIO.md): uso diario (en la aplicación, en «Ayuda», para todos)
- [Guía del administrador](docs/es/GUIA_ADMINISTRADOR.md): administración en la aplicación (visible allí solo para administradores)
- [Manual de operación](docs/en/OPERATIONS.md) (en inglés): instalación y funcionamiento del sistema
- [Requisitos](docs/en/REQUIREMENTS.md) · [Historias de usuario](docs/en/USER_STORIES.md) · [Referencia del código fuente](docs/en/SOURCE_REFERENCE.md) (en inglés)
- [Registro de cambios](docs/en/CHANGELOG.md) · [Licencias de terceros](docs/en/LICENCES.md) (en inglés)
- [Pruebas](tests/README.md) (en alemán): más de 300 pruebas automatizadas (API, inicio de sesión con LDAP/Kerberos, navegador)

## Nota sobre la IA

Este software se ha desarrollado con ayuda de **inteligencia artificial**: gran parte del código fuente, de las
pruebas y de la documentación la ha escrito y revisado Claude (Anthropic) según las indicaciones del
responsable del proyecto; su participación consta en el historial de Git. Con cada cambio se ejecutan pruebas
automatizadas y comprobaciones de seguridad. Aun así, el código generado por IA puede contener errores: haga sus
propias comprobaciones antes de usarlo con datos reales. Esta traducción también se ha hecho con IA.

La **aplicación en sí no contiene funciones de IA** ni envía datos a servicios de IA.

## Licencia

Este proyecto se publica bajo la [licencia MIT](LICENSE): puede usarlo, modificarlo y redistribuirlo
libremente, también con fines comerciales, siempre que se conserve el texto de la licencia. No hay garantía.

Señales de emergencia y de protección contra incendios según ISO 7010: Wikimedia Commons, de MaxxL, AnonMoos,
M!dgard y Clemenspool (dominio público o CC0), véase [pictogramas](docs/en/LICENCES.md#pictograms) (en inglés).

Los componentes de terceros están sujetos a sus propias licencias, en su mayoría permisivas (MIT, BSD,
Apache-2.0, ISC, PostgreSQL License); `ldap3` y `psycopg` están bajo **LGPL-3.0**. La lista completa y lo que debe
tenerse en cuenta al redistribuir están en [docs/en/LICENCES.md](docs/en/LICENCES.md) (en inglés).
