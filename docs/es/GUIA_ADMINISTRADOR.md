# Manual del administrador – Reserva de escritorios compartidos

Este manual describe la **administración dentro de la aplicación**. Está dirigido a usuarios con
permisos de administración y se puede consultar en el sistema, en **Ayuda**.
(La documentación técnica de operación —instalación, servidor, copias de seguridad— no forma parte
de la aplicación; está a cargo del equipo técnico responsable.)

A todas las secciones se accede desde la opción de menú **Administración**.

---

## 1. Resumen

El panel muestra cifras clave (usuarios, zonas activas, escritorios, reservas de hoy) y enlaza con todas
las secciones de administración.

## 2. Gestión de usuarios

- **Crear usuarios locales**: nombre de usuario, nombre para mostrar, correo electrónico (opcional, con
  comprobación del formato), contraseña (mínimo 10 caracteres; se guarda exclusivamente como hash) y roles.
- **Editar**: permite cambiar el nombre para mostrar y el correo electrónico (ambos solo en cuentas locales;
  en las demás proceden de AD), los roles y el estado activo; en las cuentas locales se puede establecer una
  **contraseña nueva** (restablecimiento). Al hacerlo, se cierran todas las sesiones abiertas de la cuenta.
- Los **usuarios de AD** aparecen automáticamente después de iniciar sesión por primera vez. Sus contraseñas
  y datos personales se gestionan en Active Directory; los roles los reciben mediante la asignación de grupos
  de AD (véase más abajo).
- No es posible eliminar ni desactivar la propia cuenta.
- Debe quedar siempre al menos un **administrador con acceso total** activo (los tres permisos de
  administración) cuyos permisos no dependan de AD: una cuenta local o una cuenta de AD con un rol asignado
  manualmente. Se rechazan los cambios en usuarios o roles que eliminarían al último.
- Al **eliminar** o **desactivar** un usuario se anulan sus reservas en curso y futuras (los escritorios
  vuelven a quedar libres). Además, la desactivación cierra de inmediato todas las sesiones e invalida los
  enlaces pendientes para restablecer la contraseña; tras la reactivación hay que volver a iniciar sesión.
  Los puestos fijos siguen asignados.

## 3. Roles, permisos y grupos de AD

Los permisos se conceden mediante **roles**:

| Permiso | Significado |
|---------|-------------|
| Reservar escritorios | Crear reservas para uno mismo |
| Reservar para otras personas (usuarios de AD y externos) | Crear reservas para usuarios de AD y personas externas (solo tiene efecto junto con «Reservar escritorios») |
| Crear reservas en serie (además de reservar) | Reservar varias fechas a la vez (solo tiene efecto junto con «Reservar escritorios»). Inicialmente incluido en todos los roles |
| Ver la lista de presencia (solo necesario si está limitada a roles autorizados) | Solo es relevante si la lista está limitada a roles autorizados (sección 6) |
| Ver y enviar sugerencias y votar sobre ellas | Muestra el apartado «Sugerencias» en la página Feedback. **Inicialmente no está incluido en ningún rol** |
| Gestionar zonas, escritorios y el editor de salas; ver y anular todas las reservas | Mantener pasillos/zonas, salas y escritorios; **además, ver todas las reservas con nombres** (aunque «Mostrar quién ha reservado un escritorio» esté desactivado) **y anularlas** |
| Gestionar usuarios, roles y asignaciones de grupos de AD | Gestión de usuarios y permisos |
| Gestionar la configuración del sistema (reservas, LDAP, correo, parámetros) | Reglas de reserva, LDAP, correo, parámetros; además, informes de errores y sugerencias |

Los roles predefinidos son **Administrador**, **Gestor de reservas** y **Usuario** (roles del sistema: no se
pueden eliminar ni renombrar y, salvo «Crear reservas en serie» y el permiso para sugerencias, sus permisos solo se pueden ampliar, no
retirar, ya que se hace referencia a ellos por su nombre, p. ej., como rol predeterminado para usuarios de AD).
Se pueden definir roles propios libremente. Solo puede renombrar un rol quien tenga a su vez todos los permisos
de administración de ese rol; el rol configurado como predeterminado para usuarios de AD no se puede eliminar ni
renombrar (elija antes otro rol predeterminado).

**Desactivar las reservas en serie:** quite la marca de «Crear reservas en serie» en los roles correspondientes;
también es posible en los roles del sistema. Los permisos de varios roles se suman:
quien tenga el permiso a través de cualquiera de sus roles puede reservar series. Las fechas ya reservadas se
mantienen.

**Activar las sugerencias:** las sugerencias están desactivadas al principio, también tras actualizar desde una versión
anterior. Marque «Ver y enviar sugerencias y votar sobre ellas» en los roles que deban utilizarlas. El rol
Administrador también lo necesita para gestionarlas. Sin este permiso, la página Feedback solo muestra el apartado
para informar de errores. Las sugerencias y los votos existentes se conservan.

**Fijar el idioma:** en el formulario del rol se puede establecer un idioma para todos los usuarios del rol. Se
aplica a la interfaz, a los correos y a la suscripción al calendario, y la selección en el perfil queda bloqueada.
Quienes tengan la sesión iniciada cambian de idioma al cargar la siguiente página. Con *No fijar* se aplica el
idioma elegido en el perfil o, en su defecto, el predeterminado de la sección 6 (de fábrica, el idioma del
navegador). Si varios roles de una persona fijan idiomas distintos, se aplica el del primer rol por orden
alfabético. Antes de iniciar sesión, este ajuste no puede tener efecto.

**Ajustes críticos para la seguridad, solo para administradores con acceso total:** todos los ajustes de LDAP y
Kerberos (incluido el keytab), el servidor de correo, el puerto, el cifrado, las credenciales y el certificado de
cliente, la URL base y la seguridad de las cookies solo los puede **cambiar** quien tenga **todos** los permisos de
administración, también al importar la configuración. De lo contrario, quien los controlara podría obtener acceso
a cualquier cuenta mediante un servidor de inicio de sesión o de correo propio. La prueba de conexión LDAP y el
correo de prueba también están reservados a los administradores con acceso total; sus mensajes de error solo
indican el tipo de error, y los detalles figuran en el registro del backend.

