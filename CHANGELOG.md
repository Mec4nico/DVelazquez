# Registro de cambios

La versión está en `scripts/utils/variables.conf` (`VERSIO`) y se ve en la barra superior de la web y en el prompt del servicio (`DVELAZQUEZ_v<versión>`).

El proyecto está en **beta**: las versiones son `0.x.y`. La `1.0.0` queda para la primera versión estable.

| Cambio | Se suma a | Ejemplo |
|---|---|---|
| Gran cambio o funcionalidad nueva | x | 0.3.2 → 0.4.0 |
| Pequeño extra o corrección | y | 0.3.2 → 0.3.3 |

Cada versión tiene su etiqueta git `v<versión>`. Las versiones publicadas antes como `1.0.0`, `1.1.0` y `1.2.0` son ahora `0.1.0`, `0.2.0` y `0.3.0`.

---

## 0.26.0 — 2026-12-19

**Segunda auditoría de todo el código** (fallos de funcionamiento, seguridad que no estaba en el informe de la 0.25.0 y formas de saltarse sus correcciones) y arreglo de todo lo encontrado.

- **Firma de los paquetes de configuración**:
  - La clave HMAC ya no pasa por los argumentos de `openssl`; antes cualquier usuario local la leía en `ps` y podía firmar paquetes falsos.
  - Falla en cerrado: una firma vacía o corta nunca vale.
  - Cada paquete lleva un **número de secuencia** y un **uso** (`guardar` / `descarga`) dentro de la firma. La aplicación automática por TFTP rechaza los paquetes antiguos, los ya aplicados y los publicados para descarga, así que ya no se puede reenviar un paquete viejo para resucitar un cliente VPN revocado. A mano se aceptan con aviso.
  - La clave cambia con «Configuración de fábrica».
  - Subidas por TFTP con menos de 15 s de diferencia: ignoradas.
- **Guardar / importar / exportar**:
  - Bloqueo (`flock`) para que dos operaciones no se pisen.
  - Guardado atómico, con recuperación de la copia anterior si se corta a medias.
  - Esquema de la base de datos importada en lista blanca (cualquier error de sqlite3 rechaza el paquete).
  - Nombres del paquete comparados exactos.
  - La ruta de exportación no admite `/./` ni enlaces.
  - Importar vuelve a aplicar el escudo WAN.
  - Un `WAN_INT` que no sea un puerto físico (`br0.1`, `lo`, una interfaz reservada) se rechaza.
- **Escudo WAN en lista blanca**: solo `lo`, los bridges de la LAN, la VPN y las interfaces reservadas pasan sin filtrar. Cualquier otra interfaz recibe las reglas de Internet. Antes se filtraba solo el nombre exacto de la WAN, y sin WAN, o con la tarjeta renombrada, no protegía nada. El escudo también:
  - Falla en cerrado y `wan iniciar` no levanta la WAN si no carga.
  - Antispoofing con nftables (el `rp_filter=1` no tenía efecto en Ubuntu).
  - Sin redirecciones ICMP en la WAN.
- **WAN**:
  - Cambiarla con ella en marcha para la antigua (dhcpcd, IP, ruta) y arranca la nueva, con su NAT y su escudo.
  - No puede ser un puerto que esté en el bridge.
  - NetworkManager ya no se para entero: solo deja de gestionar la WAN y los puertos de la LAN.
- **Aislamiento entre VLANs** (de fábrica activado):
  - Admin llega a todas, pero Usuarios, SCADA y Cámaras ya no se ven entre sí.
  - Se pueden añadir excepciones origen → destino desde Firewall → Resumen o con `firewall vlans mostrar | aillament 0|1 | permetre <o> <d> | treure <o> <d>`.
- **Puertos sin configurar fuera del bridge**: antes entraban en Admin; si la tarjeta de la WAN cambiaba de nombre, el cable de Internet acababa en la VLAN de administración.
- **Bloqueo automático**: solo cuenta conexiones TCP nuevas hacia el router, solo bloquea la entrada (nunca respuestas reenviadas) y nunca bloquea la puerta de enlace, los DNS ni las IPs del router. Antes se podía usar con un origen falsificado para dejar a la LAN sin DNS.
- **Firewall**: una IP de confianza ya no deja pasar hacia ella el tráfico de las IPs bloqueadas.
- **Enrutar**: `enrutar aturar` para siempre (antes podía negarse y dejar el reenvío y la NAT).
- **Códigos de salida**: WAN, LAN, enrutar, DHCP y escudo devuelven el código de la operación principal (antes, el de una llamada auxiliar).
- **Web**:
  - XSS reflejado en LAN → Nueva VLAN cerrado: todos los atributos se escapan y los nombres de bridge se validan.
  - Cada campo de los formularios se valida antes de mandarlo al servicio, y ningún valor puede añadir cabeceras a una redirección.
  - Si el servicio no responde, la página lo dice (antes mostraba «guardado» o «Hecho.»).
  - Iniciar / detener / reiniciar WAN, LAN y enrutar son botones POST (F5 ya no repite la acción).
  - El DEBUG-LOG comprueba en la propia página que el usuario sea admin.
  - Una cuenta normal ya no puede crear clientes VPN ni cambiar sus claves.
  - Ya no se puede bloquear la IP propia escribiéndola como `10.0.1.50a`.
  - Los textos con 16 o más caracteres repetidos ya no se estropean (`od -v`).
- **DNS dinámico**: el token queda ligado a su destino (proveedor, servidor y usuario); si `ddns.conf` cambia por una importación, no se envía.
- **DNS local**:
  - Los nombres que dan los equipos por DHCP solo se publican desde las VLANs de confianza (`DNS_FIABLES`, de fábrica Admin). Las reservas valen siempre y ninguna concesión les quita el nombre.
  - El dominio local tiene que ser privado (`lan`, `home.arpa`, `internal`, `localdomain` o subdominios de ellos).
  - No se queda con el puerto 53 de otro programa.
  - No deja carpetas temporales.
- **VPN**: las redes remotas de un cliente no pueden tapar los DNS ni la puerta de enlace de la WAN, y sus rutas van con métrica alta. `vpn guardar port=53` con el DNS local en marcha da error sin tocar nada.
- **Alertas**: la cola usa el mismo bloqueo en todas las órdenes (no se pierden mensajes ni vuelve la cola vaciada).
- **Monitor → Equipos**:
  - Límite de equipos nuevos por recogida: una inundación de MAC da un solo aviso y no llena el inventario.
  - Los equipos no aprobados caducan a los 30 días (`monitor equips caducitat`).
  - Fabricantes en una sola pasada.
- **Instalador**:
  - Las exclusiones del tar funcionan (no se instala la base de datos que haya en la copia del repositorio).
  - Al actualizar se conservan `INTERFICIES_RESERVADES` e `INTERFICIES_FISIQUES`.
  - La jaula de fail2ban usa los puertos configurados de Apache.
  - La frase de desinstalar se decodifica si lleva tildes.