**Protección contra la escalada de privilegios:** solo puede otorgar o retirar permisos de administración que usted
mismo tenga; esto se aplica a los roles, a la asignación de roles a usuarios, a las asignaciones de grupos de AD y
al rol predeterminado. Las cuentas con permisos de administración que usted no tiene (p. ej., un administrador con
acceso total) no las puede editar ni eliminar, ni tampoco restablecer su contraseña. Los usuarios normales y los
permisos de reserva («reservar», «reservar para otras personas») los pueden seguir gestionando libremente los
administradores de usuarios. Así, quien solo tiene «Gestionar usuarios, roles y asignaciones de grupos de AD» no
puede convertirse a sí mismo en administrador con acceso total.

**Grupos de AD → roles:** introduzca un grupo de AD (DN completo o solo el nombre del grupo/CN) y elija el rol. Los
usuarios de AD reciben los roles **asignados por grupo** automáticamente en cada inicio de sesión según los grupos a
los que pertenecen, y también los pierden cuando dejan de pertenecer a un grupo. Los roles asignados
**manualmente** (en *Usuarios*) no se ven afectados por esta sincronización y se conservan en los inicios de
sesión, aunque más adelante el mismo rol proceda también de un grupo. Solo se tienen en cuenta las pertenencias
**directas** (`memberOf`), no los grupos anidados ni el grupo principal (normalmente, «Usuarios del dominio»). Si no
hay ninguna asignación de grupo que coincida, se aplica el **rol predeterminado** configurado (véase la
configuración de LDAP). Este se mantiene aunque asigne manualmente otros roles al usuario. Si no lo desea, quíteselo
al usuario: mientras tenga otro rol, no volverá a recibirlo al iniciar sesión.

## 3a. Sedes y plantas

En *Sedes* se reproduce la estructura de los edificios: las **sedes** (con dirección opcional; nombre
predeterminado: «Sede») contienen **plantas** (nombre libre; nombre predeterminado: «Planta», único en cada sede). El orden se cambia
con los botones de flecha. La asignación de un pasillo a una planta y su orden se definen en *Zonas*; la página de
reservas ordena las zonas en consecuencia (sede · planta – pasillo).

Además, para cada sede se puede configurar:
- **País** y **Región**: determinan qué días festivos oficiales se muestran al reservar. Si no se indican, se
  aplica la selección de *Reservas y sistema*. Pueden faltar los festivos municipales y los que solo rigen en
  partes de una región; si es necesario, introdúzcalos como días festivos propios.
- **Zona horaria**: se propone la que corresponde al país; en países con varias zonas horarias, compruebe la
  propuesta. Si no se indica, se aplica la zona horaria de la instalación (`TIMEZONE`, véase el manual de
  operación).

Las reservas se entienden siempre en la **hora local de la sede** y no se convierten para nadie. También se rigen por
ella «hoy», el horizonte de reserva, los correos de recordatorio y el vaciado diario de la lista de presencia. Si
cambia la zona horaria o asigna una zona a otra sede, las reservas existentes conservan su hora: las 8:00 siguen
siendo las 8:00. La franja horaria reservable (p. ej., de 6 a 20 h) es la misma para todas las sedes.

## 4. Pasillos/zonas y editor gráfico

En **Zonas** se gestionan las zonas reservables (normalmente, un **pasillo** con salas): nombre, identificador
(código corto), descripción, asignación a sede/planta y estado activo/inactivo. «Editor gráfico» abre el plano.

### 4.1 Principio básico

- La **desactivación** de una zona con reservas en curso o futuras debe confirmarse; al hacerlo, las reservas se
  anulan.
- Una zona muestra en el centro un **pasillo**; a los lados se encuentran las **salas**. El pasillo puede **doblar
  la esquina**, y no tiene por qué haber salas en todas partes.
- **Escala:** 1 m = 100 px. El editor ofrece una **superficie libre**: se puede dibujar en **todas las
  direcciones**; la superficie representada crece y se reduce automáticamente con el contenido.
- Los **escritorios** solo se pueden colocar **dentro de las salas**; los escritorios, las mesas, los armarios y las
  taquillas **no se pueden superponer**. Las posiciones no válidas se marcan en rojo y se deshacen al soltar; también
  se comprueba al guardar. Lo determinante es el **centro** del escritorio; si este atraviesa una pared, se
  **marca en naranja** (solo es un aviso). Si se cambia la forma de una sala o se reduce, sus escritorios se quedan
  donde están; si alguno deja de estar dentro de una sala, se **marca en rojo** hasta que se mueva o se adapte la
  sala.
- **Tamaño:** un plano puede medir como máximo **200 m × 200 m**, incluido el margen; el editor avisa al guardar si
  los objetos están más separados.

### 4.2 Objetos

Con la barra de herramientas se añaden: **Sala, Escritorio, Mesa de reuniones, Tramo de pasillo, Pared, Puerta,
Ventana, Armario, Taquillas, Armario de material, Fotocopiadora, Servidor, Escalera, Ascensor, Extintor,
Desfibrilador, Botiquín de primeros auxilios, Dispensador de agua, Cocina, Cafetera, Frigorífico, Lavavajillas, Aseo
de mujeres, Aseo de hombres, Aseo accesible, Ducha, Vía de evacuación a la izquierda/a la derecha (señales verdes de
salvamento, con texto emergente activado de forma predeterminada), Videoconferencia, Futbolín, Destructora de
documentos y Rótulo** (el menú contextual «Añadir aquí» del editor muestra los mismos objetos por orden alfabético).
Los objetos de cocina se pueden colocar libremente (p. ej., la cafetera sobre el objeto «Cocina»); a la destructora
de documentos, igual que a los armarios, se le aplica la comprobación de superposiciones. Los tramos de pasillo se
representan siempre por debajo de todos los demás objetos. A cada objeto se le puede asignar un **color**, excepto a
las señales normalizadas (extintor, desfibrilador, botiquín de primeros auxilios, vía de evacuación a la
izquierda/a la derecha y aseos de mujeres/de hombres/accesible); las medidas predeterminadas de los objetos nuevos se
definen en la opción de menú *Objetos*.