- **Pruebas**: secciones 8q (configuración), 8r (red), 8s (web) y 8t (servicios).

## 0.25.0 — 2026-12-15

**Auditoría de seguridad y bastionado** antes de la 1.0 (OWASP Top 10 2021, revisión de todo el código y pruebas de concepto en un Ubuntu 24.04 aislado). Informe: `docs/Auditoria_seguridad_DVelazquez_0.25.0.pdf`.

- **Crítico — ejecución de órdenes como root desde la web**: el nombre de la interfaz WAN se guardaba sin validar en `wan.conf`, que se ejecutaba con `source` como root (cualquier usuario de la web, p. ej. `int=wan0;id>/tmp/x`). Ahora la WAN tiene que ser un puerto físico, `wan.conf` se lee sin ejecutarlo (`fnc_wan_llegir_conf`) y la web también lo valida.
- **Crítico — servicio de órdenes sin autenticación**: `dvelazquez_srv` ya no escucha en ningún puerto TCP (en las versiones hasta la 0.23.0 escuchaba en el 1234 de todas las interfaces). Ahora es un socket Unix `/run/dvelazquez-srv/ordres.sock` (`root:www-data` 0660, máximo 32 conexiones).
- **Orden validada antes de ejecutarla** (`dvelazquez_cli`): una línea, 4 KB como máximo, 10 s, sin comodines (`set -f`), argumentos entre comillas y solo caracteres permitidos (`$ ; | & < > ( ) ' " \ * ? [ ]` y los de control se rechazan).
- **Escudo WAN** (`wan escut`, tabla `inet dvelazquez_wan`): desde Internet no se llega ni a la web ni a ningún servicio del router, ni se pueden abrir conexiones hacia la LAN; solo respuestas, DHCP, ping limitado y el puerto de la VPN. Antispoofing (`rp_filter=1`) en la WAN y sin redirecciones ICMP. `wan escut web 1` abre la web desde Internet si hace falta.
- **Inyección SQL** en `lan configurar bridge guardar|modificar|esborrar` (el CLI de sqlite3 permite ejecutar programas): nombre de interfaz validado.
- **Fuerza bruta en el login**: fail2ban (5 fallos en 10 min → 15 min bloqueado). Login CSRF y redirección abierta (`httpd_location`) cerrados.
- **Control de acceso**: DEBUG-LOG y descargas con secretos (clientes VPN, copias de switches) solo para `admin`. Fábrica y desinstalar piden la contraseña de `admin`. Las acciones por enlace (iniciar / detener WAN, LAN, enrutar) comprueban el origen (CSRF).
- **Apache**: CSP, `Permissions-Policy`, `Cross-Origin-*`, `ServerTokens Prod`, sin `TRACE`, solo `GET`/`POST`/`HEAD`, cifrados TLS 1.2 AEAD con PFS, copias antiguas (`lan/bak`) y plantillas fuera de la web; el login ya no muestra el nombre del equipo ni la versión.
- **Exportar / importar configuración**: solo a carpetas de root, sin seguir enlaces, archivo 600; la importación trabaja con una copia (sin carreras), rechaza enlaces y bases de datos con expresiones en el esquema. Los paquetes van **firmados** (HMAC-SHA256): la aplicación automática por TFTP solo acepta paquetes de este router. Subidas por TFTP con tamaño máximo.
- **DNS dinámico**: el token ya no se puede enviar a otro servidor cambiando el proveedor o el servidor. **DNS local**: protección contra DNS rebinding, nombres reservados (`router`, `wpad`, `isatap`) que un equipo no puede coger por DHCP, listas propias solo de servidores de Internet (SSRF). **VPN**: redes remotas solo privadas y que no tapen la WAN.
- **Instalador**: solo copia los ficheros del programa y siempre como root (antes el usuario que clonó el repositorio quedaba como dueño de carpetas que ejecuta root); claves TLS y de sesión creadas con `umask 077`; contraseña inicial por stdin (no en `ps`). DEBUG-LOG: los secretos se borran aunque la orden venga con espacios de más; vaciarlo guarda el anterior.
- Pruebas: sección 8z de `test/proves.sh` con las pruebas de concepto de la auditoría.

## 0.24.0 — 2026-12-15

- **GESTIÓN → Alertas por Telegram**: el router manda un mensaje al móvil cuando pasa algo importante. Asistente en la página: token del bot (de @BotFather), «Comprobar el bot», «Buscar mi chat_id» (los chats que han escrito al bot) y hasta 5 destinatarios con etiqueta; mensaje de prueba.
  - 19 tipos de aviso, cada uno con activado, nivel (info / aviso / crítico) y minutos sin repetir: equipo nuevo o que cambia de VLAN, objetivo de Vigilancia caído / degradado / recuperado, Internet caído / recuperado, servicio en error / recuperado, DDNS, listas del DNS local, IPs bloqueadas por el firewall, paquete de configuración rechazado, configuración cargada por TFTP, módulos iniciados / detenidos, arranque del router y otros.
  - Horas de silencio (días y modo: silencio total, guardar para después o solo críticos), límite de mensajes por hora, avisos agrupados en un solo mensaje, cola sin conexión (al volver se mandan juntos diciendo cuánto ha durado el corte), resumen diario y formato del mensaje (hora, nombre del router, emojis).
  - Lee el registro común de eventos, al que ahora escriben también DDNS, DNS local, TFTP, VPN, firewall, WAN, LAN, enrutar y la carga de configuración. Temporizador `dvelazquez-alertes.timer`; INICIO → Servicios: «Alertas por Telegram».
  - El token va aparte en `/etc/dvelazquez/alertes/token` (solo root): ni en `alertes.conf`, ni en el paquete del TFTP, ni en la página, ni en el DEBUG-LOG (sale como `***`); a curl se le pasa por stdin, nunca en sus argumentos. `alertes.conf` entra en Guardar Config y en el paquete del TFTP (validado al importar).
  - CLI: `gestio alertes mostrar | guardar | token | destinatari | buscar | comprovar | provar | activar | desactivar | estat | historial | diari`.
- **Seguridad**: el servicio de órdenes (`dvelazquez_srv`, puerto 1234) solo escucha en `127.0.0.1`. Antes escuchaba en todas las interfaces y, como ejecuta órdenes como root sin contraseña, cualquiera de la LAN podía usarlo.
- **Corrección**: encender el router sin haber pulsado nunca Guardar Config cargaba la configuración de fábrica y, con ella, borraba el token del bot, el de DuckDNS, los clientes de la VPN y los historiales. Ahora eso solo pasa con «Configuración de fábrica».
- **Corrección**: el router ya no cambia de MAC cada vez que se reinicia la LAN. Los bridges se creaban sin MAC fija (aleatoria cada vez) y las interfaces de las VLANs la copiaban, así que los equipos se quedaban unos segundos sin red hasta enterarse de la nueva. Ahora cada bridge tiene una MAC local fija, sacada del machine-id y de su nombre.
- **Interfaces reservadas** (`INTERFICIES_RESERVADES` en `variables.conf`): nunca se ofrecen como puertos del router. En WSL el instalador reserva sola su conexión con Windows (driver `hv_netvsc`), porque usarla como WAN o LAN dejaría WSL sin red.
- Pruebas: sección 8p (Telegram simulado), seguridad del puerto 1234, interfaces reservadas y tokens que sobreviven al arranque.

## 0.23.0 — 2026-12-15

- **GESTIÓN → DNS local**: el router como servidor DNS de la LAN. Resuelve los nombres de los equipos (router.lan, reservas DHCP y concesiones, p. ej. plc1.lan), reenvía el resto a los DNS de Internet elegidos y bloquea publicidad, rastreadores y malware con listas que se descargan solas una vez al día (OISD small/big, StevenBlack, HaGeZi light, URLhaus y hasta 5 listas propias HTTPS), con permitidos y bloqueados propios.
- Modo por VLAN: DNS del router con bloqueo, sin bloqueo (otra instancia de dnsmasq) o sin el DNS del router. El DHCP reparte la IP del router como DNS (y el dominio local) a las VLANs que lo usan.
- Estadísticas: consultas, bloqueadas, dominios más bloqueados (con botón Permitir) y equipos que más preguntan; registro acotado y que se puede desactivar.
- INICIO → Servicios: «DNS local» y «DNS local: listas de bloqueo».
- Seguridad: el DNS local solo escucha en las IPs del router de cada VLAN (nunca en la WAN ni en 0.0.0.0) y su propia tabla nftables (`inet dvelazquez_dns`) solo deja preguntar desde la VLAN de cada IP, con límite por equipo. Las listas descargadas se validan línea a línea con una expresión estricta de dominio, con tamaño máximo, cambio atómico y comprobación con `dnsmasq --test`; si una descarga falla se conserva la anterior. `dns.conf` va en Guardar Config y en el paquete del TFTP (validado al importar).
- Pruebas: sección 8o (DNS de Internet y listas simuladas en el laboratorio).

## 0.22.0 — 2026-12-15

- **MONITOR → Vigilancia**: ping periódico (30 s por defecto, en paralelo) a la puerta de enlace de la WAN, a hosts de Internet (de fábrica 1.1.1.1 y 8.8.8.8: «¿hay Internet?») y a los equipos importantes que se añadan con nombre e IP (PLC, cámaras...).
  - Una tarjeta por objetivo: estado (Activo / Caído / Degradado / En pausa, con icono y texto), latencia, pérdida, desde cuándo y gráfica de 24 h o 7 días (latencia y pérdida con sus umbrales, valores al pasar el ratón o con el teclado y vista de tabla).
  - Histéresis: caído tras 3 rondas sin respuesta, recuperado tras 2 buenas, degradado con pérdida ≥ 20 % o latencia ≥ 150 ms (todo configurable). Historial de caídas con inicio, fin y duración.
  - Va siempre que esté activada; lo que sale por la WAN queda en pausa mientras la WAN está detenida. Temporizador `dvelazquez-vigila.timer`; datos en `/var/lib/dvelazquez/vigila/vigila.db` (24 h de rondas y 7 días resumidos).
- Cada caída (error), degradación (aviso) y recuperación (info, con la duración) se apunta en el registro común de eventos, del que leerán las alertas.
- INICIO → Servicios: «Vigilancia» (error si hay algún objetivo caído, diciendo cuál). Panel General: «¿Hay Internet?» en la tarjeta de la WAN.
- `vigila.conf` entra en Guardar Config y en el paquete del TFTP (validado al importar); se aplica al arrancar y al importar. La desinstalación para el temporizador.
- CLI: `monitor vigila mostrar | guardar | afegir | esborrar | activar | desactivar | comprovar | estat | resum | serie | historial`.
- Pruebas: sección 8n. Las comprobaciones de páginas grandes (más de 128 KB) ya no se pasan como argumento de `bash -c`.

## 0.21.0 — 2026-12-15

- **MONITOR → Tráfico por equipo y por VLAN**: quién usa la conexión ahora y en la última hora, 24 h o 7 días, como el Torch de MikroTik o el Traffic Graph de pfSense.
  - **Ahora**: velocidad de Internet (bajada / subida), equipos con tráfico, cada VLAN con sus dos barras y los equipos que más usan, con su nombre (DHCP / VPN). Se actualiza cada 5 s.
  - **Internet y VLANs**: gráficas en bits/s con tooltip, huecos donde no hubo recogida y vista en tabla; modo claro y oscuro.
  - **Equipos que más usan**: total bajado y subido, mini gráfica y gráfica de cada equipo con un clic.
- Cuenta con nftables en una tabla propia (`inet dvelazquez_trafic`, gancho forward, prioridad 50) que no toca la del firewall ni la NAT. Temporizador `dvelazquez-trafic` cada 60 s → SQLite (`/var/lib/dvelazquez/trafic/trafic.db`): puntos de 1 min durante 24 h y de 15 min durante 7 días. Aguanta que los contadores vuelvan a cero.
- Va con Enrutar (al iniciarlo arranca, al detenerlo se para). Activar / desactivar, recoger ahora y borrar los datos desde la página.
- INICIO → Servicios: «Tráfico por equipo y VLAN» en el grupo Monitor.
- CLI: `monitor trafic estat | activar | desactivar | recollir | ara | serie <total|interfaz|VID|IP> <1h|24h|7d> | top <n> <periodo> | dades <periodo> [n] | buidar` (las consultas no llenan el DEBUG-LOG).
- Pruebas: sección 8m (tráfico real desde el laboratorio: pings y una descarga de 2 MB).

## 0.20.0 — 2026-12-15

- **MONITOR → Equipos** (nueva pestaña de la barra superior): inventario de todos los equipos vistos en la LAN: en línea o desconectado, MAC y fabricante, IP, VLAN, puerto del bridge, nombre (DHCP o reserva), primera y última vez, una etiqueta propia y si está aprobado. Resumen Equipos / En línea / Nuevos sin aprobar, filtros (VLAN, estado, solo nuevos, búsqueda) y **Actualizar cada minuto**.
- **Equipos nuevos**: una MAC desconocida sale como nueva (contador rojo y tarjeta con **Aprobar**, **Aprobar todos** y **Olvidar**) y se apunta un aviso en el nuevo registro común de eventos `/var/lib/dvelazquez/esdeveniments` (`fecha|equips|avis|texto`), del que leerán las alertas. También avisa si un equipo aprobado aparece en otra VLAN. En la primera recogida, un solo evento informativo.
- Va con la LAN: temporizador `dvelazquez-equips.timer` cada 60 s (y **Recoger ahora**). Solo lee la tabla MAC del bridge, la tabla ARP y el DHCP: no envía nada a la red. Fabricantes de la lista del IEEE si está instalado `ieee-data` (si no, una tabla reducida); las MAC locales o aleatorias se marcan.
- Datos en su propia base de datos `/var/lib/dvelazquez/equips/equips.db` (no van en Guardar Config ni en el paquete del TFTP); se borran con la configuración de fábrica y al desinstalar.
- INICIO → Servicios: grupo **Monitor** con el inventario de equipos. Diagnóstico: con la LAN en marcha y sin recogida, se arranca solo.
- CLI: `monitor equips mostrar [nous] | recollir | aprovar <mac|tots> | oblidar <mac> | etiqueta <mac> [<%XX>] | estat | aplicar | aturar`.
- Pruebas: sección 8l (equipo desconocido simulado con una macvlan en la VLAN 2).