La paleta está dividida en grupos que se pueden abrir y cerrar; el navegador lo recuerda. También contiene más **señales
de seguridad** (Alarma de incendios, Manguera contra incendios, Punto de encuentro, Teléfono de emergencia, Lavaojos,
Ducha de emergencia) y **pictogramas** (Recepción, Guardarropa, Cabina telefónica, Sala de descanso, Comedor, Biblioteca,
Sala de correo, Tablón de anuncios, Máquina de aperitivos, Máquina de bebidas, Planta, Papelera, Reciclaje, Aseo mixto,
Aparcamiento de bicicletas, Aparcamiento, Punto de recarga eléctrica). Su color no se puede cambiar, se colocan
libremente y aparecen en la leyenda del plano de reservas en cuanto la zona los contiene. Si falta algo, cree **objetos
propios** ([sección 4a](#4a-objetos-medidas-y-texto-emergente)).

- **Mesas de reuniones**: con «Reservable (activo)» se controla si se pueden reservar.
- **Salas**: para cada sala se introduce un **número de sala** (aparece en el plano y en la lista de escritorios de la
  página de reservas). Los números de sala corresponden a las salas; los pasillos/zonas solo reciben en *Zonas* un
  **identificador** (código corto). La propiedad **«Proyector disponible»** se muestra en el plano (símbolo de
  proyector). Con **«Mostrar tamaño de la sala (m²)»** se controla en cada sala si en el plano aparece la superficie
  calculada a partir de las medidas de las paredes (de forma predeterminada, sí).
- **Puestos fijos**: en las propiedades del escritorio, introduzca en **«Asignado a»** un nombre de usuario (local o
  de AD, con sugerencias de búsqueda). El puesto queda entonces asignado de forma permanente y excluido de la reserva
  libre; campo vacío = escritorio compartido.
- **Eliminar un escritorio**: al guardar, los escritorios quitados se **eliminan con todas sus reservas**. Si hay
  reservas para hoy o futuras, aparece antes una **advertencia** que debe confirmar expresamente.

### 4.3 Manejo

- **Insertar:** los objetos nuevos se añaden con la **barra de herramientas** o con **clic derecho en la superficie de
  dibujo** (menú contextual); con el clic derecho, el objeto se crea **en el lugar del clic** (se comprueban las
  reglas de colocación). Al insertar desde la barra de herramientas, la página se desplaza automáticamente hasta la
  superficie de dibujo y la vista se centra en el objeto nuevo (se mantiene el nivel de zoom).
- **Selección múltiple:** **Ctrl+clic** (macOS: Cmd; o bien **Mayús+clic**) selecciona varios objetos (de nuevo =
  deseleccionar). La selección se mueve en conjunto (arrastrando con el ratón uno de sus objetos o con las teclas de
  flecha) y se elimina en conjunto con **Supr** (pide confirmación); mientras tanto, las propiedades aparecen
  atenuadas. Es más rápido con el **marco de selección**: **Mayús + arrastrar** en una zona libre añade a la
  selección todos los objetos dentro del marco: los muebles, si su centro está dentro; las salas, los pasillos y las
  paredes, solo si están completos.
- **Alinear al arrastrar:** los muebles se ajustan a los bordes y centros de los muebles vecinos, así como a las
  paredes y al centro de su sala; unas **líneas auxiliares** de color muestran a qué se ajustan. El cálculo se hace según el
  giro del objeto arrastrado: en una sala oblicua, «a la misma altura» significa en paralelo a sus paredes. Con vecinos
  que tienen otro giro, solo se ajusta el centro. **Mayús** desactiva el ajuste.
- **Alinear la selección:** seleccione dos o más muebles y haga clic en un borde o centro en **Alinear**. El mueble con
  **contorno continuo** es la referencia y no se mueve; al principio es el último seleccionado, y con un clic en otro
  de la selección, este pasa a ser la referencia. Las salas, los pasillos, las paredes, las puertas y las ventanas de
  la selección no se modifican. Izquierda, derecha, arriba y abajo se entienden tal como se ven en la pantalla,
  también con la vista girada. **Separación ↔/↕** reparte los espacios de manera uniforme a partir de tres objetos.
  **Igualar giro** aplica el giro de la referencia o, con un solo objeto, el de la pared más cercana, siempre por el
  camino más corto; así, los escritorios enfrentados siguen enfrentados. Si hubiera objetos superpuestos o escritorios
  fuera de las salas, no se cambia nada.
- **Duplicar y copiar:** **«Duplicar»** (Ctrl+D) coloca una copia de la selección en el espacio libre más cercano, a
  ser posible a su derecha; **«Copiar»** (Ctrl+C) y **«Pegar»** (Ctrl+V) hacen lo mismo en dos pasos. Con **clic
  derecho → «Pegar copia aquí»** elige usted mismo el lugar. Una **sala** se copia con sus escritorios, mobiliario,
  puertas y ventanas, y comparte la pared con el original. Después, la copia queda seleccionada en su totalidad y se
  puede mover en conjunto. Los escritorios reciben nombres nuevos; los **números de sala y las asignaciones fijas**
  debe volver a definirlos.
- **Girar la selección:** introduzca el ángulo en grados y haga clic en **↺/↻** al lado. Las salas giran con su
  contenido; una selección múltiple gira en conjunto alrededor de su centro. Si con el giro hubiera escritorios fuera
  de las salas o superpuestos, se rechaza.
- **Mover:** haga clic en el objeto y arrástrelo; una sala se lleva consigo los escritorios, el mobiliario, las puertas
  y las ventanas (cuadrícula global de 1 cm; así encajan a ras también los elementos girados). Al moverlos, las
  **paredes, los tramos de pasillo y las salas** se ajustan magnéticamente a ras unos con otros (preferentemente
  esquina con esquina; también son posibles las uniones en T): una sala con otra, de modo que los **trazos de pared se
  superpongan y formen una pared común**; los pasillos y las salas terminan en el **borde exterior visible** de las
  paredes. Las **puertas y ventanas** se acoplan al soltarlas a la pared más cercana: adoptan el **grosor de la
  pared**, se orientan en paralelo y quedan exactamente sobre ella; se conserva la posición a lo largo de la pared.
  **Tecla Mayús = imán desactivado:** mientras mantenga pulsada Mayús al arrastrar, nada se ajusta magnéticamente
  (solo queda la cuadrícula de 1 cm); así puede colocar elementos a propósito muy cerca de una posición de ajuste.
  Tras soltar la tecla, el imán vuelve a estar activo la próxima vez que arrastre; Mayús+clic sin mover sigue
  seleccionando o deseleccionando para la selección múltiple.
- **Editar propiedades:** los rótulos (nombre, texto, número de sala) se aplican **de inmediato al escribir**; los
  demás campos, como muy tarde al salir del campo o al hacer clic en otro objeto; lo introducido no se pierde.
- **Objeto Rótulo:** texto libre en el plano con **tamaño de letra**, **negrita**, **cursiva** y **color de letra**
  configurables (panel de propiedades). Los valores predeterminados se definen en **Administración → Objetos**,
  directamente en la fila «Rótulo».
- **Sistema de videoconferencia:** las salas se pueden señalar con la casilla **«Videoconferencia disponible»** (de
  forma predeterminada, sin marcar); en el plano aparece un símbolo de cámara en la parte superior derecha de la sala.
- **Estilo de texto de la sala:** para los tres textos de una sala (**rótulo, número de sala y superficie**) se pueden
  configurar en cada sala el tamaño y el color de letra, la negrita y la cursiva (apartado «Estilo de texto» de las
  propiedades de la sala). Valores predeterminados: **Administración → Objetos**, fila «Sala». Allí también se puede
  aplicar el estilo de texto predeterminado guardado a **todas las salas de una zona** (elija la zona y confirme la
  pregunta de seguridad; afecta al diseño publicado y a un borrador guardado).
- **Rótulos de los objetos:** los armarios de material y las taquillas solo muestran su rótulo si se ha introducido uno.
  El rótulo tiene un **tirador amarillo** para moverlo libremente y, al lado, un **tirador de giro** (pasos de 15°; con
  Mayús/Ctrl, grado a grado); al mover el objeto, el rótulo se mueve con él.
- **Tamaño de las paredes:** las paredes tienen **dos tiradores separados**: en el **extremo de la pared**, para la
  **longitud** (se arrastra a lo largo de la pared), y en el **lado largo**, para la **anchura/grosor** (se arrastra en
  perpendicular). Los valores exactos figuran, como siempre, en las propiedades (longitud/fondo en metros).
- **Girar:** durante el giro, un pequeño indicador junto al puntero muestra el **ángulo actual en grados** (desaparece
  al soltar). Todos los objetos que se pueden girar tienen un **tirador de giro** (círculo superior); al arrastrarlo,
  giran en **pasos de 15°**; con la tecla **Mayús o Ctrl** pulsada, **grado a grado**.
- **Cambiar tamaño:** tirador en la esquina del objeto (también en armarios, taquillas, etc.). Con la **tecla Mayús**
  pulsada se mantienen las **proporciones**: el eje que más se arrastra manda y el otro lo sigue.
- **Paredes de las salas:** con una sala seleccionada aparecen **tiradores de lado en todas las paredes** (también en
  salas poligonales): al arrastrarlos, se desplaza toda la pared en perpendicular (cambia el tamaño por ese lado) y se
  ajusta a salas vecinas, paredes y pasillos (Mayús = imán desactivado). Un **clic sin arrastrar** selecciona la pared
  (queda resaltada) y abre un **pequeño campo junto a ella** en el que se introduce la longitud en metros; desaparece
  al deseleccionarla. Todas las longitudes de pared figuran además en las propiedades. Al cambiar una longitud, solo se
  desplaza **en paralelo la pared contigua**; todos los ángulos se mantienen (un rectángulo sigue siendo un rectángulo
  y una sala en L conserva sus ángulos rectos). Si la forma no es posible con esa longitud, el editor avisa y no cambia
  nada.
- **Rótulo de la sala:** el nombre, el número de sala y los m² giran con la sala y se pueden **mover libremente** con el
  tirador amarillo. Si no se define una posición propia, el bloque se sitúa en los rectángulos arriba en el centro y, en
  las demás formas, centrado **dentro** de la sala, también en forma de L, U o T. En salas estrechas, el bloque se
  muestra en vertical o más pequeño. Los símbolos del proyector y de la videoconferencia se sitúan en la esquina
  superior derecha de la sala; en formas libres, en la esquina más cercana en la que quepan.
- **Tiradores:** en vistas muy alejadas de planos grandes, los tiradores conservan un tamaño mínimo que permite
  agarrarlos; para trabajos precisos en objetos pequeños, amplíe la vista.
- **Esquinas de las salas (trapecio):** además, cada sala tiene **tiradores de esquina** (verdes). Al arrastrar una
  esquina, se da forma libre a la sala, también **trapezoidal**. Las paredes no pueden cruzarse: una forma así se marca
  en rojo y se deshace al soltar. Las esquinas se ajustan a **ángulos de 90°** (respecto a las esquinas contiguas), así
  como a las paredes de otras salas y a los bordes de los pasillos. La primera vez que se arrastra una esquina, el
  rectángulo pasa automáticamente a ser una forma libre; con **«Convertir en rectángulo»** (propiedades) vuelve al
  rectángulo. La indicación de m² y la regla «escritorios solo dentro de salas» tienen en cuenta la forma real.
- **Fijar el ángulo de una esquina:** cuando el puntero se **acerca a un tirador de esquina**, se abre automáticamente
  una **pequeña ventana de ángulo** con el **ángulo interior** actual de la esquina. Introduzca en ella un **ángulo
  fijo** (1–359°): la pared que sale de la esquina gira de forma rígida alrededor de ella junto con todas las esquinas
  siguientes (se conservan todas las longitudes de pared), y la pared de cierre compensa la diferencia. Los ángulos
  fijados se mantienen también al **arrastrar otras esquinas o paredes**, se **guardan con el diseño** y se marcan en
  **violeta** en el tirador de esquina. Si varios ángulos fijos no se pueden cumplir a la vez, el cambio se rechaza; al
  quitar una esquina, desaparecen los ángulos fijados de sus esquinas contiguas. Con **«Automático»** se anula de nuevo
  la fijación, y la esquina se puede volver a arrastrar libremente.
- **Tramos de pasillo:** un pasillo se compone de **tramos de pasillo independientes** (cuadriláteros libres). Cada tramo
  se puede **eliminar (Supr), acoplar y desacoplar por separado** y tiene su **propia anchura**. Los **tiradores de
  esquina** dan forma libre al tramo, también **trapezoidal**; las esquinas se ajustan **magnéticamente y con
  exactitud** a las esquinas de otros tramos de pasillo (acoplamiento sin juntas) y **a ras de extremos de pared, líneas
  de pared y paredes de salas**, de modo que los pasillos terminan alineados con las paredes, sin desfase. Los
  **tiradores de lado** mueven, igual que en las salas, **cada lado por separado**; así se cambia la anchura por un solo
  lado y no de forma simétrica. El lado desplazado también se ajusta: se sitúa **exactamente sobre las esquinas cercanas
  de salas y paredes** o **a ras del borde exterior de las paredes** (el radio de captura se adapta al zoom). El
  **tirador de giro** (círculo dentro del tramo, o encima si es estrecho) **gira** todo el tramo alrededor de su centro
  (pasos de 15°; con Mayús/Ctrl, grado a grado). Las anchuras exactas se introducen en metros en las propiedades.
  **«Añadir tramo de pasillo (inicio)»** y **«Añadir tramo de pasillo (final)»** crean un tramo nuevo y separable en el
  borde final compartido; **«Ramal desde la esquina elegida»** (haga clic antes en la esquina) crea un ramal
  perpendicular y a ras. **«Acoplar al tramo de pasillo más cercano»** coloca el lado orientado hacia el tramo más
  cercano a ras de este; **«Desacoplar (separar)»** desplaza el tramo para que se pueda mover libremente. Los tramos
  acoplados comparten el borde y se unen **sin huecos ni superposiciones**. Los pasillos creados con versiones
  anteriores se dividen automáticamente en tramos al abrir el editor (las uniones siguen siendo continuas).
- **Navegación:** **rueda del ratón** = zoom (alrededor del puntero); la vista se desplaza con el **botón central del
  ratón** o, en una zona libre, con el **botón izquierdo pulsado** (el puntero se convierte allí en una mano); botones
  +/−/«Ajustar vista».
- Los **pasillos** forman un **ángulo** en sus vértices y llegan hasta la pared en la esquina (sin curva).
- **Texto emergente por objeto:** en las propiedades del objeto, en **«Texto emergente en el plano de reservas»**, puede
  elegir entre *Predeterminado (según «Objetos»)*, *Mostrar* y *No mostrar*.
- **Eliminar:** elimine el objeto seleccionado con la **tecla Supr** o con el botón.
- **Deshacer:** **Ctrl+Z** o el botón «↶ Deshacer» (hasta 60 pasos).
- **Teclado:** los objetos seleccionados se mueven **0,1 m** con las teclas de flecha y **0,01 m con Mayús** (ajuste
  fino); todos los valores se pueden editar también como números.
  **Tab** recorre los objetos del plano, **Intro** selecciona (varios con **Ctrl**), otra pulsación de Intro lleva a
  las propiedades y **Esc** devuelve al objeto; en el plano, Esc anula la selección. Los botones de flecha del plano
  también desplazan el encuadre.
- **Sin ratón:** en **Esquinas**, dentro de las propiedades de una sala, se ajustan la posición y el ángulo de cada
  esquina («Automático» libera un ángulo fijo), se insertan esquinas y se quitan. La **posición del rótulo** y la
  **esquina para el ramal** de un tramo de pasillo también son campos.
- **Girar la vista** (solo la representación; los rótulos siguen siendo legibles): con los botones **↺/↻**, la vista
  gira en pasos de 15°; el ángulo también se puede **introducir libremente como número** («Restablecer» vuelve a 0°).
  Con la vista girada, los **objetos nuevos se insertan según el ángulo de giro**, el **zoom se aplica correctamente en
  la posición del puntero** y el **desplazamiento con las teclas de flecha sigue la dirección de la pantalla**; así se
  pueden dibujar fielmente partes del edificio que en la realidad son oblicuas. Los **tiradores de esquina** de una sala
  o de un tramo de pasillo dibujados en la vista girada se ajustan a la **horizontal/vertical de la pantalla** de las
  esquinas contiguas (ángulos rectos como a 0°). «Restablecer» deshace el giro alrededor del centro de la imagen, por lo
  que la parte en la que trabaja sigue a la vista; al **guardar y publicar** no cambian el giro, el zoom ni el encuadre.
- **Escalera:** el objeto muestra una **flecha de dirección centrada** (sin el rótulo «Escalera»). Con la propiedad
  **Sentido de la escalera** se elige **Subida ↑** o **Bajada ↓**.
- **Añadir y quitar esquinas:** un **clic derecho en una pared de la sala** añade allí una nueva **esquina** (también son
  posibles salas en L que doblan la esquina); un **clic derecho en un tirador de esquina** quita la esquina (mínimo tres
  esquinas). Las salas están siempre cerradas: no quedan tramos de pared abiertos; la indicación de m² se corresponde con
  la forma real.
- **Tramos de pared:** en las propiedades de la sala se define por separado, en metros, la **longitud de cada tramo de
  pared** (en lugar de longitud/anchura); la última pared cierra la sala y resulta de las demás.
- **Tamaño y posición:** los cambios de tamaño **tampoco desplazan los objetos girados**: la esquina superior izquierda
  (en la orientación del objeto) queda fija como ancla.
- **Acciones (borrador y publicación):** directamente encima de la superficie de dibujo están **«↶ Deshacer»**,
  **«Guardar borrador»** (guarda el estado como borrador; todavía no es visible en «Reservar»), **«Publicar borrador»**
  (pone el estado a disposición de todos los usuarios; si se eliminan escritorios con reservas, sigue apareciendo la
  advertencia), **«Restaurar versión publicada»** (descarta el borrador y los cambios actuales y restaura la última
  versión publicada) y **«Descartar y volver a la lista de zonas»**. Si entretanto otra persona ha guardado la misma zona,
  el editor pregunta antes de sobrescribirla. Un borrador guardado se carga automáticamente la próxima vez que se abre el
  editor (con un aviso).

### 4.4 Escritorios

Para cada escritorio se definen el nombre, si se puede reservar, el color, en su caso la asignación fija y los
**parámetros de equipamiento** (p. ej., Número de monitores, Regulable en altura). Los monitores y el símbolo ↕ (regulable
en altura) se representan directamente sobre el escritorio. Para eliminar escritorios con reservas, véase más arriba
«Eliminar un escritorio» (advertencia con confirmación).

Si un escritorio se marca como **no reservable**, sus reservas futuras se anulan al publicar; si se **asigna de forma
fija** a una persona, se anulan las reservas futuras de las **demás** personas en ese escritorio. Tras la publicación, el
editor indica el número de reservas anuladas.

### 4.5 Exportar / importar

En *Zonas* se puede exportar toda la configuración de las zonas (zonas, planos, escritorios, parámetros), junto con la
dirección, el país, la región y la zona horaria de las sedes, como **JSON**, y volver a importarla. Si faltan sedes, la
importación las crea con estos datos, también las que no tienen zonas; las existentes no se modifican; si en una sede
existente difieren el país o la zona horaria, aparece un aviso. La importación actualiza las zonas según su identificador
y los escritorios según su nombre; los archivos de exportación antiguos (versión 1) se adaptan automáticamente. Los nombres
de escritorio duplicados dentro de una zona y los colores no válidos se rechazan con un mensaje de error; los escritorios
que se desactivan con la importación pierden sus reservas futuras. Si una zona entera está desactivada en el archivo, sus
reservas futuras se anulan y se contabilizan en los avisos.

- **Equipamiento:** los parámetros que el archivo conoce pero deja sin valor se eliminan al importar. Así, una copia de
  seguridad restablece el estado de entonces.
- **Puestos fijos:** si el sistema no conoce a una persona asignada (tampoco en AD) o su cuenta está desactivada, se
  rechaza toda la importación y se indica el nombre. Cree la cuenta o quite `assigned_username` del archivo.
- **Colocación:** los escritorios situados fuera de las salas y las superposiciones se importan, pero se notifican como
  avisos. El editor no vuelve a guardar la zona hasta que se hayan corregido.
- **Objetos propios:** el archivo contiene sus tipos de objeto propios con las imágenes. La importación crea los que
  faltan; los existentes no cambian y, si son distintos, aparece un aviso. Basta con el permiso para salas.

## 4a. Objetos (medidas y texto emergente)

En la opción de menú **Objetos** (antes «Medidas de objetos») se definen dos valores predeterminados por tipo de objeto: el
**comportamiento predeterminado del texto emergente** en el plano de reservas (casilla «Texto emergente en el plano de
reservas»; activado de forma predeterminada para ascensor, extintor, desfibrilador, botiquín de primeros auxilios,
fotocopiadora, servidor, taquillas, dispensador de agua, cocina, cafetera, frigorífico, lavavajillas, aseos de mujeres/de
hombres/accesible, ducha, vía de evacuación a la izquierda/a la derecha, videoconferencia, futbolín, destructora de documentos y todas las demás señales de seguridad y pictogramas; los escritorios, en cambio, muestran siempre sus reservas) y las medidas predeterminadas (longitud ×
anchura/fondo en centímetros) de **todos** los objetos que se pueden insertar en el editor, desde las salas, los escritorios
y los armarios hasta los iconos de seguridad. Al insertar un objeto en el editor gráfico, se aplican inicialmente estas
medidas; los objetos existentes no cambian. Con «Restablecer valores predeterminados» se recuperan los valores de fábrica
(guarde después).

### Objetos propios

En la misma página, en **Objetos propios**, se crean tipos de objeto adicionales, por ejemplo, una mesa de ping-pong o la
mascota de la empresa. Se necesita el permiso de configuración. Para cada tipo se indica:

- **Nombre:** aparece en el editor, en el texto emergente y en la leyenda (allí solo los tipos con imagen). No se traduce y debe ser único.
- **Medidas** y **texto emergente en el plano de reservas**, como en los objetos incluidos.
- **Mobiliario:** si está marcado, el objeto no puede solaparse con escritorios ni con otro mobiliario (como un armario).
- **Imagen** (opcional): PNG, JPEG, GIF, WebP o SVG de hasta 5 MB y 16 megapíxeles. Son adecuadas las vistas desde arriba y los pictogramas
  sencillos sobre fondo transparente. Sin imagen aparece una superficie del **color** elegido con el nombre.

En el editor, estos tipos están en «Objetos propios» y se pueden mover, girar y cambiar de tamaño como los demás. El
nombre, la imagen, el texto emergente y «Mobiliario» se aplican de inmediato en todos los planos; las medidas y el color,
solo a los objetos que se inserten después. Si al activar «Mobiliario» ya hay un solapamiento, aparece en rojo en el editor
y la zona no se puede volver a guardar hasta corregirlo. Un
tipo solo se puede eliminar cuando ningún plano ni borrador lo contiene; el mensaje indica las zonas afectadas.
Se pueden crear como máximo 200 tipos; sus imágenes convertidas pueden ocupar en total 8 MB como máximo.

El servidor vuelve a crear las imágenes subidas a partir de sus píxeles; todo lo demás del archivo se descarta. Si hay un
antivirus configurado (manual de operación), comprueba antes cada archivo. Utilice solo imágenes para las que tenga los
derechos necesarios.

## 4b. Reservas (todas las personas)

En **Reservas** se ven **todas las reservas de todas las personas** en un **intervalo de fechas** configurable, con
escritorio, sala, zona, «Reservado para/por» y estado. Allí se pueden **anular** las reservas en curso y futuras (pide
confirmación; después figuran como «anulado»); las finalizadas ya no se pueden modificar.

**Conservación:** las reservas se **eliminan definitivamente de forma automática 30 días después de su finalización**
(tarea nocturna en segundo plano y, además, al iniciar el backend). El mismo proceso elimina las sesiones caducadas, los
enlaces caducados para restablecer la contraseña y las entradas antiguas del bloqueo de inicio de sesión. Por eso, la vista
general solo puede retroceder 30 días como máximo.

**Ocupación:** debajo se indica, para cada zona, qué porcentaje de los escritorios de reserva libre está reservado: de media,
por día de la semana y en el día de mayor ocupación. Se cuentan los días de lunes a viernes, sin los festivos de la sede; los
puestos fijos y los escritorios desactivados no se tienen en cuenta. Un escritorio cuenta como reservado aunque solo lo esté
por horas. Se toma como base el conjunto actual de escritorios. El análisis no contiene datos de personas; aun así, en zonas
con solo uno o dos escritorios se pueden sacar conclusiones.

### Nota sobre la subida de archivos (PEM, keytab)

Si su navegador se ejecuta en un entorno aislado (Snap/Flatpak, p. ej., Firefox en Ubuntu), no puede leer archivos de algunas
carpetas. En ese caso, al subir el archivo aparece el mensaje de error correspondiente; copie el archivo en su **carpeta
personal** y vuelva a seleccionarlo.

## 5. Catálogo de parámetros

El catálogo de parámetros se gestiona en **Objetos**, directamente en el objeto **Escritorio** (el botón «Parámetros…»
despliega el catálogo): características de equipamiento con nombre, ámbito de aplicación (escritorio/sala/ambos) y tipo de
dato (número, sí/no, texto). Los parámetros se pueden añadir y eliminar; los valores se definen en el editor. Por las
características «Número de monitores», «Base de conexión» y «Regulable en altura» también filtra la **lista de escritorios** de
la página de reservas.

## 6. Configuración de reservas y sistema

- **Nombre de la aplicación:** déjelo vacío para usar el nombre predefinido en el idioma de cada persona («Reserva de
  escritorios compartidos», en inglés «Shared Desk Booking», etc.). Un nombre propio se aplica en todos los idiomas.
- **Logotipo:** suba un archivo de imagen (PNG, JPEG, GIF, WebP o SVG de hasta 5 MB y 16 megapíxeles) y muéstrelo a la izquierda, delante
  del nombre, o arriba a la derecha. También aparece en la página de inicio de sesión. La subida se aplica de inmediato;
  la posición y el texto alternativo, al pulsar «Guardar configuración». Las imágenes se tratan como se describe en la
  [sección 4a](#4a-objetos-medidas-y-texto-emergente).
- **Aviso legal y política de privacidad:** para cada uno, *No mostrar*, *Enlace a otro sitio web* o *Texto introducido
  aquí* (por idioma). Ambos aparecen en el pie de todas las páginas, incluso antes de iniciar sesión. Las líneas en blanco
  separan párrafos; `## Título`, `- elemento` y `[texto](https://…)` dan formato. Si falta un idioma, se muestra el texto
  del idioma predeterminado; si no, el alemán u otro que exista. La aplicación no comprueba el contenido.
- **Horizonte de reserva** (días de antelación; predeterminado: 28 días = 4 semanas, máximo 365), **reserva por días/por
  horas** (al menos una debe estar activa) y franja horaria de reserva (hora de inicio y de fin).
- **Límites diarios** (en ambos casos **0 = sin límite**, máximo 100): **reservas propias** por persona y día
  (predeterminado: **1**) y **reservas para otras personas**, internas y externas en conjunto, por persona que reserva y día
  (predeterminado: **6**). Por encima del límite, el sistema rechaza la reserva con un mensaje; las reservas anuladas no
  cuentan.
- **Mostrar quién ha reservado un escritorio** (sí/no) y **vista histórica** (sí/no).
- **Lista de presencia:** *Visible para todos los usuarios con sesión iniciada* (predeterminado), *Visible solo para roles
  autorizados* o *Desactivada*. En el nivel intermedio, solo ven la lista los roles con el permiso «Ver la lista de
  presencia»; todos pueden registrarse, y la página de inicio les indica los roles autorizados. Al desactivar la lista o
  abrirla a todos, se eliminan las entradas existentes y la indicación automática de presencia en las reservas. Si solo la
  ven los superiores, la lista puede percibirse fácilmente como un control; en caso de duda, consúltelo antes con las
  personas responsables de la protección de datos y con la representación del personal.
- **Suscripción al calendario de las reservas propias** (predeterminado: activada): cada persona puede crear en su perfil un
  enlace secreto con el que los programas de calendario consultan sus reservas sin iniciar sesión. Solo se guarda un hash del
  enlace. Al desactivar la opción, se bloquean de inmediato todos los enlaces; al volver a activarla, vuelven a ser válidos.
  Un enlace deja de ser válido cuando la persona lo sustituye o lo elimina, cuando se cambia su contraseña o cuando la cuenta
  se desactiva aquí. **Si una cuenta solo se bloquea en AD, el enlace sigue siendo válido**; en ese caso, desactívela también
  en la gestión de usuarios.
- **Días festivos:** el **País** indicado aquí se aplica a todas las sedes sin datos propios. Para Alemania se pueden elegir
  todos los festivos oficiales, y de entrada están marcados los de ámbito nacional; para otros países solo se elige la región.
  Al seleccionar un **estado federado**, se marcan las casillas correspondientes; después se puede cambiar cada festivo por
  separado. Los festivos que solo rigen en partes de un estado federado se indican en la página para que pueda marcarlos
  manualmente. Los festivos aparecen como aviso al reservar y no bloquean ninguna reserva. En **Días festivos y libres propios** se pueden
  introducir otros días o períodos con nombre propio, con repetición anual si se desea, por ejemplo, las vacaciones de
  empresa. Se aplican en todas las sedes; si solo afectan a una, indique el lugar en el nombre.
- **Idioma** (tarjeta «General»): *Según el navegador*, *Deutsch*, *English*, *Français*, *Español*, *Italiano* o *Português (Brasil)*. Se aplica a
  todas las personas que no hayan elegido un idioma en su perfil y cuyo rol no fije ninguno (sección 3), y a los correos que
  reciben (con *Según el navegador*, los correos se envían en alemán). Los navegadores de otras personas que ya estén abiertos
  adoptan el cambio después de cerrar sesión o la próxima vez que se inicie el navegador. Los roles y las características
  incluidos de fábrica aparecen traducidos; los nombres asignados por usted, las salas y los días festivos propios se mantienen
  tal como se introdujeron.
- **Seguridad de las cookies** (atributo Secure) para el funcionamiento detrás de HTTPS.
- **Exportar/importar configuración**: permite guardar todos los ajustes como archivo JSON y volver a cargarlos (sin el logotipo y, por motivos de seguridad, sin las contraseñas).

## 6a. Cuentas de usuario: contraseñas

- Al crear o editar cuentas locales puede registrar una **dirección de correo electrónico** (para los recordatorios y la función
  de contraseña olvidada).
- Al establecer una contraseña puede marcar que **debe cambiarse en el próximo inicio de sesión** (marcado de entrada al crear una
  cuenta); hasta que la cambie, el usuario será dirigido a la página del perfil.
- **Contraseña olvidada:** el enlace de restablecimiento del correo se forma a partir de la **URL base** de la aplicación (ajuste
  `app.base_url`, p. ej., `https://buchung.firma.de`; en su defecto, la que el equipo técnico haya definido como
  `PUBLIC_BASE_URL`). Si no hay ninguna URL base configurada, **no** se envía ningún correo de restablecimiento. Por cada dato
  introducido (nombre de usuario o dirección de correo) se procesan como máximo 5 solicitudes en 15 minutos (20 por dirección IP);
  el inicio de sesión de la cuenta no se ve afectado. Tras restablecer o cambiar una contraseña, se cierran todas las demás sesiones
  de la cuenta y los enlaces de restablecimiento pendientes dejan de ser válidos.

## 6b. Informes de errores

En *Informes de errores* se ven todos los informes de los usuarios con descripción, pasos para reproducir el error y capturas de
pantalla adjuntas. Además, puede **añadir comentarios** a cada informe (historial con fecha, hora y autor); quien informó del error ve
estas respuestas en Feedback → «Mis informes». El **estado** se cambia en cada informe: **nuevo → en curso → resuelto**. Las sugerencias
se gestionan directamente en la página *Feedback* (marcar como implementada o eliminar), siempre que su rol incluya el permiso para sugerencias.

## 7. LDAP / Active Directory y SSO

En *LDAP y SSO* se configura por completo la conexión con AD desde la interfaz:

- Servidor, puerto, LDAPS/StartTLS, verificación del certificado, DN de bind y contraseña de bind (cuenta de servicio), DN base y filtro
  de usuarios. El **valor predeterminado del filtro de usuarios** acepta **UPN o sAMAccountName** como nombre de inicio de sesión:
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))`;
  así funciona también la resolución del principal de Kerberos (nombre corto) tras el SSO. Si un nombre coincide con **varias** cuentas,
  se rechaza el inicio de sesión.
- Las **cuentas desactivadas y las cuentas de equipo** se rechazan con independencia del filtro y no aparecen en la búsqueda de personas.
  Sin embargo, una **sesión ya abierta** sigue activa hasta **12 horas** después de la desactivación en AD. Si el acceso debe terminar de
  inmediato, desactive además la cuenta en *Usuarios*.
- **Asignación de atributos**: los nombres de los atributos para **UUID/GUID, UPN, nombre para mostrar, nombre, apellidos y correo
  electrónico** se pueden configurar libremente (valores predeterminados: objectGUID, userPrincipalName, displayName, givenName, sn, mail).
  La **identificación única** de un usuario se realiza mediante el **UUID/GUID**; así se reconoce correctamente una cuenta incluso después de
  un cambio de nombre. El **UPN** sirve como nombre de inicio de sesión. El nombre y el correo electrónico se toman de AD en cada inicio de
  sesión; si allí se **elimina** la dirección, también se quita aquí (igual que las añadidas manualmente).
- **«Probar conexión»** comprueba de inmediato los datos actuales (también los no guardados).
- **AD no disponible:** el inicio de sesión lo indica expresamente y no lo cuenta como intento fallido. Las **cuentas locales** (p. ej.,
  `admin`) pueden seguir iniciando sesión.
- **Desactivar LDAP** solo es posible si hay un administrador con acceso total activo que tenga una cuenta **local**; de lo contrario, nadie
  podría acceder a la administración.
- **Entidad de certificación interna:** véase el manual de operación, sección 3.4. No conviene desactivar por ello la verificación del
  certificado.
- Rol predeterminado para usuarios de AD sin asignación de grupo (debe existir; los roles incluidos de fábrica se introducen con su nombre
  alemán, también en la interfaz en otros idiomas, p. ej., `Benutzer`).
- **SSO con Kerberos:** actívelo, introduzca el service principal y suba el **archivo keytab**. Un archivo ilegible se rechaza (el anterior
  sigue activo); si el keytab no corresponde al service principal configurado, aparece un aviso. Después, en la página de inicio de sesión
  aparece «Inicio de sesión de Windows (SSO)». Solo se aceptan identidades de Kerberos del **realm permitido** (ajuste `kerberos.realm`;
  vacío = el realm del service principal, p. ej., `FIRMA.DE` de `HTTP/buchung.firma.de@FIRMA.DE`). Si **no** se puede determinar ningún
  realm, se rechaza el SSO. Si LDAP está activo, la identidad debe encontrarse en AD; de lo contrario, se rechaza el inicio de sesión SSO.
- **Las cuentas locales están protegidas frente a AD/SSO:** un inicio de sesión de AD o SSO nunca se apropia de una cuenta **local** con el
  mismo nombre (p. ej., `admin`); una coincidencia así se rechaza y se anota en el registro del backend.
- **Contraseña de bind guardada y destino nuevo:** si cambia el servidor, el puerto, LDAPS/StartTLS o la verificación del certificado, tanto
  al guardar como al usar «Probar conexión» se exige **volver a introducir la contraseña de bind**; así, la contraseña guardada no se puede
  enviar a otro servidor ni sin cifrar. Una importación de la configuración con otro destino **elimina** la contraseña guardada y lo indica.
  Lo mismo se aplica a la contraseña del servidor de correo (servidor, puerto, cifrado).
- **Rol predeterminado:** como rol predeterminado para usuarios de AD solo se pueden elegir roles cuyos permisos de administración tenga
  usted mismo.

## 7a. Versión, registro de cambios y visibilidad de la ayuda

- La **versión** instalada figura en el pie de todas las páginas; el **registro de cambios** está disponible en *Ayuda* para los
  administradores con acceso total. Las actualizaciones de la base de datos se ejecutan automáticamente al iniciar, desde cualquier versión
  anterior.
- Los manuales del usuario y del administrador están disponibles en los seis idiomas; los demás documentos, en alemán e inglés.
- Visibilidad de los documentos de ayuda: **Manual del usuario**, para todos; **Manual del administrador, Resumen de funciones**, para todos
  los administradores (también los que solo tienen algunos permisos de administración); **Registro de cambios, Requisitos, Historias de
  usuario, Referencia del código fuente**, solo para **administradores con acceso total** (los tres permisos de administración).

## 8. Servidor de correo y recordatorios

En *Correo* se configura:

- **Servidor SMTP** (host, puerto, STARTTLS/SSL/sin cifrado, nombre de usuario/contraseña, dirección del remitente).
- Opcionalmente, un **certificado de cliente** (certificado PEM + clave privada) para la autenticación en el servidor de correo.
- **Correos de recordatorio**: actívelos y defina la antelación en horas. Se envía como máximo un recordatorio por reserva, a la persona
  para la que se ha reservado.
- **Correo de prueba** para comprobar la configuración (guárdela antes).