## 0.19.0 — 2026-12-15

- **GESTIÓN → DNS dinámico**: un nombre (p. ej. `mirouter.duckdns.org`) que apunta siempre a la IP pública del router. Proveedor recomendado **DuckDNS** (gratis, sin caducidad ni confirmaciones, hasta 5 subdominios, solo token); también cualquier proveedor **dyndns2** (Dynu, deSEC, No-IP...).
- Va con la WAN: temporizador `dvelazquez-ddns.timer` que cada N minutos (1-60, 5 por defecto) mira la IP pública y solo avisa al proveedor si ha cambiado (o una vez al día); al cambiar la configuración avisa en la primera comprobación. **Actualizar ahora** a mano.
- Página con el estado (IP publicada, qué dice el DNS, última y próxima actualización, aviso si la WAN tiene IP privada o CGNAT), guía para sacar el nombre en DuckDNS, configuración y registro de las últimas actualizaciones. Errores claros del proveedor (token, `badauth`, `nohost`, `abuse`...).
- `ddns.conf` en Guardar Config y en el paquete del TFTP (validado al importar). El token va aparte (`/etc/dvelazquez/ddns/token`, solo root): no sale en el paquete, la página ni el DEBUG-LOG (`token=***`), y `curl` lo recibe por la entrada estándar.
- INICIO → Servicios: nuevo servicio **DNS dinámico** (grupo «Gestión interna»).
- Pruebas: sección 8k con un proveedor simulado (DuckDNS y dyndns2).

## 0.18.0 — 2026-12-15

- **INICIO → Servicios** (nuevo, debajo del Panel, que pasa a llamarse **Panel General**): un acceso por servicio en el menú de la izquierda con un punto de color (verde activo, gris inactivo, rojo error) y una página con todos: estado, motivo, unidad de systemd, desde cuándo y botón **Abrir**. Resumen Activos / Inactivos / Con error (filtra al pulsarlo), aviso arriba de los que tienen error y **Actualizar cada 15 s**.
- Servicios: primero los del Panel General en el mismo orden (WAN, Enrutamiento, LAN, Firewall, VPN) y después el cliente DHCP de la WAN, el bloqueo automático, el servidor DHCP de la LAN, el servidor TFTP, su aplicación automática, el TFTP de la copia de un switch, `dvelazquez_srv`, el arranque al encender, Apache, NetworkManager y el `tftpd-hpa` del sistema.
- **Error** detecta lo que ha fallado (unidad *failed*, con las últimas líneas de su registro) y lo que debería estar en marcha y no lo está (TFTP o DHCP activados con la LAN en marcha, WAN iniciada sin conexión o sin `dhcpcd`, LAN a medias, enrutamiento a medias, firewall sin cargar, VPN activada sin arrancar, NetworkManager o `tftpd-hpa` molestando).
- CLI: `config serveis` (consulta).
- Pruebas: sección 8j.

## 0.17.0 — 2026-12-15

- **Gestión → TFTP → Copia de un switch TP-Link Omada (SG2210MP)**: formulario con la IP, el usuario y la contraseña del switch (SSH o Telnet; puerto y contraseña de enable opcionales). El router entra en el CLI del switch, le ordena `copy startup-config tftp` (y antes, si se marca, `copy running-config startup-config`) y guarda la copia; la lista **Copias guardadas en el router** permite **descargarla** al equipo o borrarla (se guardan las 30 últimas).
- Para cada copia se abre un **TFTP temporal** en la IP del router en la VLAN del switch, que solo acepta ese switch y un archivo con nombre al azar, y se cierra al acabar. No hace falta tener activado el servidor TFTP; si está encendido en la misma IP se para mientras dura la copia.
- La **contraseña no se guarda** ni sale en el DEBUG-LOG (`clau=***`); la configuración del switch tampoco se registra.
- Errores claros: usuario o contraseña, contraseña de enable, switch que no responde, puerto cerrado, IP fuera de la LAN, error del switch (se enseña su mensaje) o archivo que no llega.
- Nuevo asistente `scripts/gestio/switch_omada.py` (Python 3, sin librerías extra). El instalador añade `python3` y `openssh-client` a los paquetes.
- Botón que dice qué está pasando mientras un formulario tarda (`data-espera`).
- Pruebas: sección 8i con un switch simulado (Telnet), y por separado contra un switch simulado por SSH.

## 0.16.0 — 2026-12-15

- **FIREWALL → Conexiones** (nueva pestaña del menú de la izquierda): quién hace peticiones al router y cómo bloquearlo.
  - **Mapa de conexiones**: grafo con el router en el centro, una zona por interfaz (Internet, VLANs, VPN) y las IPs de la última hora; tamaño y grosor según los intentos, bloqueadas en rojo. Filtros de origen, ventana y número de IPs, actualización cada 10 s, detalle al pasar el ratón y acciones con un clic. Puertos más pedidos.
  - **Tabla de IPs**: búsqueda, orden, nombre del equipo (DHCP / VPN), intentos al router y a través, puertos y estado; bloqueo de varias a la vez.
  - **Listas de direcciones** (bloqueo / confianza): IPs o redes, permanentes o temporales, alcance «lo que viene de ella» o «los dos sentidos», comentario, paquetes descartados, activar / desactivar y hacer permanente.
  - **Bloqueo automático** de quien abre demasiadas conexiones por minuto desde la WAN (desactivado de fábrica).
- **Activar / desactivar el firewall** (FIREWALL → Resumen y Conexiones): apagado, el router deja pasar todo como un Linux sin cortafuegos; las listas se conservan. `FW_ACTIU` en `firewall.conf`, respetado al arrancar.
- **Panel**: tarjeta de estado **Firewall** (Activo / Inactivo / Sin cargar) a la derecha de LAN, con bloqueadas, confianza, bloqueo automático e IPs vistas.
- **Panel**: tarjeta de estado **VPN** (Activo / Inactivo / Sin arrancar) después de la del Firewall, con interfaz y puerto, clientes activos y conectados y la dirección a la que se conectan.
  - Tabla nftables `inet dvelazquez` (input / forward / output): conjuntos dinámicos con contador para las IPs vistas y conjuntos con caducidad para las listas. Se carga al arrancar, al importar y con la configuración de fábrica.
  - `firewall.conf` entra en Guardar Config y en el paquete del TFTP (validado al importar). No deja bloquear el propio router, la puerta de enlace de la WAN ni la IP del panel.
- **Corrección**: el CLI montaba los argumentos con `printf` de awk usando cada palabra como formato, así que un `%` en una orden se estropeaba.
- Pruebas: sección 8h, con «atacantes» desde el Internet del laboratorio (bloqueo, alcance, confianza, bloqueo automático, paquete manipulado).

## 0.15.0 — 2026-12-14

- **GESTIÓN → VPN**: servidor **WireGuard** para entrar a la red desde Internet, debajo del TFTP en el menú de Gestión.
  - **Servidor**: dirección pública (con botón para detectar la IP pública), puerto UDP, red de la VPN, interfaz, MTU, DNS para los clientes, keepalive por defecto, bloquear IPv6 fuera del túnel, clientes entre ellos, conexiones desde la LAN hacia la VPN, ajuste de MSS y nueva clave del servidor.
  - **Clientes**: claves creadas por el router (archivo `.conf` para descargar y código **QR**) o por el propio cliente (solo su clave pública), clave precompartida, IP automática o fija, a dónde puede entrar (router, cada VLAN, Internet), túnel completo o dividido, keepalive, redes detrás del cliente (sede a sede) y activar / desactivar. Estado en vivo: conectado, último saludo, desde dónde y tráfico.
  - **Qué hace falta**: comprueba el router y dice qué hay que hacer fuera: la regla exacta de redirección de puertos en el router del operador si la WAN tiene IP privada, reserva de IP, CG-NAT, DDNS, otros cortafuegos y la app en los clientes.
  - Cortafuegos propio en nftables (`inet dvelazquez_vpn`): cada cliente solo llega a lo que tiene permitido. Los cambios de clientes se aplican sin cortar a los demás; la VPN va con la LAN.
  - `vpn.conf` entra en Guardar Config y en el paquete del TFTP (validado al importar). Las claves privadas se quedan en `/etc/dvelazquez/wireguard` (solo root) y nunca se escriben en el DEBUG-LOG.
- Diagnóstico: avisa si la red de la VPN pisa una VLAN o la WAN, o si falta WireGuard.
- Firewall: las tablas `inet dvelazquez_*` cuentan como de DVelázquez.
- Instalador: paquetes `wireguard-tools` y `qrencode`; la desinstalación quita `wg0` y su tabla.
- Pruebas: sección 8g, con un cliente real conectándose desde el «Internet» del laboratorio.

## 0.14.0 — 2026-12-14

- **Configuración de fábrica** nueva, preparada según los puertos del PC para que el router funcione nada más instalarlo:
  - VLANs en `br0`, todas con DHCP (`.100` – `.200`): **Admins** (1, `10.0.1.0/24`), **Usuarios** (10, `10.0.10.0/24`), **SCADA** (2, `10.0.2.0/24`) y **Camaras** (3, `10.0.3.0/24`). Sustituyen a Admin y DMZ en las instalaciones nuevas (las existentes no cambian).
  - El primer puerto es la WAN (DHCP); los demás, uno por VLAN sin etiquetar (Admins siempre tiene puerto) y los que sobran a Usuarios.
  - Arrancan WAN, LAN y Enrutar. El instalador la prepara y la deja guardada en una instalación nueva, y es la que se carga al arrancar si no hay nada guardado.
  - **☰ → Configuración de fábrica** (solo admin): enseña qué hará en este PC y la aplica tras confirmar. CLI: `config fabrica pla | preparar | aplicar`.
- **Diagnóstico** en el Panel: puertos, WAN (sin puerto, que no existe, sin cable), puertos guardados que ya no existen, VLANs inexistentes en un puerto, VLAN Admins sin puerto, redes solapadas (entre VLANs y con la WAN), rangos DHCP, programas que faltan y LAN a medias. Botón **Reparar automáticamente** para lo que se puede arreglar. Se pasa también al encender el PC y al final del instalador, reparando solo lo seguro (nunca borra la configuración de una tarjeta que tarda en aparecer). CLI: `config diagnosi [reparar]`.
- `wan.conf` de fábrica sin puerto fijo (`enp3s0`): se elige el primer puerto del PC.
- Pruebas: arranque con la configuración de fábrica (DHCP en las 4 VLANs y salida a Internet) y sección 8f.

## 0.13.0 — 2026-12-14

- Pestaña **FIREWALL** entre LAN y GESTIÓN, con nftables por debajo. Primera página, de solo consulta:
  - **Motor**: versión de nftables, tabla propia `inet dvelazquez` (aún sin crear), iptables sobre nftables, conexiones seguidas (conntrack) y reenvío IPv4.
  - **Tablas cargadas**: cadenas, reglas y quién gestiona cada tabla (iptables de Enrutar / TFTP, DVelázquez u otro programa), con enlace a sus reglas.
  - **Reglas activas**: `nft list ruleset` entero o de una tabla.
- CLI: `firewall estat | taules | regles [familia tabla]` (consultas en el DEBUG-LOG). La tabla pedida se valida (familia conocida, nombre sin caracteres raros y que exista).
- Instalador: paquete `nftables`.
- Pruebas: sección 8e.

## 0.12.0 — 2026-12-14

Rebranding: **JSBach pasa a llamarse DVelázquez**.

- Nombre nuevo en toda la web (login, barra superior con el logo «D», títulos, desinstalación), en el instalador y en la documentación.
- Rutas, servicios y archivos renombrados: `/usr/local/DVelazquez`, `/etc/dvelazquez`, `/var/log/dvelazquez`, `/var/lib/dvelazquez`, servicios `dvelazquez_srv` y `dvelazquez-arranque`, CLI `dvelazquez_cli`, base de datos `dvelazquez.db`, web en `/dvelazquez/`, instalador `install/install_dvz` y desinstalador `install/uninstall_dvz`. El prompt del servicio es `DVELAZQUEZ_v<versión>`.
- TFTP: archivos por defecto `dvelazquez-config.tgz` y `dvelazquez-subida.tgz`, carpeta `/srv/tftp/dvelazquez`.
- **Migración automática** al instalar encima de JSBach: se para el router con el programa anterior, se quitan sus servicios, su sitio de Apache y sus reglas, se pasan la configuración en uso y la guardada, los usuarios de la web, el certificado TLS, los registros y el historial del TFTP a las rutas nuevas, y el router vuelve a arrancar como estaba. Los valores por defecto del TFTP se cambian a los nombres nuevos (los personalizados se respetan).
- Se pueden importar los paquetes de configuración exportados con JSBach (`jsbach.db`).
- El modo oscuro elegido se conserva (la preferencia del navegador pasa al nombre nuevo).
- `uninstall_dvz` en un PC que solo tiene JSBach usa el desinstalador de JSBach.

## 0.11.0 — 2026-12-14 (beta)

Gestión interna con TFTP para bajar y subir la configuración, y modo oscuro.

- **Pestaña GESTIÓN** (entre LAN y DEBUG-LOG): servicios internos del router que solo se usan desde la VLAN Admin. Su menú tiene TFTP (estado, cómo acceder, archivos, configuración y registro).
- **Servidor TFTP** (`tftpd-hpa`, unidad `dvelazquez-tftp`), solo en la VLAN Admin:
  - escucha en la IP del router en `br0.1` o en otra IP propia de esa red, y en el puerto que se elija;
  - el cortafuegos (cadena `DVELAZQUEZ_TFTP`) solo deja pasar lo que llega por `br0.1` desde la red permitida;
  - arranca y se para con la LAN, y su configuración (`tftp.conf`) se guarda con Guardar Config.
- **Descargar** la configuración en uso (`dvelazquez-config.tgz`). Se publica al activar el servidor, con cada Guardar Config y con un botón.
- **Subir** una configuración (`dvelazquez-subida.tgz`, solo ese nombre). Se puede comprobar, aplicar ahora o cargar como configuración guardada, o aplicar sola al recibirla (opción desactivada por defecto). Queda un historial de los archivos importados.
- Se pueden cambiar todos los parámetros de `tftpd-hpa`: carpeta (chroot), permitir subir, umask, tamaño de bloque, reintento, rango de puertos de datos, detalle del registro, opciones rechazadas y modo permisivo.
- La página da las órdenes para Linux y Windows (tftp y curl), con botón para copiarlas.
- **Importar con seguridad**: el paquete se comprueba entero antes de cargarlo:
  - solo los archivos conocidos, sin carpetas, enlaces ni rutas `../`;
  - base de datos íntegra, sin disparadores, vistas ni tablas extra, y con cada valor validado (interfaces, VLANs, redes, DHCP, reservas);
  - `.conf` con solo claves conocidas y valores válidos.
- CLI nueva: `gestio tftp ...`, `config exportar` y `config importar`.
- **Modo oscuro**: interruptor sol / luna a la izquierda de Guardar Config. Se guarda en el navegador, cambia los tres marcos sin recargar y se aplica antes de pintar cada página. Los colores de la hoja de estilos pasan a variables.
- El instalador añade `tftpd-hpa` y desactiva el servicio del paquete, que escucha en todas las interfaces. El desinstalador para el TFTP, quita su cortafuegos y vuelve a activar ese servicio si lo había desactivado.
- Las configuraciones guardadas con versiones anteriores, que no tienen `tftp.conf`, usan el de fábrica y no cuentan como cambios sin guardar.
- Pruebas: sección 8d (pestaña, modo oscuro, validaciones, paquetes maliciosos y, con `tftpd-hpa`, descarga desde la VLAN Admin, bloqueo desde la DMZ, subida, importación manual y automática, e IP y puerto propios).

## 0.10.0 — 2026-12-14 (beta)

Varios bridges e interfaces bridge independientes, y el Switch dentro del menú LAN.

- **Interfaces bridge** `<bridge>.<VLAN>`: cada una tiene su nombre, bridge, VLAN, IP y CIDR, y sus puertos físicos. La misma VLAN puede repetirse en otro bridge (`br0.10` y `br1.10`) con otra red: a nivel 2 son redes separadas.
- **Varios bridges**: al iniciar la LAN se crea un bridge por cada uno que se use (`br0` siempre). Cada puerto físico está en un solo bridge. Al detener la LAN se borran todos.
- **Editor en LAN → Bridge**, debajo del esquema: una ficha por interfaz bridge para cambiar el nombre, el bridge (o crear uno nuevo), la VLAN, la IP/CIDR (la red se calcula sola) y los puertos físicos. Hay botones para añadir y borrar interfaces. El esquema dibuja un bloque por bridge.
- Admin (`br0.1`) y DMZ (`br0.2`) siguen protegidas: no se borran ni cambian de VLAN o de bridge.
- **Switch dentro de LAN**: desaparece la pestaña SWITCH. El menú LAN tiene tres secciones: **LAN** (Estado, VLANs, Bridge), **Switch** (Puertos, DHCP) y **Acciones**.
- Etiquetas de color **Puerto físico** (verde) e **Interfaz bridge** (azul) en los títulos y en las tarjetas, para no confundir los conectores con las redes del router.
- **DHCP por interfaz bridge** (`br1.10`...). La CLI sigue aceptando solo el VID (= `br0.<VID>`).
- CLI nueva: `lan configurar vlan editar <interfaz|nova> <bridge> <vid> <nom> <ip/cidr>`. Además, `vlan guardar` acepta el bridge, y `bridge establir` acepta el bridge del puerto.
- **Migración automática** de la base de datos de las versiones anteriores (la de uso y la guardada): todo queda en `br0` y la actualización no cuenta como cambio sin guardar.
- Pruebas: sección 7d (migración, validaciones, crear y editar `br1` desde la web, aislamiento de la misma VLAN en dos bridges, DHCP en `br1.10`) y menú LAN con tres secciones.

## 0.9.0 — 2026-12-14 (beta)

Pestaña SWITCH y bridge automático.

- **Pestaña SWITCH** nueva entre LAN y DEBUG-LOG, con **Puertos** (qué VLANs lleva cada puerto) y **DHCP**. El menú **LAN** se queda con Estado, **VLANs**, **Bridge** y las acciones.
- **Bridge automático**: al iniciar la LAN se leen todos los puertos físicos (menos la WAN) y entran en `br0`. Cada VLAN es su subinterfaz `br0.<VID>` con su puerta de enlace (`br0.1` → `10.0.1.1/24`, `br0.2` → `10.0.2.1/24`...).
  - Los puertos que no se han configurado nunca van **untagged a la VLAN 1 (Admin)**. Antes se quedaban fuera del bridge, y en una instalación nueva la LAN arrancaba sin ningún puerto.
  - Un puerto sin ninguna VLAN se guarda como tal (`0|0`) y se queda fuera del bridge. Antes se borraba su fila, y ahora eso significaría volver a la VLAN 1.
  - Si la WAN no está configurada o su interfaz no existe, los puertos sin configurar no se añaden y se avisa, para no meter la conexión a Internet en la LAN.
- Pruebas: 319 (sección 7c: menús y pestaña, puerto sin configurar a la VLAN 1, puerto fuera del bridge, configuración de fábrica con y sin WAN configurada).

## 0.8.0 — 2026-12-14 (beta)

Guardar Config: configuración guardada y configuración en uso, como en un router.

- Botón **Guardar Config** en la barra superior, a la izquierda del menú ☰. Guarda la configuración en uso en `/etc/dvelazquez/config`: VLANs, puertos, WAN, bridge, DHCP y reservas, y qué módulos están en marcha.
- El botón se pone **naranja** si hay cambios sin guardar (se comprueba en cada cambio de página). El panel de INICIO también lo avisa.
- Servicio nuevo **`dvelazquez-arranque`**: al encender el PC carga la configuración guardada y arranca WAN, LAN y Enrutar como estaban. Si no se ha guardado nunca, carga la **configuración por defecto** (VLANs Admin y DMZ, WAN en DHCP, router parado).
- Reiniciar `dvelazquez_srv` o actualizar no carga nada: solo un reinicio del PC.
- Al instalar esta versión sobre una anterior, la configuración actual se guarda sola para no perder nada.
- CLI: `config guardar | estat | arrencar`. El estado solo compara valores (comentarios y orden de los `.conf` no cuentan) y no llena el DEBUG-LOG.
- Ficheros de fábrica en `scripts/config/fabrica/`. El desinstalador borra también `dvelazquez-arranque` y la configuración guardada.
- Pruebas: 301 (sección 8c: guardar desde la web y por CLI, CSRF, avisos, arranque con la configuración guardada y con la de fábrica, reinicio de `dvelazquez_srv`).

## 0.7.0 — 2026-12-13 (beta)

DVelázquez pasa del catalán al español.

- **Web**: todas las páginas, menús, botones, avisos y mensajes (`lang="es"`). Ejemplos: Estado, Detener, Guardar, Puertos, Equipos con IP, Fijar IP, Cerrar sesión, Desinstalar DVelázquez.
- **Mensajes del router**: errores de validación, avisos y respuestas de WAN, LAN, DHCP, Enrutar y DEBUG-LOG ("Ya está activo", "VID no válido"...).
- **Instalador y desinstalador**: mensajes, ayuda (`-h`) y plan de desinstalación. El desinstalador reconoce también el registro de instalaciones antiguas escrito en catalán.
- **Comentarios** del código y **pruebas** (descripciones y secciones).
- **No cambian**, para no romper nada: las órdenes de la consola (`wan iniciar`, `lan aturar`, `enrutar estat`...), los nombres de funciones, ficheros y variables, la base de datos y los estados `ACTIVAT`/`DESACTIVAT` que se intercambian internamente.
- Corrección: `wan configurar` con una opción desconocida mostraba el nombre de una función pegado al mensaje.
- README actualizado con los nombres nuevos de la web.
- Pruebas: 261 correctas.

## 0.6.0 — 2026-12-13 (beta)

Servidor DHCP en la LAN.

- **LAN → DHCP**: un rango por VLAN, como en un router con switch gestionado. Cada puerto recibe IPs de su VLAN untagged y, en un trunk, de cada VLAN tagged. La tarjeta de cada VLAN dice qué puertos reciben IP.
- Por VLAN: activar/desactivar, rango, duración de la concesión y DNS. La puerta de enlace es la del router en la VLAN. Validación: rango dentro de la red, sin la puerta de enlace, red ni broadcast; DNS solo IPv4.
- **Equips amb IP**: concesiones vigentes con nombre, MAC, VLAN, **puerto** (de la tabla MAC del bridge) y caducidad. Botón **Fixar IP**.
- **Reserves**: IP fija por MAC (no la puerta de enlace, sin IPs repetidas, dentro de alguna VLAN).
- Servidor: `dnsmasq` solo DHCP (`port=0`), en una unidad propia `dvelazquez-dhcp` (`systemd-run`): arranca y se para con la LAN, se aplica al guardar, y sobrevive a un reinicio de `dvelazquez_srv`. Si una VLAN cambia de red, el rango se ajusta; si se borra, se borra su DHCP. Tablas nuevas `dhcp` y `dhcp_reserva` (se crean solas en bases de datos antiguas).
- CLI: `lan dhcp mostrar | guardar | reserves | reservar | alliberar | concessions | estat | aplicar`.
- Tablero: fila DHCP en la tarjeta LAN. DEBUG-LOG: registra `systemd-run`.
- Paquete nuevo: `dnsmasq-base` (ya viene en Ubuntu Desktop). El desinstalador para el DHCP y borra `/var/lib/dvelazquez`.
- **Corrección**: reiniciar `dvelazquez_srv` (p. ej. `install_dvz -s` al actualizar) mataba el `dhcpcd` de la WAN, que dejaba de renovar la IP. Ahora `KillMode=process`, y "WAN → Aturar" borra la IP aunque el `dhcpcd` ya no esté.
- Pruebas: 261 (sección DHCP: validaciones, CSRF, PCs del laboratorio que piden IP por un puerto normal y por un trunk, reservas, puertos, reinicios).

## 0.5.1 — 2026-12-13 (beta)

Desinstalar desde el instalador.

- `sudo bash install/install_dvz -d` (o `--uninstall`, `-d -y` sin preguntar): usa el desinstalador del repositorio, así que con `git pull` + `install_dvz -d` se puede desinstalar también una versión antigua que no lo traía.
- Instalaciones sin registro (anteriores a la 0.5.0): el registro se reconstruye del historial de apt (`/var/log/apt/history.log*`, también los comprimidos): solo las órdenes `apt-get install -y` del instalador de DVelázquez, con los paquetes pedidos y sus dependencias.
- Quita también la regla de NAT antigua sin el comentario `dvelazquez-nat`.
- Si DVelázquez no está instalado, lo dice y no hace nada.
- Probado: desinstalar la 0.5.0 con `-d -y`, y la v0.4.0 (sin desinstalador ni registro) con `git pull` + `install_dvz -d`: en los dos casos los paquetes quedan idénticos a los de antes de DVelázquez.

## 0.5.0 — 2026-12-13 (beta)

Desinstalador.

- `install/uninstall_dvz`: para el router (NAT, `br0`, `ip_forward`, IPv6, NetworkManager), borra el servicio, la web de Apache, el certificado, la clave de sesión, los logs y los ficheros, y desinstala los paquetes que instaló DVelázquez. Deja el PC con la configuración por defecto de Ubuntu.
- El instalador guarda en `/etc/dvelazquez/instalacio.conf` qué cambia (paquetes instalados, módulos de Apache activados, sitio por defecto desactivado) para que el desinstalador solo deshaga eso. Sin registre (instalaciones anteriores): valores por defecto de Ubuntu 24.04.
- Web: menú ☰ → **Desinstal·lar DVelázquez** (solo `admin`, también restringido en Apache). Página "Zona perillosa" con todo lo que se borrará y diálogo de confirmación: hay que escribir `Si estoy seguro de que deseo borrarlo` para que se active el botón rojo **OK**. La frase también se comprueba en el servidor y en el desinstalador; protección CSRF.
- Paquetes: solo los que instaló DVelázquez (el instalador registra también las dependencias que trae apt). Nunca `apt autoremove` general: cada borrado se simula antes y si se llevaría un paquete ajeno, no se hace.
- Se ejecuta con `systemd-run` en una unidad propia (`dvelazquez-desinstalacio`) para que no muera al parar `dvelazquez_srv`. La web muestra una pantalla de progreso que detecta cuándo ha terminado.
- Laboratorio: el DHCP del ISP simulado es *authoritative* (tras recrear el laboratorio la WAN tardaba en obtener IP).
- Pruebas: 218 (permisos, frase incorrecta, CSRF y plan, sin desinstalar). La desinstalación real se ha probado aparte.

## 0.4.0 — 2026-12-13 (beta)

Página de login y acceso por cualquier dirección.

- **Página de login** propia con el estilo de la web (en lugar de la ventana del navegador): `mod_auth_form` con el mismo fichero de usuarios. Sesión en galeta cifrada (`mod_session_crypto`), `HttpOnly`, `Secure`, `SameSite=Strict`, 1 hora. Mensajes de contraseña incorrecta y de sesión cerrada.
- Menú ☰ → **Tancar sessió**.
- Si la sesión caduca dentro de un marco, el login ocupa toda la ventana.
- Se entre como se entre (`http://`, `https://`, `localhost`, la IP, `/`, cualquier ruta) se acaba en el login por HTTPS: el HTTPS redirige todo lo que no es `/dvelazquez/` a la web.
- El instalador desactiva el sitio por defecto de Apache (`000-default`), que en una máquina limpia mostraba la página de bienvenida de Apache.
- `APACHE_IPS="*"` por defecto: la web responde por todas las interfaces (la IP del PC, otra máquina). Se puede limitar como antes.
- El certificado incluye también las IPs del PC al instalar, y se genera como certificado de servidor (`CA:FALSE`), sin el aviso de Apache.
- Pruebas: login, logout, galeta, redirecciones desde `/`, por IP y sitio por defecto desactivado (198 pruebas).

## 0.3.1 — 2026-12-13 (beta)

Correcciones de documentación para instalar en una máquina nueva.

- README: URL real del repositorio, paquete `openssl` y paso del certificado HTTPS en la lista del instalador.
- README: guía para probarlo en una VM de Ubuntu 24.04 (VirtualBox o Hyper-V) con varias tarjetas: modo promiscuo / suplantación de MAC en las tarjetas LAN, trunk de VLANs y clientes.
- Las tarjetas de red de una VM (virtio, e1000, Hyper-V) se detectan solas.
- Instalación limpia probada desde `git clone` (sin instalación previa ni certificado).

## 0.3.0 — 2026-12-13 (beta)

Funcionalidad nueva.

- **HTTPS**: la web va por `https://` (puerto 443) con un certificado autofirmado que genera el instalador (EC P-256, válido para `localhost`, el nombre del PC, `127.0.0.1`, `::1` y `10.0.1.1`). Se guarda en `/etc/dvelazquez/tls/` y se conserva al reinstalar; `install_dvz -t` lo regenera.
- El puerto 80 solo redirige a HTTPS (conserva el host y la ruta) y nunca pide la contraseña.
- Solo TLS 1.2 y 1.3; cabeceras `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`.
- Configuración: `APACHE_IPS`, `APACHE_PORT_HTTPS` y `APACHE_PORT_HTTP` sustituyen a `APACHE_IP_PORT`.
- El instalador comprueba que Apache escucha en HTTPS (un reload no abre puertos nuevos).
- 180 pruebas.

## 0.2.0 — 2026-12-13 (beta)

Funcionalidad nueva.

- **DEBUG-LOG** (pestaña nueva a la derecha de LAN): pseudo terminal con todo lo que ejecuta el router.
  - Cada orden recibida, los comandos de Linux que lanza (`ip`, `bridge`, `iptables`, `sysctl`, `sqlite3`, `dhcpcd`, `nmcli`, `resolvectl`, `systemctl`, `ping`) con su salida, errores y código de retorno, la respuesta enviada a la web y los errores de bash.
  - Los errores esperados (que el script descarta con `2>/dev/null`) se muestran atenuados para distinguirlos de los fallos reales.
  - Auto-refresco cada 3 s, búsqueda, filtro "Només errors", acciones o todo (con consultas), descarga en texto y botón para vaciar.
- El registro está en `/var/log/dvelazquez/debug.log` (rota a `debug.log.1` a los 2 MB). Nueva orden del servicio: `log mostrar [N] [accions|tot] | buidar | mida`.
- 167 pruebas.

## 0.1.0 — 2026-12-13 (beta)

Gran cambio respecto a la versión inicial.

### Web
- Interfaz nueva con estilo UniFi: barra superior con pestañas, menú lateral, tarjetas con cabecera separada, bordes marcados y tablero de inicio (WAN, Enrutar, LAN, puertos y VLANs).
- **VLANs**: selector gráfico de puertos al crear o modificar una VLAN (clic: — → Untagged → Tagged), con una sola VLAN nativa por puerto y la WAN bloqueada.
- **Ports**: frontal del router y editor por puerto (Untagged / Tagged / — para cada VLAN).
- **Bridge** (nuevo): esquema VLANs → br0 → puertos con estado STP, configuración de STP y memoria de MAC, tabla de equipos conectados (MAC, IP, puerto, VLAN).
- **WAN**: selección del puerto WAN en el frontal, modo DHCP / manual.
- **Enrutar**: detalle de reenvío IPv4, NAT (MASQUERADE), interfaz de salida y conexiones traducidas.
- Botón "Aplicar ara" para reiniciar la LAN tras cambios.

### Seguridad
- Autenticación básica de Apache (usuario inicial `admin` / `admin`), cambio de contraseña y gestión de usuarios (solo `admin`).
- Formularios por POST con comprobación de origen (CSRF) y escape de HTML.
- Validación de IP, IP/CIDR, VLAN ID (1–4094) y nombre de VLAN.

### Red
- `lan iniciar` / `aturar` idempotentes, `lan reiniciar`; la WAN nunca entra al bridge.
- Corregido: la VLAN 1 quedaba como nativa sin etiqueta en `br0` y `br0.1` no recibía tráfico.
- Enrutar: regla MASQUERADE única y marcada (`dvelazquez-nat`); se borra aunque cambie la WAN.
- `wan iniciar` mantiene IPv6 en el loopback (web local por `::1`).
- Detección automática de los puertos físicos cableados.

### Instalación y pruebas
- Instalador completo para Ubuntu 24.04 (`sudo bash install/install_dvz`): paquetes, ficheros, base de datos nueva, Apache, usuarios y servicio. Al reinstalar conserva base de datos, WAN, bridge y usuarios.
- Laboratorio WSL con interfaces veth (`test/lab_wsl.sh`) y batería de 145 pruebas (`test/proves.sh`).

## 0.0.1

Versión inicial (`0.01`): CLI `dvelazquez` con módulos WAN, Enrutar y LAN, y web CGI básica.
