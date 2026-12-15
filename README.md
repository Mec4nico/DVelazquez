# DVelázquez — Router Linux con administración web

## 1. Instalación

### Requisitos

| | |
|---|---|
| Sistema | **Ubuntu 24.04 Desktop** (recomendado: usa NetworkManager, que DVelázquez para al iniciar la WAN) |
| Red | Mínimo 2 tarjetas de red cableadas: 1 WAN + 1 o más LAN (la PoC: 6 → 1 WAN + 5 LAN) |
| Usuario | Con permisos `sudo` |
| Internet | Durante la instalación (para `apt`) |

> **Ubuntu Server**: también funciona, pero la red la gestiona netplan/systemd-networkd y DVelázquez no la para.
> Deja en `/etc/netplan/` solo la interfaz que uses para administrar y **no** configures en netplan los puertos del router.


### Paso 1 — Instalar git y clonar el repositorio

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/Mec4nico/DVelazquez.git
cd DVelazquez
```

### Paso 2 — (Opcional) Revisar la configuración del instalador

Abre `install/install_variables.conf`. Lo único que normalmente querrás tocar:

| Variable | Por defecto | Para qué |
|---|---|---|
| `APACHE_IPS` | `*` | Desde dónde se puede abrir la web. `*` = desde cualquier interfaz (localhost, la IP del PC u otro equipo). Para limitarla: `127.0.0.1 [::1] 10.0.1.1`. Ver [administrar desde otro equipo](#administrar-desde-otro-equipo) y la sección 8. |
| `APACHE_PORT_HTTPS` / `APACHE_PORT_HTTP` | `443` / `80` | La web va por **HTTPS**; el puerto HTTP solo redirige a HTTPS. |
| `AUTH_USUARI` / `AUTH_CONTRASENYA` | `admin` / `admin` | Usuario inicial de la web (lo cambiarás en el paso 4). |

### Paso 3 — Ejecutar el instalador

```bash
sudo bash install/install_dvz
```

> Usa `sudo bash ...` (no `./install_dvz`): así funciona aunque git no haya guardado el permiso de ejecución.

El instalador, en este orden:

1. Instala los paquetes: `socat sqlite3 apache2 apache2-utils netcat-openbsd iproute2 iptables dhcpcd-base openssl dnsmasq-base tftpd-hpa nftables wireguard-tools qrencode` (el servicio `tftpd-hpa` del sistema se desactiva: DVelázquez arranca el suyo, solo en la VLAN Admin).
2. Copia el proyecto a `/usr/local/DVelazquez` (sin `.git`) y pone permisos.
3. Crea una base de datos nueva con las VLANs de fábrica (ver [Configuración de fábrica](#configuración-de-fábrica)).
4. Crea el usuario web `admin` / `admin`.
5. Genera el certificado HTTPS autofirmado (`/etc/dvelazquez/tls/`).
6. Configura Apache (`/etc/apache2/sites-available/dvelazquez.conf`): HTTPS en el 443, el 80 redirigiendo a HTTPS, la página de login y desactiva la página por defecto de Apache.
7. Instala y arranca el servicio `dvelazquez_srv`.
8. En una instalación nueva, prepara la **configuración de fábrica** para los puertos de este PC y la deja guardada: al encender el PC el router arranca solo.
9. Pasa el **diagnóstico** (🩺): dice lo que no está bien y arregla lo que se puede.

#### Configuración de fábrica

Pensada para que el router funcione nada más instalarlo:

| VLAN | VID | Red | Router | DHCP |
|---|---|---|---|---|
| **Admins** | 1 | `10.0.1.0/24` | `10.0.1.1` | `.100` – `.200` |
| **Usuarios** | 10 | `10.0.10.0/24` | `10.0.10.1` | `.100` – `.200` |
| **SCADA** | 2 | `10.0.2.0/24` | `10.0.2.1` | `.100` – `.200` |
| **Camaras** | 3 | `10.0.3.0/24` | `10.0.3.1` | `.100` – `.200` |

- Todas en el bridge `br0`, con la memoria de MACs y el STP por defecto.
- El **primer puerto** (por orden de nombre: `enp1s0`, `enp2s0`...) es la **WAN**, por DHCP.
- Los demás, **uno por VLAN y sin etiquetar**, en el orden de la tabla: el segundo puerto es Admins (siempre tiene puerto), el tercero Usuarios, el cuarto SCADA y el quinto Camaras. Si hay más puertos, los que sobran van a Usuarios. Con el PC de 6 tarjetas: WAN + Admins + Usuarios + SCADA + Camaras + Usuarios.
- Arrancan WAN, LAN y Enrutar.

Para volver a ella: **☰ → Configuración de fábrica** (solo `admin`, enseña antes qué hará en este PC) o `config fabrica aplicar` en el CLI (`config fabrica pla` solo enseña el plan).

#### Diagnóstico

El **Panel General** (INICIO) muestra el diagnóstico arriba del todo: **todo correcto** o una lista de errores y avisos, con el botón **Reparar automáticamente** si alguno se puede arreglar solo. Lo que comprueba:

| Problema | ¿Se repara solo? |
|---|---|
| Ningún puerto, o uno solo (no queda ninguno para la LAN) | No: hace falta otra tarjeta |
| La WAN sin puerto | Sí: pasa a ser el primer puerto |
| El puerto de la WAN no existe en el PC | Con el botón Reparar (al arrancar no: la tarjeta puede tardar en aparecer) |
| La WAN no es un puerto físico, o no tiene cable | No (aviso) |
| La WAN también tiene VLANs de la LAN guardadas | Sí |
| Un puerto guardado que ya no existe (tarjeta quitada) | Con el botón Reparar |
| Un puerto con una VLAN que no existe en su bridge | Sí: se le quita esa VLAN |
| Ningún puerto en la VLAN 1 (Admins): no se podría entrar a la web | Sí, si hay un puerto sin VLANs; si no, dice cómo |
| Redes de VLANs que se solapan, o una VLAN en la misma red que la WAN | No: hay que cambiar la red |
| Rango DHCP fuera de su red, o de una VLAN que ya no existe | Sí: rango por defecto / se borra |
| Falta algún programa (dnsmasq, nft, socat...) | No: vuelve a ejecutar el instalador |
| La LAN en marcha a medias (falta una interfaz bridge) | Con el botón Reparar (reinicia la LAN) |

El diagnóstico también se pasa (y se repara lo seguro) **al encender el PC**, antes de arrancar el router, y al final del instalador. CLI: `config diagnosi` (solo mirar), `config diagnosi reparar`.

Al final debe salir:

```
🔒 Generant el certificat TLS autofirmat...
   Vàlid per a: DNS:localhost DNS:<nombre-del-pc> IP:127.0.0.1 IP:::1 IP:10.0.1.1
   Huella: 1B:0E:27:...
...
✅ Servei dvelazquez_srv actiu (DVELAZQUEZ_v0.x.y)
🎨 DVelázquez instal·lat: https://localhost  (usuari admin / admin)
```

Apunta la **huella** (SHA-256 del certificado): sirve para comprobar en el navegador que el certificado es el de tu router.

Apache y `dvelazquez_srv` quedan habilitados: **arrancan solos al encender el PC**. El router arranca con la configuración guardada con **Guardar Config** (paso 8b).

---

### Todas las opciones de `install/install_dvz`

Se ejecuta siempre con `sudo bash install/install_dvz [opción]` desde la carpeta del repositorio. Sin opción hace la instalación completa; con una opción hace **solo esa parte** (útil para actualizar o arreglar algo sin repetirlo todo).

| Opción | Qué hace | Cuándo usarla |
|---|---|---|
| *(ninguna)* | Instalación completa: paquetes, ficheros, usuario web, Apache + HTTPS, servicios, configuración de fábrica (si es nueva) y diagnóstico. | Primera instalación y **actualizar** (`git pull` y otra vez). Conserva la configuración, la guardada y los usuarios. |
| `-a` | Solo instala los paquetes con `apt` (lista `APPS` de `install_variables.conf`). | Si falta algún programa (lo dice el diagnóstico). |
| `-f` | Solo copia los ficheros a `/usr/local/DVelazquez`, conservando la base de datos y los `.conf` en uso (`wan.conf`, `bridge.conf`, `tftp.conf`, `vpn.conf`, `firewall.conf`, `ddns.conf`, `dns.conf`). | Actualizar solo el código. Después reinicia el servicio con `-s`. |
| `-w` | Solo configura el sitio web de Apache (puertos, `APACHE_IPS`, login, HTTPS). | Tras cambiar `APACHE_IPS` o los puertos en `install_variables.conf`. |
| `-u` | Solo configura la autenticación web (usuario inicial `AUTH_USUARI` / `AUTH_CONTRASENYA`). | Si has perdido el acceso a la web. |
| `-s` | Solo instala los servicios `dvelazquez_srv` (y lo arranca) y `dvelazquez-arranque` (al encender el PC). | Tras `-f`, o si el servicio no arranca. |
| `-t` | Regenera el certificado TLS autofirmado del HTTPS y recarga Apache. | Tras cambiar el nombre o la IP del PC (el navegador avisa de que no coincide). |
| `-d` (o `--uninstall`, `--desinstalar`) | **Desinstala** DVelázquez y deja el PC como Ubuntu por defecto. Enseña qué hará y pide escribir la frase de confirmación. | Ver [Desinstalar DVelázquez](#desinstalar-dvelázquez). |
| `-d -y` | Desinstala **sin preguntar**. | Scripts o reinstalaciones limpias. |
| cualquier otra | Muestra esta lista de opciones. | |

> Si `install_dvz` detecta una instalación antigua con el nombre **JSBach**, la migra y hace la instalación completa aunque le pases una opción.

---

## 2. Qué es DVelázquez

DVelázquez convierte un PC con Ubuntu 24.04 y varias tarjetas de red en un router:

- **WAN**: salida a Internet por DHCP o con IP fija.
- **LAN**: bridges (`br0`, `br1`...) con **interfaces bridge** `<bridge>.<VLAN>` (`br0.1`, `br0.10`, `br1.10`...), cada una con su IP y su red. La misma VLAN puede repetirse en otro bridge con otra red y otros puertos.
- **Switch** (dentro del menú LAN): los **puertos físicos** (a qué bridge pertenecen y qué VLANs llevan, untagged / tagged) y el servidor DHCP.
- **Enrutar**: reenvío IPv4 y NAT de las VLANs hacia la WAN.
- **Web** de administración por **HTTPS** con página de login y usuarios.
- **Firewall**: cortafuegos con **nftables**: consulta del motor, las tablas y las reglas cargadas, y **Conexiones**, un mapa de las IPs que hacen peticiones al router con listas para bloquearlas o marcarlas de confianza y bloqueo automático de escaneos.
- **Gestión**: servicios del propio router: el **TFTP** para bajar y subir la configuración (solo desde la VLAN Admin) y copiar la de un switch TP-Link Omada, una **VPN WireGuard** para entrar a la red desde Internet, **DNS dinámico** (DuckDNS) para tener un nombre fijo y un **DNS local** que da nombre a los equipos y bloquea publicidad y malware.
- **Monitor**: lo que pasa en la red: **inventario de equipos** (todos los equipos vistos en la LAN, con su VLAN, puerto, IP, nombre y fabricante), aviso de los **equipos nuevos** gráficas de **tráfico por equipo y por VLAN** (ahora, 24 horas y 7 días) y **vigilancia** de la WAN, de Internet y de los equipos importantes (latencia, pérdida y caídas, con gráficas e historial).
- **DEBUG-LOG**: terminal en la web con todos los comandos que ejecuta el router.
- **Modo oscuro**: interruptor sol / luna en la barra superior.

> Hasta la versión 0.11.0 el proyecto se llamaba **JSBach** (también el repositorio, hasta la 0.16.0: la URL antigua sigue redirigiendo). Al instalar encima de una instalación de JSBach se migra sola (ver **Actualizar** en la tabla de uso diario).

```
Navegador ─HTTPS─► Apache (CGI /dvelazquez) ─► servicio dvelazquez_srv (socket Unix, root) ─► scripts wan / lan / enrutar
```

---

## 3. Configuración desde la web

### Paso 4 — Entrar y cambiar la contraseña

1. En el navegador: **localhost** (en el propio PC) o **la IP del PC** (desde otro equipo). Da igual cómo entres (`http://`, `https://`, con o sin ruta): siempre acabas en la **página de login** por HTTPS.
2. La primera vez el navegador avisa de que **la conexión no es privada**: es normal, el certificado es **autofirmado** (lo ha creado el instalador, no una autoridad de Internet). La conexión sí va cifrada. Pulsa **Configuración avanzada → Continuar a localhost**. Si quieres comprobarlo, en el candado → certificado, la huella SHA-256 debe coincidir con la "Huella" del instalador (`openssl x509 -in /etc/dvelazquez/tls/dvelazquez.crt -noout -fingerprint -sha256`).
3. En la página de login: usuario `admin`, contraseña `admin` → **Entrar**.
4. Arriba a la derecha, menú **☰ → Cambiar contraseña** (mínimo 8 caracteres).
   Después vuelve a entrar con la nueva contraseña.

La sesión dura 1 hora; para salir: **☰ → Cerrar sesión**.

Desde **☰ → Gestionar usuarios** (solo `admin`) puedes crear más usuarios. Los usuarios normales pueden usar la web pero no gestionar usuarios.

### Paso 5 — Elegir el puerto WAN

1. Pestaña **WAN → Configuración**.
2. Haz clic en el **puerto conectado a Internet** (el de tu router/ISP). Se marca en naranja.
3. Modo **DHCP** (lo normal) o **Manual** (IP/máscara, puerta de enlace y DNS).
4. **Guardar**.

Los números de puerto (1, 2, 3…) siguen el orden de las tarjetas (`enp1s0`, `enp2s0`…). Para saber cuál es cuál, conecta un cable: el puerto con cable muestra el **punto verde**.

### Paso 6 — VLANs

Pestaña **LAN → VLANs**. Ya existen las de fábrica: **Admins (1)**, **Usuarios (10)**, **SCADA (2)** y **Camaras (3)**. Las VLANs 1 y 2 de `br0` están protegidas: no se pueden borrar.

- **+ Crear VLAN**: nombre (sin espacios), VLAN ID (1–4094), red en CIDR (`10.0.10.0/24`) y puerta de enlace (`10.0.10.1/24`).
- En la misma pantalla, **haz clic en cada puerto** para elegir su estado en esa VLAN:
  `—` (no pertenece) → **Untagged** (azul) → **Tagged** (azul claro) → `—`
- **Modificar** en una VLAN existente abre la misma pantalla.

### Paso 7 — Puertos físicos (LAN → Switch → Puertos)

El menú de la izquierda de **LAN** tiene tres secciones, cada una con su color:

| Sección | Qué contiene | Etiqueta |
|---|---|---|
| **LAN** | Estado, VLANs y Bridge: las redes del router (**interfaces bridge**, con su IP) | azul · *Interfaz bridge* |
| **Switch** | Puertos y DHCP: los conectores RJ45 (**puertos físicos**) | verde · *Puerto físico* |
| **Acciones** | Iniciar, Detener, Reiniciar | |

Cada página lleva en el título la etiqueta **Puerto físico** o **Interfaz bridge**, para que siempre se sepa qué se está configurando.

Al pulsar **LAN → Iniciar**, DVelázquez lee **todos los puertos físicos** (menos el de la WAN) y mete cada uno en su bridge (`br0` si no lo has cambiado). Cada VLAN es una subinterfaz `br0.<VID>` con su puerta de enlace: `br0.1` → `10.0.1.1/24`, `br0.2` → `10.0.2.1/24`... Por defecto, los puertos que no has configurado nunca van **untagged a la VLAN 1 (Admin)**, como en un switch recién sacado de la caja. El router funciona sin tocar nada más.

> Si la WAN no está configurada (paso 5), los puertos sin configurar **no** se añaden: así la tarjeta de Internet nunca acaba dentro de la LAN.

Para cambiar lo que lleva cada puerto, ve a **LAN → Switch → Puertos**: frontal con todos los puertos físicos. Haz clic en un puerto (o en **Modificar**) para elegir su **bridge** y, para cada VLAN de ese bridge, **Untagged / Tagged / —**. Un puerto físico está en un solo bridge.

- **Untagged (VLAN nativa)**: para un PC, impresora, etc. Solo puede haber **una** por puerto.
- **Tagged**: para un switch gestionable, un punto de acceso o un servidor con VLANs (trunk).
- **Sin ninguna VLAN**: el puerto se queda fuera del bridge.

Ejemplo de la PoC (6 tarjetas):

| Puerto | Uso | Configuración |
|---|---|---|
| 1 | WAN | (Internet) |
| 2 | PC de administración | Admin untagged |
| 3 | Servidor DMZ | DMZ untagged |
| 4 | Switch gestionable | Admin, DMZ y Convidats tagged |
| 5 | Wi-Fi invitados | Convidats untagged |
| 6 | Libre | — |

### Paso 7b — Bridges e interfaces bridge

Pestaña **LAN → Bridge**: un esquema por bridge (`br0`, `br1`...) con las tres capas del router:

- **Arriba**: sus **interfaces bridge** (`<bridge>.<vid>`), la puerta de enlace de cada red.
- **Centro**: el bridge, con su MAC y la configuración.
- **Abajo**: sus **puertos físicos**, con su estado: **Forwarding** (verde, pasa tráfico), **Listening/Learning** (naranja, STP arrancando), **sin enlace** o **fuera del bridge** (si no tiene ninguna VLAN).

**Debajo del esquema, el editor de interfaces bridge**: una ficha por interfaz (clic en una interfaz del esquema para abrirla) donde cambias:

- **Nombre**, **bridge** (o **Nuevo bridge…** para crear `br1`, `br2`...), **VLAN ID**, **IP del router** y **CIDR** (la red se calcula sola).
- Los **puertos físicos** que la llevan: clic → Untagged → Tagged. Si marcas un puerto de otro bridge, se mueve a este.
- **+ Añadir interfaz bridge** crea una nueva; **Borrar** la quita de sus puertos y borra su DHCP.
- `br0.1` (Admins) y `br0.2` (SCADA; DMZ en instalaciones anteriores a la 0.14.0) están protegidas: se pueden cambiar el nombre, la IP y los puertos, pero no la VLAN ni el bridge.

Ejemplo: la VLAN 10 en `br0` (`10.0.10.1/24`, puertos 2-3) y otra VLAN 10 en `br1` (`10.0.110.1/24`, puerto 5): son dos redes separadas aunque compartan el número de VLAN.

Los cambios de interfaces se aplican al reiniciar la LAN. Desde esta página también puedes:

- Activar **Spanning Tree (STP)** si conectas varios switches entre sí (evita bucles). Con STP, un puerto tarda unos 30 s en pasar tráfico al activarse.
- Cambiar la **memoria de las MAC** (300 s por defecto).
- Ver los **equipos conectados**: MAC, IP, puerto y VLAN de cada equipo que ha enviado tráfico. Se puede **vaciar la tabla MAC**.

Estos cambios se aplican al momento si la LAN está activa y se guardan en `scripts/lan/bridge.conf`.

### Paso 7c — DHCP (opcional): repartir IPs

**LAN → Switch → DHCP**. Como en un router con switch gestionado, el DHCP es **por VLAN** (por interfaz bridge: un rango para `br0.10` y otro para `br1.10`), no por cable:

- Cada puerto recibe las IPs de la VLAN que tiene **untagged** (PCs, impresoras...).
- En un puerto **trunk**, cada VLAN **tagged** recibe las suyas (switch gestionable, punto de acceso con varias SSID).
- Para que un puerto concreto reparta IPs de un rango: pon ese puerto *untagged* en una VLAN (LAN → Switch → Puertos) y activa el DHCP de esa VLAN. La tarjeta de cada VLAN dice qué puertos recibirán IP.

En cada VLAN:

| Campo | Ejemplo | |
|---|---|---|
| Servidor DHCP | Activat | |
| Rango | `10.0.1.100` – `10.0.1.200` | Dentro de la red de la VLAN, sin la puerta de enlace. Deja fuera las IPs fijas. |
| Duración | 12 h | Cada cuánto renuevan los equipos. |
| DNS | `1.1.1.1,8.8.8.8` | La puerta de enlace (`10.0.1.1`) se envía sola. Con el **DNS local** activado (paso 8c-quater), las VLANs que lo usan reciben como DNS la IP del router. |

Abajo:

- **Equipos con IP**: cada equipo que ha recibido IP, con su nombre, MAC, VLAN, **puerto** del router y cuándo caduca. **Fijar IP** le reserva esa IP.
- **Reservas (IP fija)**: una MAC siempre recibe la misma IP (servidores, impresoras). Mejor fuera del rango.

Los cambios se aplican al momento si la LAN está activa. El servidor (dnsmasq, solo DHCP) arranca y se para con la LAN.

### DEBUG-LOG (para encontrar fallos)

Pestaña **DEBUG-LOG** (a la derecha de LAN): una terminal con todo lo que hace el router, agrupado por orden:

```
19:15:51 dvelazquez> enrutar iniciar
19:15:51   # sysctl -w net.ipv4.ip_forward=1
             net.ipv4.ip_forward = 1
19:15:51   # iptables -t nat -A POSTROUTING -o wan0 -m comment --comment dvelazquez-nat -j MASQUERADE
         → NAT (MASQUERADE) actiu: sortida per wan0
19:15:51   └ correcte · 44 ms
```

- `dvelazquez>` orden recibida · `#` comando de Linux (con su **código** si falla) · en rojo los **errores** · atenuados los errores esperados (comprobaciones que el script ignora) · `→` respuesta a la web.
- **Solo errores** deja solo las órdenes que han fallado; el buscador filtra por cualquier texto (`br0`, `iptables`, `Error`...).
- Por defecto se ven las **acciones**; "Todo (con consultas)" muestra también las consultas de estado que hace la web al cargar cada página.
- El fichero es `/var/log/dvelazquez/debug.log` y se puede descargar desde la web.

### Paso 8 — Arrancar el router (en este orden)

1. **WAN → Iniciar**
   ⚠️ Para NetworkManager y desactiva IPv6: el PC pierde la red "normal" de Ubuntu y pasa a gestionarla DVelázquez.
2. **LAN → Iniciar** — crea los bridges (`br0`, `br1`...) y sus interfaces `<bridge>.<VID>`, y añade cada puerto físico a su bridge (los no configurados, a `br0` en la VLAN 1).
3. **ENRUTAR → Iniciar** — activa el reenvío IPv4 y el NAT (MASQUERADE) por la interfaz WAN.
   En **ENRUTAR → Estado** se ve el detalle: reenvío, NAT, interfaz de salida y conexiones traducidas.

En **INICIO** (panel) las tres tarjetas deben estar en verde **Activo**.

> Si cambias VLANs o puertos con la LAN ya activa, aparece **"Aplicar ahora"**: reinicia la LAN para aplicar los cambios.

### Paso 8b — Guardar Config (para que sobreviva a un reinicio)

Como en un router de verdad, hay dos configuraciones:

- **En uso**: los cambios de la web se aplican al momento.
- **Guardada**: la que se carga al **encender el PC**.

Cuando el router funcione como quieres, pulsa **Guardar Config** (arriba a la derecha, a la izquierda del menú ☰). Guarda las VLANs, los puertos, la WAN, el bridge, el DHCP con sus reservas y **qué módulos están en marcha** (WAN, LAN, Enrutar).

| El botón | Qué significa |
|---|---|
| Punto verde | Lo que está en uso es lo guardado. |
| Naranja | **Hay cambios sin guardar**: si se reinicia el PC se pierden. El panel de INICIO también lo avisa. |

Al encender el PC, el servicio `dvelazquez-arranque` hace esto:

- **Si se ha guardado**: carga la configuración guardada y arranca WAN, LAN y Enrutar tal como estaban al guardar. Los cambios hechos después de guardar se pierden.
- **Si no se ha guardado nunca**: carga la **configuración de fábrica** (VLANs Admins, Usuarios, SCADA y Camaras, primer puerto como WAN, un puerto por VLAN) y arranca WAN, LAN y Enrutar.
- En los dos casos, antes de arrancar pasa el **diagnóstico** y repara lo que es seguro reparar solo.

Los usuarios de la web, el certificado HTTPS y el DEBUG-LOG no forman parte de la configuración: no cambian al reiniciar.

La configuración guardada está en `/etc/dvelazquez/config` (solo root). Por consola:

- `config guardar`: guarda la configuración en uso.
- `config estat`: dice si está guardada y si hay cambios pendientes.
- `config arrencar`: hace a mano lo mismo que al encender el PC.

### Paso 8c — Gestión → TFTP (opcional): bajar y subir la configuración

Pestaña **GESTIÓN** (entre LAN y DEBUG-LOG). Es un servidor TFTP, como el `copy running-config tftp:` de un router Cisco, que **solo responde a la VLAN Admin** (`br0.1`):

- Escucha en una IP de la red Admin: la del router (`10.0.1.1`) u otra libre de esa red, que se añade a `br0.1` solo para el TFTP.
- Un cortafuegos (cadena `DVELAZQUEZ_TFTP`) descarta lo que llegue al puerto del TFTP por otra interfaz (otras VLANs, la WAN) o desde fuera de la red permitida.
- Arranca y se para con la LAN. Su configuración (`scripts/gestio/tftp.conf`) se guarda con **Guardar Config**.

En la página:

1. **Activar TFTP** y, en **Configuración**, elegir la IP, el puerto (69), los equipos permitidos (toda la VLAN Admin o una parte, p. ej. `10.0.1.10/32`) y la carpeta (dentro de `/srv` o en `/tftpboot`). También están las opciones de `tftpd-hpa`: umask, tamaño de bloque, reintento, puertos de datos, detalle del registro, opciones rechazadas y modo permisivo.
2. **Descargar**: con *Publicar la configuración*, DVelázquez deja la configuración en uso en `dvelazquez-config.tgz`. El archivo se pone al día al activar el servidor, al pulsar **Guardar Config** y con **Publicar ahora**.
3. **Subir**: con *Permitir subir*, solo se acepta el archivo `dvelazquez-subida.tgz` (cualquier otro nombre se rechaza). Al recibirlo:
   - **Esperar** (por defecto): aparece en **Archivos** con **Comprobar**, **Aplicar ahora** (para y arranca el router con esa configuración) y **Cargar al reiniciar** (pasa a ser la configuración guardada).
   - **Aplicarlo solo**: en cuanto acaba la subida, DVelázquez lo comprueba y, si es válido, lo aplica.

La página da las órdenes exactas, con botón para copiarlas, por ejemplo:

```bash
tftp -m binary 10.0.1.1 -c get dvelazquez-config.tgz                     # Linux (tftp-hpa)
curl -o dvelazquez-config.tgz tftp://10.0.1.1/dvelazquez-config.tgz          # Linux / Windows
tftp -i 10.0.1.1 GET dvelazquez-config.tgz                               # Windows
curl -T dvelazquez-config.tgz tftp://10.0.1.1/dvelazquez-subida.tgz          # subir
```

El archivo es un `.tgz` con la base de datos y los `.conf`. TFTP no tiene contraseña, así que DVelázquez **comprueba todo el paquete antes de cargarlo**:

- solo los archivos conocidos, sin carpetas ni enlaces;
- base de datos íntegra, solo con las tablas de DVelázquez y sin disparadores ni vistas, y cada valor validado;
- `.conf` con solo las claves conocidas y valores válidos (`wan.conf` se lee con `source`: una línea con órdenes se rechaza).

El resultado de la última importación sale en la página y en el DEBUG-LOG.

Por consola: `gestio tftp mostrar | guardar clave=valor... | activar | desactivar | estat | exportar | importar comprovar|ara|guardada`, y `config exportar <archivo.tgz>` / `config importar <comprovar|ara|guardada> <archivo.tgz>`.

#### Copia de un switch TP-Link Omada (SG2210MP)

En **Gestión → TFTP → Copia de un switch** el router baja la configuración de un switch TP-Link Omada (probado contra el CLI del SG2210MP) y la guarda para descargarla a tu equipo:

1. Escribe la **IP del switch**, su **usuario** y su **contraseña**, y elige **SSH** (o Telnet). En **Opciones avanzadas**: otro puerto y la contraseña de `enable`, si el switch la pide.
2. Pulsa **Copiar y guardar la configuración**. El router entra en el switch y ejecuta `enable` y `copy startup-config tftp ip-address <router> filename <archivo>`; con la casilla **Guardar en el switch los cambios sin guardar** hace antes `copy running-config startup-config`.
3. La copia sale en **Copias guardadas en el router**, con **Descargar** (a tu equipo) y **Borrar**. Se guardan las 30 últimas en `/var/lib/dvelazquez/tftp/switch` (solo root).

Lo que hace falta:
- El switch debe estar en una **VLAN de la LAN** del router (lo normal: la VLAN Admin), con SSH o Telnet activado y un usuario administrador.
- **No hace falta activar el servidor TFTP**: para cada copia se abre un TFTP aparte en la IP del router en esa VLAN, que **solo acepta ese switch y ese archivo** (con un nombre al azar), y se cierra al acabar. Si el servidor TFTP está encendido en la misma IP, se para mientras dura la copia y vuelve a arrancar.

Seguridad:
- La **contraseña no se guarda**: se usa solo para esa copia y en el DEBUG-LOG sale como `***`. El router recuerda la IP, el usuario y el método para la próxima vez.
- La configuración del switch tampoco sale en el DEBUG-LOG.
- El router no comprueba la huella SSH del switch (como en un primer `ssh`): hazlo desde una red de gestión de confianza. Telnet va sin cifrar: mejor SSH.

Para volver a cargar una copia en el switch: en su web, **System Tools → Backup & Restore**. Por consola: `gestio tftp switch mostrar | copies | baixar ip=<ip> usuari=<u> clau=<contraseña %XX> [enable=<%XX>] [metode=ssh|telnet] [port=<n>] [desa=0|1] | veure <copia> | esborrar <copia>`.

### Paso 8c-bis — Gestión → VPN (opcional): entrar a la red desde Internet

**GESTIÓN → VPN** monta un servidor **WireGuard** en el router. Cada equipo que se conecta (móvil, portátil, otra sede) es un **cliente** con sus claves y su IP en la red de la VPN (`10.8.0.0/24` por defecto; el router es la `.1`).

1. **Configuración → Dirección pública**: la IP pública de tu conexión (botón **Detectar IP pública**) o, mejor, un nombre **DDNS** (DuckDNS, No-IP...) si tu IP cambia. Puerto UDP `51820` por defecto.
2. **Activar VPN**.
3. **Añadir cliente**:
   - **Quién crea las claves**: el router (te da el archivo `.conf` y un **código QR** para la app del móvil) o el propio cliente (pegas su clave pública; la privada no sale nunca de él).
   - **Clave precompartida** (recomendada).
   - **A dónde puede entrar**: el propio router (panel web), cada VLAN por separado e Internet a través del router. El cortafuegos de la VPN descarta todo lo demás.
   - **Túnel completo** (todo el tráfico por la VPN, para wifis públicas) o **dividido** (solo las redes de casa).
   - Keepalive, IP fija o automática y redes detrás del cliente (VPN sede a sede).
4. En el cliente: app **WireGuard** → escanear el QR o importar el `.conf`.

La sección **Qué hace falta** revisa el router (WireGuard instalado, módulo del núcleo, red que no pise ninguna VLAN, ENRUTAR en marcha...) y dice **lo que hay que hacer fuera de DVelázquez** según tu instalación:

- Si la WAN tiene una **IP privada** (DVelázquez detrás del router del operador): la regla exacta de **redirección de puertos** a crear en el router del operador (UDP 51820 → IP de la WAN de DVelázquez) y fijar esa IP con una reserva DHCP.
- Si la WAN tiene una IP de **CG-NAT** (`100.64.0.0/10`): con esa conexión no se puede recibir conexiones; hay que pedir al operador una IP pública.
- Si la dirección pública es una IP: usar un **DDNS** si cambia.
- Otros cortafuegos entre Internet y el router y la app en cada cliente.

Detalles:

- Interfaz `wg0` y tabla nftables propia **`inet dvelazquez_vpn`**: cada cliente solo llega a lo que tiene permitido; la LAN solo contesta (no abre conexiones hacia la VPN, salvo que lo permitas); se ajusta el MSS para evitar páginas colgadas.
- Los cambios de clientes se aplican **sin cortar** a los demás. La VPN arranca y se para con la LAN.
- `scripts/gestio/vpn.conf` (opciones y clientes, sin claves privadas) entra en **Guardar Config** y en el paquete del TFTP. Las **claves privadas** están en `/etc/dvelazquez/wireguard` (solo root): no salen en el paquete ni en el DEBUG-LOG (la orden que da el archivo o el QR de un cliente se registra, su respuesta no).
- Si la red de la VPN pisa una VLAN, el **Diagnóstico** del Panel lo dice.

En el **Panel General**, la tarjeta **VPN** (después de la del Firewall) dice si está activa, en qué puerto escucha y cuántos clientes hay activos y conectados.

Por consola: `gestio vpn mostrar | guardar clave=valor... | activar | desactivar | estat | clients | requisits | ippublica | claus` y `gestio vpn client afegir|modificar nom=... | esborrar|activar|desactivar|claus|oblida|config|qr <nombre> | clau <nombre> <clave_pública>`.

### Paso 8c-ter — Gestión → DNS dinámico (opcional): un nombre fijo para el router

El operador puede cambiar la IP pública del router. Con DNS dinámico tienes un nombre (p. ej. `mirouter.duckdns.org`) que el router mantiene apuntando siempre a su IP: útil como **Dirección pública** de la VPN.

**Proveedor recomendado: DuckDNS.** Es gratis, no caduca y no hay que confirmar nada (el plan gratuito de No-IP obliga a confirmar el nombre cada 30 días), da hasta 5 subdominios `.duckdns.org` y solo pide un token. También vale cualquier proveedor con el protocolo **dyndns2**: Dynu (`api.dynu.com`, gratis), deSEC (`update.dedyn.io`) o No-IP (`dynupdate.no-ip.com`).

1. Entra en [duckdns.org](https://www.duckdns.org) (con GitHub, Google, Reddit o X), crea un subdominio y copia el **token**.
2. En **GESTIÓN → DNS dinámico → Configuración**: escribe el subdominio y el token y pulsa **Guardar**.
3. Pulsa **Activar**. El estado dice la IP publicada, qué contesta ahora el DNS y la última actualización.

Cómo funciona:
- Va con la **WAN**: al iniciarla arranca un temporizador (`dvelazquez-ddns.timer`) que cada pocos minutos (5 por defecto) mira la IP pública y **solo avisa al proveedor si ha cambiado** (y una vez al día). Al parar la WAN se para.
- **IP que se publica**: «la que vea el proveedor» (recomendado; funciona aunque el router esté detrás del router del operador) o «la de la interfaz WAN». Si la WAN tiene IP privada o CGNAT, la página lo avisa: hay que abrir puertos en el router del operador o pedir una IP pública.
- La configuración (`ddns.conf`) va en **Guardar Config** y en el paquete del TFTP. El **token** se guarda aparte en `/etc/dvelazquez/ddns/token` (solo root): no sale en el paquete, ni en la página, ni en el DEBUG-LOG (`token=***`), y a `curl` se le pasa por la entrada estándar (no se ve en la lista de procesos).
- Sale en **INICIO → Servicios** (Activo / Inactivo / Error si la última actualización falló).

Por consola: `gestio ddns mostrar | guardar clave=valor... (token=<%XX>) | activar | desactivar | actualitzar | estat | registre`.

### Paso 8c-quater — Gestión → DNS local (opcional): nombres locales y bloqueo de publicidad y malware

Con el **DNS local** el router es el servidor DNS de la LAN, como un Pi-hole, pfBlockerNG o el *adblock* de OpenWrt:

- **Nombres locales**: el router (`router.lan`), las **reservas DHCP** con nombre y los equipos que piden IP por DHCP diciendo su nombre (p. ej. `plc1.lan`). El dominio (`lan`) se cambia en la configuración y nunca se pregunta a Internet por él.
- **Reenvía** lo demás a los servidores DNS de Internet que elijas (`1.1.1.1,9.9.9.9` por defecto) y guarda las respuestas en caché.
- **Bloquea** los dominios de listas que se descargan solas (publicidad, rastreadores, malware) y los que añadas a mano; lo bloqueado contesta `0.0.0.0` (o *no existe*, si lo prefieres). Una lista de **permitidos** gana a las listas.
- **Por VLAN** se elige: *DNS del router con bloqueo* (por defecto), *DNS del router sin bloqueo* o *no usa el DNS del router*.
- **Estadísticas**: consultas, bloqueadas, dominios más bloqueados (con botón **Permitir**) y equipos que más preguntan.

1. **GESTIÓN → DNS local → Activar DNS local**. A partir de ese momento el DHCP da a cada VLAN que lo usa la IP del router en esa VLAN como DNS (y el dominio local). Los equipos con IP fija: pon como DNS la puerta de enlace de su VLAN.
2. En **Listas de bloqueo** marca las que quieras y pulsa **Guardar listas** y **Actualizar ahora** (si no, se bajan solas a los pocos minutos y después una vez al día):

| Lista | Qué bloquea | URL |
|---|---|---|
| **OISD small** (por defecto) | Publicidad y rastreadores sin romper webs | `https://small.oisd.nl/domainswild2` |
| OISD big | Además malware y phishing | `https://big.oisd.nl/domainswild2` |
| StevenBlack unified | Publicidad y malware (archivo hosts) | `https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts` |
| HaGeZi Multi LIGHT | Protección básica | `https://raw.githubusercontent.com/hagezi/dns-blocklists/main/wildcard/light-onlydomains.txt` |
| URLhaus (malware-filter) | Webs que reparten malware | `https://malware-filter.gitlab.io/malware-filter/urlhaus-filter-hosts.txt` |

   Puedes añadir hasta 5 listas propias (solo **HTTPS**) en formato hosts (`0.0.0.0 dominio`), un dominio por línea, `*.dominio` o `||dominio^`.
3. En **VLANs** elige qué hace cada una y, si quieres, en **Permitidos y bloqueados** añade dominios a mano.

Cómo funciona:
- Es un `dnsmasq` aparte del DHCP (que sigue sin DNS): funciona aunque ninguna VLAN tenga DHCP, y un problema con las listas no afecta al DHCP. dnsmasq no sabe filtrar por equipo, así que las VLANs **con** bloqueo las atiende `dvelazquez-dns` y las **sin** bloqueo `dvelazquez-dns-sensefiltre`, cada uno **solo en las IPs del router de sus VLANs**: nunca en la WAN ni en `0.0.0.0:53` (donde está el `systemd-resolved` de Ubuntu).
- Un cortafuegos propio (tabla nftables `inet dvelazquez_dns`) deja preguntar a cada IP del router **solo desde su VLAN** (nunca desde la WAN ni desde otra VLAN, para que no se salte el bloqueo) y limita a 300 consultas por segundo cada equipo. Funciona aunque el firewall de DVelázquez esté desactivado.
- Las listas las baja `curl` por HTTPS el temporizador `dvelazquez-dns-llistes` (una vez al día). Una lista de Internet **no es de fiar** (acaba dentro de la configuración de dnsmasq): cada línea se comprueba con una expresión estricta de dominio y lo demás se descarta (y se cuenta). Como mucho 40 MB y 1,5 millones de dominios por lista y 2 millones en total. El cambio es atómico y se comprueba con `dnsmasq --test`; si una descarga falla, **se sigue usando la anterior**.
- Los nombres locales se ponen al día solos cada vez que un equipo pide o deja su IP (el DHCP avisa al DNS).
- Las consultas, para las estadísticas, se apuntan en `/var/log/dvelazquez/dns` (solo root). El registro se recorta cada 2 minutos (como mucho unos 8 MB): las estadísticas son de lo que cabe. Se puede desactivar (**No apuntar consultas**) o vaciar.
- Arranca y se para con la LAN. `dns.conf` (opciones, listas, VLANs, permitidos y bloqueados) va en **Guardar Config** y en el paquete del TFTP, validado línea a línea al importar. Las listas descargadas están en `/var/lib/dvelazquez/dns`.
- Sale en **INICIO → Servicios**: *DNS local* y *DNS local: listas de bloqueo* (Error si la última descarga falló).

Por consola: `gestio dns mostrar | guardar clave=valor... | activar | desactivar | aplicar | estat | vlans | llistes | llistes actualitzar [auto|fons] | url afegir|esborrar <url> | permetre|bloquejar|treure <dominio> | estadistiques [n] | registre esborrar | noms`. Claves de `guardar`: `servidors`, `domini`, `bloqueig` (0/1), `resposta` (nul/nxdomain), `llistes` (ids separados por comas), `registre` (0/1) y `vlans` (excepciones `interfaz:modo`, modo `bloqueig`, `dns` o `no`, p. ej. `vlans=br0.2:dns,br0.6:no`).

### Paso 8c-quinquies — Gestión → Alertas por Telegram (opcional): avisos en el móvil

El router te manda un mensaje de **Telegram** cuando pasa algo importante: un **equipo nuevo** en la red (o uno aprobado que aparece en otra VLAN), un objetivo de la **vigilancia** caído, degradado o recuperado, **sin Internet** y cuando vuelve, un **servicio** de INICIO → Servicios que pasa a Error, el **DNS dinámico** que falla, las **listas** del DNS local que no se pueden bajar, una **IP bloqueada** por el firewall, un **paquete de configuración rechazado** o una **configuración cargada por TFTP**, módulos iniciados o detenidos y el **arranque** del router.

1. **Crear el bot**: en Telegram abre **@BotFather**, escribe `/newbot`, elige un nombre y un usuario acabado en `bot` (p. ej. `mirouter_bot`). Te da un **token** como `123456789:AAH...`.
2. En **GESTIÓN → Alertas → Bot y destinatarios** pega el token y pulsa **Guardar token** (y **Comprobar el bot**: tiene que salir su `@usuario`).
3. Abre tu bot en Telegram (`t.me/<usuario>`) y pulsa **Iniciar**: un bot no puede escribir a quien no le ha escrito antes. Para un grupo: añade el bot al grupo y escribe `/start`.
4. Pulsa **Buscar mi chat_id**: salen los chats que han escrito al bot; pulsa **Añadir** en el tuyo (hasta 5 destinatarios, cada uno con su etiqueta; los grupos tienen el chat_id negativo). También se puede escribir a mano.
5. **Enviar mensaje de prueba** y **Activar alertas**.

Opciones (todo en la misma página):
- **Qué avisa**: una fila por tipo de aviso con *avisar sí/no*, el **nivel** (info, aviso, crítico) y los minutos **sin repetir** (el mismo aviso del mismo equipo, objetivo o IP no se repite en ese rato; 10 min por defecto). Módulos iniciados/detenidos y «otros» vienen apagados. El **nombre del router** sale en cada mensaje («DVelázquez» y el nombre del PC por defecto); el formato (hora, nombre, emoji) se elige en *Formato de los mensajes*.
- **Cuándo**: **juntar avisos** que llegan seguidos en un solo mensaje (30 s), **máximo por hora** (20; por encima se juntan en un resumen), info **sin sonido**, **horas de silencio** (de 23:00 a 07:00, por días) con tres modos: *sin sonido*, *guardar para el final* o *solo los críticos* (el resto sale al acabar), y **resumen diario** (apagado; a las 08:00: eventos por tipo, % del tiempo con Internet, equipos, servicios con error).
- **Sin conexión**: si no se puede llegar a Telegram (p. ej. se ha caído Internet) los mensajes esperan en una **cola** (como mucho 24 h y 200 mensajes) y al volver salen **juntos**, con su hora y cuánto ha durado el corte.
- **Historial** de los últimos 50 envíos con el resultado: `401 Unauthorized` (token mal), `400 chat not found` (chat_id mal o no ha pulsado Iniciar), `429` (Telegram pide esperar: se espera lo que dice).

Cómo funciona:
- Los demás módulos apuntan lo que pasa en el **registro común de eventos** (`/var/lib/dvelazquez/esdeveniments`); el temporizador `dvelazquez-alertes.timer` (cada 30 s, de 10 a 300) lee lo nuevo desde donde lo dejó, decide qué se avisa y lo manda. Además mira los cambios de estado de **INICIO → Servicios** (sin avisar de la primera foto), si hay Internet (según la **vigilancia**) y las IPs que bloquea el firewall.
- Arranca con el router (`config arrencar`), al importar una configuración y al aplicar la de fábrica, aunque no haya módulos en marcha.
- El **token** se guarda aparte en `/etc/dvelazquez/alertes/token` (solo root): no sale en la página, ni en el DEBUG-LOG (`token=***`), ni en el paquete de configuración. La URL de Telegram lleva el token, así que a `curl` se le pasa por la entrada estándar (no se ve en la lista de procesos). El texto de los mensajes se escapa (HTML de Telegram).
- `alertes.conf` (opciones, avisos y destinatarios) va en **Guardar Config** y en el paquete del TFTP, validado línea a línea al importar; los datos (cola, historial) están en `/var/lib/dvelazquez/alertes`. La configuración de fábrica las desactiva y borra token, cola e historial.
- Sale en **INICIO → Servicios** (Error si Telegram rechaza los mensajes, 401/400, o si la cola crece con Internet).

Por consola: `gestio alertes mostrar | guardar clave=valor... | token <%XX>|esborrar | destinatari afegir <chat_id> <etiqueta%XX> | destinatari esborrar <chat_id> | comprovar | buscar | provar | diari | activar | desactivar | estat | historial [n] | cua buidar | processar | esdeveniment <origen> <nivel> <texto%XX>`. Claves de `guardar`: `nom` (%XX), `repeticio`, `silenci_actiu`, `silenci_inici`, `silenci_fi`, `silenci_dies` (1 = lunes ... 7), `silenci_mode` (`silenci`, `guardar`, `critics`), `limit_hora`, `agrupa`, `info_silenci`, `cua_actiu`, `cua_hores`, `cua_max`, `resum_actiu`, `resum_hora`, `format_hora`, `format_nom`, `format_emoji`, `interval` y `ev_<tipo>=0|1,info|avis|critic,minutos` (p. ej. `ev_equip_nou=1,critic,30`).

### Paso 8d — Firewall

La pestaña **FIREWALL** (entre LAN y GESTIÓN) muestra el cortafuegos del router, que funciona con **nftables**:

- **Motor**: versión de nftables, si la tabla propia `inet dvelazquez` está cargada, si iptables va sobre nftables (`iptables-nft`, lo normal en Ubuntu 24.04), conexiones seguidas (conntrack) y reenvío IPv4.
- **Tablas cargadas**: cada tabla con sus cadenas y reglas y quién la gestiona (la NAT de **Enrutar** y la del **TFTP** las pone iptables; la de la **VPN**, `inet dvelazquez_vpn`, DVelázquez).
- **Reglas activas**: lo que hay cargado en el kernel (`nft list ruleset`), entero o tabla a tabla.

Arriba del todo está el **estado del firewall** con su botón **Activar / Desactivar**. Desactivado, el router deja pasar todo, como un Linux sin cortafuegos: no se aplican las listas ni el bloqueo automático y no se apunta quién se conecta (las listas se guardan y vuelven al activarlo). Solo afecta al firewall de DVelázquez: la NAT de Enrutar y los cortafuegos de la VPN y del TFTP siguen. El estado se guarda con Guardar Config y se ve también en el **Panel General**, en la tarjeta **Firewall** junto a la de LAN. El resto de la página solo consulta. Desde el CLI: `firewall estat`, `firewall activar | desactivar`, `firewall taules`, `firewall regles [familia tabla]`.

**Firewall → Conexiones** (en el menú de la izquierda) enseña quién está haciendo peticiones y deja bloquearlo:

- **Mapa de conexiones**: el router en el centro, una zona por interfaz (Internet, cada VLAN, la VPN) y alrededor las IPs que han abierto conexiones en la última hora. El tamaño del punto y el grosor de su línea dicen cuántos intentos ha hecho; las bloqueadas salen en rojo con una ✕. Se filtra por origen (Internet / LAN / VPN), por ventana (5 min, 15 min, 1 h) y por cuántas mostrar, y puede actualizarse sola cada 10 s. Al pasar el ratón por una IP se ven sus datos y puertos; con un clic se bloquea (1 h, 1 día, siempre) o se marca de confianza. Al lado, los **puertos más pedidos**.
- **IPs que hacen peticiones**: la misma información en una tabla que se puede buscar y ordenar, con el nombre del equipo si es de la LAN (DHCP) o de la VPN, intentos al router y a través de él, puertos y estado. Se pueden marcar varias y bloquearlas a la vez.
- **Listas de direcciones** (como las *address lists* de otros routers): IPs o redes (CIDR, hasta /8) en **Bloqueo** o en **Confianza**, permanentes o temporales (10 min a 30 días), con comentario, contador de paquetes descartados, activar / desactivar y «hacer permanente». Un bloqueo puede cortar solo lo que **viene de** la dirección o **los dos sentidos** (tampoco la red ni el router pueden conectarse a ella). **Confianza** gana siempre.
- **Bloqueo automático**: si una IP de Internet abre más de *N* conexiones nuevas por minuto (escaneos, fuerza bruta), se bloquea sola durante el tiempo elegido. Viene desactivado.

Las permanentes van en `firewall.conf` (Guardar Config y paquete del TFTP, validado al importar); las temporales y automáticas duran hasta que caducan o hasta reiniciar. No deja bloquear una IP del propio router, la puerta de enlace de la WAN ni la IP desde la que usas el panel. Todo va en la tabla `inet dvelazquez` (solo IPv4), que se carga al encender el router.

Por consola: `firewall aplicar | vistes | oblidar | llistes`, `firewall llista afegir adreca=... [llista=bloqueig|confianca] [abast=entrada|tot] [durada=s] [comentari=...]`, `firewall llista modificar|esborrar|actiu|permanent <dirección> ...` y `firewall auto mostrar | guardar actiu= limit= temps=`.

### Paso 8e — Monitor → Equipos de la red: inventario y equipos nuevos

La pestaña **MONITOR → Equipos** lista todos los equipos que se han visto en la LAN: estado (**en línea** / desconectado), MAC y **fabricante**, IP, **VLAN**, **puerto** del bridge, nombre (el que da al pedir IP por DHCP, o el de su reserva), cuándo se vio por **primera** y por **última** vez, una **etiqueta** que escribes tú (p. ej. «PLC línea 1») y si está **aprobado** (es un equipo conocido).

Cuando aparece una MAC que no estaba en el inventario, el equipo sale como **nuevo**: contador rojo arriba, tarjeta **Equipos nuevos** con los botones **Aprobar**, **Aprobar todos** y **Olvidar**, y un **aviso** en el registro común de eventos (`/var/lib/dvelazquez/esdeveniments`, una línea `fecha|equips|avis|texto`) del que leerán las alertas (Telegram...). En una red industrial (VLAN SCADA) un equipo desconocido es un incidente de seguridad. También avisa si un equipo **aprobado** aparece en **otra VLAN**.

Cómo funciona:
- Va con la **LAN**: al iniciarla arranca un temporizador (`dvelazquez-equips.timer`) que recoge cada minuto; al pararla se para. **Recoger ahora** lo hace al momento.
- Solo **lee** lo que el router ya sabe, sin enviar nada a la red: la tabla MAC del bridge (MAC → puerto y VLAN), la tabla ARP de las interfaces bridge (MAC → IP) y las concesiones y reservas del DHCP (nombre). **En línea** = visto en los últimos 2-3 minutos (el bridge olvida una MAC a los 300 s sin tráfico; se cambia en LAN → Bridge).
- El fabricante sale de la lista del IEEE si está instalada (`sudo apt install ieee-data`); si no, de una tabla reducida (Siemens, Schneider, Rockwell, Phoenix Contact, WAGO, Moxa, Hikvision, Dahua, TP-Link, Ubiquiti, Raspberry Pi...). Las MAC **locales o aleatorias** (móviles con «MAC privada», máquinas virtuales) se marcan como tales.
- En la primera recogida (inventario vacío) todos los equipos salen como nuevos con **un solo** evento informativo: revísalos y pulsa **Aprobar todos**.
- **Olvidar** borra el equipo del inventario: si sigue conectado vuelve a salir como nuevo (y vuelve a avisar).
- El inventario (aprobados y etiquetas incluidos) está en su propia base de datos `/var/lib/dvelazquez/equips/equips.db`: se conserva al reiniciar sin tener que pulsar Guardar Config, **no** va en el paquete del TFTP y se borra con la **configuración de fábrica** y al desinstalar.
- Sale en **INICIO → Servicios** (grupo Monitor).

Por consola: `monitor equips mostrar [nous] | recollir | aprovar <mac|tots> | oblidar <mac> | etiqueta <mac> [<texto %XX>] | estat | aplicar | aturar`.
### Paso 8f — Monitor → Tráfico por equipo y por VLAN

La pestaña **MONITOR** (antes de DEBUG-LOG) enseña **quién está usando la conexión**, como el *Torch* de MikroTik o el *Traffic Graph* de pfSense. No hay que configurar nada: arranca sola con **Enrutar**.

- **Ahora**: velocidad de Internet (bajada y subida), cuántos equipos están usando la red, cada VLAN con dos barras (bajada / subida) y los equipos que más usan en este momento, con su nombre si lo sabe el DHCP. Se actualiza cada 5 s (**En vivo**; se para con la pestaña escondida).
- **Internet y VLANs** (periodo: última hora, 24 horas o 7 días): una gráfica de Internet (bajada y subida) y dos de las VLANs (lo que va hacia cada VLAN y lo que sale de ella). Al pasar el ratón (o con el teclado: flechas) se ven todos los valores de esa hora; **Ver los datos en una tabla** da lo mismo sin gráfica. Las horas en las que no se recogió nada salen como un hueco, no como cero.
- **Equipos que más usan**: los 10 que más han movido en el periodo, con VLAN, total bajado y subido y una mini gráfica; con un clic se abre la gráfica de ese equipo.
- **Estado y datos**: última recogida, desde cuándo hay datos, tamaño de la base de datos, **Activar / Desactivar**, **Recoger ahora** y **Borrar los datos guardados**.

Velocidades en bits por segundo (kbit/s, Mbit/s) y totales en bytes (MB, GB). Bajada = lo que recibe el equipo o la VLAN; subida = lo que envía. El tráfico entre dos VLANs cuenta como subida de una y bajada de la otra; el que va al propio router (la web, el DNS) no cuenta.

Cómo funciona:
- Cuenta con **nftables** en una tabla propia, `inet dvelazquez_trafic`, que no toca la del firewall (`inet dvelazquez`) ni la NAT de iptables: una cadena en el gancho *forward* (prioridad 50, después del firewall: solo cuenta lo que de verdad pasa) apunta cada paquete en conjuntos dinámicos con contador por interfaz (VLANs y WAN) y por IP de la LAN (interfaces `br*` y la de la VPN). Las IPs aún son las de la LAN: la NAT se hace después.
- Un temporizador (`dvelazquez-trafic.timer`) lee los contadores **cada 60 s** y guarda la diferencia en SQLite (`/var/lib/dvelazquez/trafic/trafic.db`): puntos de **1 minuto durante 24 h** y de **15 minutos durante 7 días** (lo más antiguo se borra solo; unos pocos MB). Si los contadores vuelven a cero (al reiniciar Enrutar) lo detecta y no salen picos falsos.
- **Iniciar Enrutar** lo arranca y **detenerlo** lo para (hace una última recogida y borra la tabla; los datos guardados se quedan). Desactivarlo se apunta en `/var/lib/dvelazquez/trafic/desactivat`: no es configuración del router (no va en Guardar Config ni en el paquete del TFTP).
- Sale en **INICIO → Servicios** (grupo Monitor).

Por consola: `monitor trafic estat | activar | desactivar | recollir | ara | serie <total|interfaz|VID|IP> <1h|24h|7d> | top <n> <1h|24h|7d> | buidar`.
### Paso 8g — Monitor → Vigilancia (opcional): ¿hay Internet? ¿responden los equipos?

Como Netwatch de MikroTik o dpinger de pfSense: el router hace **ping** cada poco tiempo (30 s por defecto) a cada objetivo y apunta si responde, con qué **latencia** (RTT medio) y cuántos paquetes se **pierden**. En la pestaña **MONITOR → Vigilancia**:

- **Objetivos**: la **puerta de enlace de la WAN** (la del operador; se averigua sola en cada ronda), hosts de **Internet** (de fábrica `1.1.1.1` y `8.8.8.8`: si responde alguno, **hay Internet**) y los **equipos** importantes que añadas con nombre e IP (un PLC, una cámara, un servidor...). Hasta 20.
- **Una tarjeta por objetivo** con su estado (**Activo**, **Caído**, **Degradado**, **En pausa**, siempre con icono y texto), la latencia y la pérdida de la última ronda, desde cuándo está así, y la **gráfica** de las últimas 24 h o 7 días (latencia arriba, pérdida abajo, con los umbrales). Al pasar el ratón (o con las flechas del teclado) se ven los valores; **Ver como tabla** da los mismos datos por horas o por días.
- **Histéresis**, para no avisar por un paquete perdido: un objetivo cae tras **3 rondas** seguidas sin ninguna respuesta y vuelve tras **2 rondas** buenas; está **degradado** cuando pierde ≥ 20 % de los paquetes o tarda ≥ 150 ms durante 3 rondas. Todo se cambia en **Configuración** (intervalo, pings por ronda, rondas y umbrales).
- **Historial de caídas**: cada caída o degradación con su objetivo, cuándo empieza, cuándo acaba y cuánto ha durado.
- Cada cambio de estado se apunta también en el **registro común de eventos** del router (`/var/lib/dvelazquez/esdeveniments`, una línea `fecha|vigila|nivel|texto`: `error` = caído, `avis` = degradado, `info` = recuperado, con la duración de la caída), del que leerán las alertas (Telegram...).

Cómo funciona:
- Viene **desactivada**: pulsa **Activar vigilancia**. Se puede hacer una ronda en cualquier momento con **Comprobar ahora**.
- Va **siempre que esté activada**, con o sin WAN: los equipos de la LAN se vigilan aunque no haya Internet. Lo que sale por la WAN (la puerta de enlace, Internet y los equipos que están detrás de la WAN) queda **En pausa** mientras la WAN está detenida a propósito, para no llenar el historial de caídas falsas. Un temporizador (`dvelazquez-vigila.timer`) hace las rondas; al encender el router arranca solo si estaba activada.
- Cada ronda tarda 1-2 s (los pings van en paralelo, sin programas extra). Los datos están en `/var/lib/dvelazquez/vigila/vigila.db` (SQLite): cada ronda durante 24 h y un resumen cada 5 min durante 7 días.
- La configuración (`vigila.conf`) va en **Guardar Config** y en el paquete del TFTP (se valida al importar; nunca se ejecuta).
- Sale en **INICIO → Servicios** (Activo / Inactivo / **Error** si hay algún objetivo caído, diciendo cuál) y en el **Panel General**, en la tarjeta de la WAN (**¿Hay Internet?**).

Por consola: `monitor vigila mostrar | guardar clave=valor... | afegir <nombre%XX> <ip|pe> [equip|internet] | esborrar <id> | activar | desactivar | comprovar | estat | resum | serie <id|tots> <24h|7d> | historial [N]`.

### Paso 9 — Conectar equipos

Si has activado el **DHCP** en la VLAN (paso 7c), conecta el equipo y ya recibe IP, puerta de enlace y DNS. Si no, configúralo con IP fija de su VLAN. Ejemplo en la VLAN Admin:

| | |
|---|---|
| IP | `10.0.1.10` / `255.255.255.0` |
| Puerta de enlace | `10.0.1.1` |
| DNS | `1.1.1.1` o `8.8.8.8` (con el **DNS local** activado: `10.0.1.1`, la puerta de enlace) |

Comprueba con `ping 10.0.1.1` (router) y `ping 8.8.8.8` (Internet).

---

## 4. Uso diario

| Qué | Cómo |
|---|---|
| Tras reiniciar el PC | Todo arranca solo con la configuración guardada (**Guardar Config**, paso 8b). Lo que no se guardó se pierde; si no se guardó nunca, arranca con la configuración de fábrica. |
| Parar el router | ENRUTAR → Detener, LAN → Detener, WAN → Detener (vuelve NetworkManager). |
| Línea de comandos | `bash /usr/local/DVelazquez/system/client_dvelazquez` → `wan estat`, `lan estat`, `help`… |
| Ver el log desde la consola | `sudo tail -f /var/log/dvelazquez/debug.log` |
| Actualizar | `cd DVelazquez && git pull && sudo bash install/install_dvz` (si lo clonaste antes con el nombre antiguo, la carpeta se llama `JSBach`). Se conservan la configuración en uso y la guardada (VLANs, puertos, WAN, bridge, DHCP) y los usuarios. Al actualizar desde una versión sin **Guardar Config**, la configuración actual queda guardada automáticamente. Si estaba instalado con el nombre anterior (**JSBach**, `/usr/local/JSBach`), el instalador lo migra: para el router, quita los servicios `jsbach_*` y el sitio web antiguo, pasa los datos a `/usr/local/DVelazquez`, `/etc/dvelazquez`, `/var/log/dvelazquez` y `/var/lib/dvelazquez` (configuración en uso y guardada, usuarios, certificado y registro de la instalación) y vuelve a arrancar el router como estaba. La web pasa a `https://<router>/dvelazquez/` (la raíz redirige sola). |

### Servicios: qué está en marcha y qué ha fallado

En **INICIO**, debajo de **Panel General**, está **Servicios**. El menú de la izquierda tiene un acceso por servicio con un punto de color (verde **activo**, gris **inactivo**, rojo **error**), y la página los enseña todos con su estado, el motivo, la unidad de systemd y desde cuándo, y un botón **Abrir** que lleva a su página. Arriba, el resumen (Activos / Inactivos / Con error: al pulsarlo filtra) y **Actualizar cada 15 s** para tenerlo vigilado.

| Grupo | Servicios |
|---|---|
| Panel General (mismo orden) | Internet (WAN), Enrutamiento, LAN, Firewall, VPN |
| Red | Cliente DHCP de la WAN (`dhcpcd`), Bloqueo automático del firewall, Servidor DHCP de la LAN (`dvelazquez-dhcp`), DNS local (`dvelazquez-dns`) y sus listas de bloqueo (`dvelazquez-dns-llistes.timer`) |
| Gestión interna | Servidor TFTP (`dvelazquez-tftp`), aplicación automática (`dvelazquez-tftp-auto.path`), TFTP de la copia de un switch (`dvelazquez-tftp-switch`), DNS dinámico (`dvelazquez-ddns.timer`), alertas por Telegram (`dvelazquez-alertes.timer`) |
| Monitor | Inventario de equipos (`dvelazquez-equips.timer`), tráfico por equipo y por VLAN (`dvelazquez-trafic.timer`), vigilancia (`dvelazquez-vigila.timer`) |
| Sistema | `dvelazquez_srv`, arranque al encender (`dvelazquez-arranque`), Apache, NetworkManager y el `tftpd-hpa` del sistema (estos dos deben estar parados mientras el router funciona) |

**Error** quiere decir que ha fallado o que debería estar en marcha y no lo está (por ejemplo, el TFTP activado con la LAN en marcha pero sin servidor, la WAN iniciada sin conexión, o NetworkManager en marcha con la WAN iniciada); el motivo sale debajo, con las últimas líneas del registro si es una unidad de systemd. **Inactivo** es que está parado porque no hace falta. Por consola: `config serveis` (`id|nombre|estado|detalle|unidad|desde|enlace|grupo`).


### Administrar desde otro equipo

Por defecto (`APACHE_IPS="*"`) la web responde por todas las interfaces: desde otro equipo escribe la **IP del router** en el navegador (p. ej. `10.0.1.1` desde la VLAN Admin, o la IP que tenga el PC en tu red) y llegarás al login. Por la **WAN** no: el escudo WAN la cierra desde Internet (ver la sección 8); desde fuera, entra por la VPN.

El certificado incluye `localhost`, el nombre del PC, `10.0.1.1` y las IPs que tenía el PC al instalar. Si la IP cambia, el navegador avisará de que el nombre no coincide: regenera el certificado con `sudo bash install/install_dvz -t`.

Para **limitar** desde dónde se puede administrar (recomendado en producción), pon en `install/install_variables.conf`
`APACHE_IPS="127.0.0.1 [::1] 10.0.1.1"` (el propio PC y la VLAN Admin) y ejecuta `sudo bash install/install_dvz -w`.
Con la web limitada al propio PC también puedes usar un túnel SSH: `ssh -L 8443:127.0.0.1:443 usuario@IP-DEL-ROUTER` y abre `https://localhost:8443`.

### Opciones del instalador

Están todas, con cuándo usar cada una, en [Todas las opciones de `install/install_dvz`](#todas-las-opciones-de-installinstall_dvz) (sección 1).

### Desinstalar DVelázquez

Borra todo el programa y deja el PC con la configuración por defecto de Ubuntu.

- **Desde la web** (solo el usuario `admin`): menú **☰ → Desinstalar DVelázquez**. La página muestra todo lo que se va a borrar. Pulsa **Desinstalar DVelázquez...**, escribe exactamente
  `Si estoy seguro de que deseo borrarlo` y pulsa el botón rojo **OK** (no se activa hasta que la frase coincide). La web pasa a una pantalla de "Desinstalando..." y deja de responder en unos segundos.
- **Desde la terminal**, con el instalador:

  ```bash
  cd DVelazquez
  git pull                              # el desinstalador más reciente
  sudo bash install/install_dvz -d      # o --uninstall
  ```

  Muestra qué hará y pide la misma frase. Con `-d -y` no pregunta. También `sudo bash install/uninstall_dvz`.
  **Sirve para versiones antiguas**: si instalaste una versión vieja (sin desinstalador), haz `git pull` y `install_dvz -d`; el desinstalador nuevo desinstala la versión instalada.

Qué hace:

1. Para el router: quita el NAT y los bridges (`br0`...), `ip_forward=0`, vuelve a activar el IPv6 y **NetworkManager**.
2. Para y borra el servicio `dvelazquez_srv`.
3. Quita la web de Apache, el certificado, la clave de sesión y los logs.
4. Borra `/usr/local/DVelazquez`, `/etc/dvelazquez` y `/var/log/dvelazquez`.
5. Desinstala **solo los paquetes que instaló DVelázquez** (normalmente `apache2`, `apache2-utils`, `socat`, `sqlite3`) y las dependencias que instaló con ellos y que ya no usa nada. Nunca hace un `apt autoremove` general ni quita paquetes que no instaló DVelázquez: antes de cada borrado lo simula, y si se llevaría otro programa, ese paquete se queda. Si Apache ya estaba antes en el PC, no lo desinstala: desactiva los módulos que activó DVelázquez y vuelve a activar la página por defecto.

El instalador apunta lo que cambia en `/etc/dvelazquez/instalacio.conf`. Si DVelázquez se instaló con una versión anterior a la 0.5.0 (sin ese registro), el desinstalador lo reconstruye del **historial de apt** (`/var/log/apt/history.log`): el instalador siempre ha usado `apt-get install -y <paquetes>`, y ahí consta exactamente qué paquetes y dependencias se instalaron. Si el historial ya no lo tiene, usa los valores por defecto de Ubuntu 24.04. El resultado queda en `/var/log/dvelazquez-desinstalacio.log`. La carpeta del `git clone` no se borra.

---

## 5. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `$'\r': command not found` al instalar | Ficheros con saltos de línia de Windows: `sed -i 's/\r$//' install/install_dvz install/install_variables.conf` y vuelve a instalar. |
| "La conexión no es privada" / `NET::ERR_CERT_AUTHORITY_INVALID` | Normal: el certificado es autofirmado. Configuración avanzada → Continuar. Ver paso 4. |
| Sale la página por defecto de Apache o un **404** | Reinstala la parte web: `sudo bash install/install_dvz -w` (desactiva el sitio por defecto `000-default` y activa `dvelazquez`). |
| El login vuelve a salir aunque la contraseña es correcta | La sesión caduca en 1 hora o se ha cambiado la contraseña: vuelve a entrar. Si sigue, revisa `sudo tail /var/log/apache2/error_dvelazquez.log`. |
| La web se queda en blanco o da error 500 | `systemctl status dvelazquez_srv apache2` y `sudo tail /var/log/apache2/error_dvelazquez.log` |
| No aparecen los puertos | Se muestran las tarjetas **cableadas** (también las de una VM: virtio, e1000, Hyper-V), no la Wi-Fi ni las interfaces virtuales (bridges, veth, docker). Si falta alguna, lístalas a mano en `/usr/local/DVelazquez/scripts/utils/variables.conf`: `INTERFICIES_FISIQUES="enp1s0 enp2s0 ..."` |
| En una VM los equipos de la LAN no llegan a `10.0.x.1` | El hipervisor descarta las tramas que no son para la MAC de la tarjeta: activa el **modo promiscuo** (VirtualBox) o la **suplantación de MAC** (Hyper-V) en las tarjetas LAN. Ver la sección 6. |
| He perdido la red al iniciar la WAN | Es normal (para NetworkManager). **WAN → Detener** lo devuelve. Revisa que el puerto WAN elegido sea el del cable de Internet. |
| WAN en DHCP pero "Inactivo" | El cable no llega a un router con DHCP, o el DNS no responde. Mira el detalle en **WAN → Estado**. |
| He olvidado la contraseña de admin | `sudo htpasswd -B /usr/local/DVelazquez/auth/dvelazquez.htpasswd admin` |

---

## 6. Probarlo en una máquina virtual

### Opción A — VM de Ubuntu 24.04 con varias tarjetas (lo más parecido al PC real)

**Router** (Ubuntu 24.04 Desktop, 2 CPU, 4 GB, 25 GB):

| Tarjeta | VirtualBox | Hyper-V | Función |
|---|---|---|---|
| 1 | NAT | *Default Switch* | **WAN** (Internet por DHCP) |
| 2 | Red interna `lan1` | Conmutador privado `lan1` | LAN puerto 2 |
| 3 | Red interna `lan2` | Conmutador privado `lan2` | LAN puerto 3 |
| 4 | Red interna `trunk` | Conmutador privado `trunk` | LAN puerto 4 (tagged) |

Imprescindible en las tarjetas **LAN** (2, 3, 4), o el bridge no recibirá el tráfico de los clientes:

- **VirtualBox**: Configuración → Red → Avanzadas → **Modo promiscuo: Permitir todo**. (La interfaz gráfica permite 4 tarjetas; hasta 8 con `VBoxManage modifyvm <vm> --nic5 intnet --intnet5 lan3 --nicpromisc5 allow-all`.)
- **Hyper-V** (PowerShell como administrador):
  ```powershell
  Get-VMNetworkAdapter -VMName Router | Where-Object SwitchName -ne "Default Switch" | Set-VMNetworkAdapter -MacAddressSpoofing On
  # Puerto trunk (VLANs tagged): en la tarjeta "trunk" del router y en la del cliente
  Get-VMNetworkAdapter -VMName Router, Cliente | Where-Object SwitchName -eq "trunk" | Set-VMNetworkAdapterVlan -Trunk -AllowedVlanIdList "1-4094" -NativeVlanId 0
  ```

**Clientes**: otra VM (o varias) conectada a `lan1`, `lan2`… con IP fija de la VLAN (paso 9). Para probar un trunk, en un cliente Linux en `trunk`:
`sudo ip link add link eth0 name eth0.10 type vlan id 10 && sudo ip addr add 10.0.10.30/24 dev eth0.10 && sudo ip link set eth0.10 up`.

**Pasos**: instala DVelázquez (sección 2) y sigue los pasos 4 a 9. Consejos:

- Trabaja desde la **consola de la VM**: al iniciar la WAN se para NetworkManager y una sesión SSH por la WAN se puede cortar.
- La tarjeta 1 es la WAN: en **WAN → Configuración** elige ese puerto (normalmente `enp0s3` en VirtualBox, `eth0` en Hyper-V).
- Si algo falla, mira la pestaña **DEBUG-LOG**.

### Opción B — Sin tarjetas extra: laboratorio virtual (WSL o una VM con una sola tarjeta)

`test/lab_wsl.sh` simula los 6 puertos con interfaces virtuales (veth) conectadas a 5 "PCs" y a un "ISP" con DHCP, cada uno en su propio namespace de red. No toca la red real de la máquina.

```bash
sudo bash install/install_dvz          # instalar
sudo bash test/lab_wsl.sh crear        # puertos wan0 + port1..port5
sudo bash test/proves.sh               # batería de pruebas (~180)
sudo bash test/lab_wsl.sh destruir     # borrar el laboratorio
```

> ⚠️ `proves.sh` **cambia la configuración** (crea la VLAN 10, reasigna puertos, inicia y para WAN/LAN/Enrutar).
> Solo se ejecuta si existe el laboratorio, y no hay que usar la web mientras corre.

> El laboratorio no sobrevive a un reinicio: vuelve a ejecutar `lab_wsl.sh crear`.
> Tras reinstalar (`install_dvz`) también hay que volver a crearlo.

---

## 7. Versiones

La versión instalada se ve en la barra superior de la web. Los cambios de cada versión están en [`CHANGELOG.md`](CHANGELOG.md) y cada una tiene su etiqueta git (`v0.1.0`, `v0.2.0`, …). El proyecto está en **beta** (`0.x.y`). Para instalar una versión concreta: `git checkout v0.3.0 && sudo bash install/install_dvz`.

## 8. Seguridad (léelo antes de conectarlo a Internet)

En la versión 0.25.0 se hizo una auditoría de seguridad completa (OWASP Top 10, revisión del código y pruebas de concepto); el informe está en `docs/` y las pruebas de concepto quedan como pruebas automáticas (sección 8z de `test/proves.sh`).

- **Cambia la contraseña `admin`** nada más instalar (paso 4). Para una instalación real, pon otra en `AUTH_CONTRASENYA` (`install/install_variables.conf`) antes de instalar.
- **Escudo WAN** (tabla nftables `inet dvelazquez_wan`, siempre cargada): desde Internet solo entran las respuestas a conexiones abiertas desde dentro, el DHCP del proveedor, el ping (limitado) y el puerto de la VPN si está activada. **La web no se puede abrir desde Internet**; para administrar desde fuera usa la VPN. Si de verdad hace falta, `wan escut web 1` la abre (y entonces activa el bloqueo automático del firewall). Internet tampoco puede abrir conexiones hacia la LAN, y la WAN tiene antispoofing (`rp_filter=1`).
- **Servicio de órdenes** (`dvelazquez_srv`, root): ya no escucha en ningún puerto TCP. Usa el socket Unix `/run/dvelazquez-srv/ordres.sock` (`root:www-data`, 0660): solo root y la web pueden darle órdenes. Cada orden se valida antes de ejecutarla (una línea, tamaño máximo, sin comodines y solo caracteres permitidos: el texto libre llega siempre codificado `%XX`).
- Los ficheros de configuración (`wan.conf`, ...) **nunca se ejecutan** (`source`): se leen línea a línea y se valida cada valor.
- **Login**: formulario de Apache (`mod_auth_form`), sesión en una galleta **cifrada** `HttpOnly`, `Secure`, `SameSite=Strict` que caduca en 1 hora. **fail2ban** bloquea 15 minutos la IP que falla 5 veces en 10 minutos (`/etc/fail2ban/jail.d/dvelazquez.conf`). El formulario solo se acepta desde la propia web (sin login CSRF ni redirecciones a otros sitios).
- **Cuentas**: la cuenta `admin` es la única que puede gestionar usuarios, volver a fábrica, desinstalar, ver el DEBUG-LOG y bajar la configuración de los clientes VPN o las copias de los switches (llevan secretos). Volver a fábrica y desinstalar piden otra vez la contraseña de `admin`. Las demás cuentas pueden configurar el router.
- **HTTPS** (TLS 1.2 y 1.3, solo cifrados AEAD con secreto perfecto) con certificado autofirmado; el puerto 80 solo redirige. Cabeceras: `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-*`; Apache no dice su versión (`ServerTokens Prod`), sin `TRACE` y solo `GET`/`POST`/`HEAD`. No se usa HSTS a propósito: con un certificado autofirmado el navegador ya no dejaría entrar. Si instalas un certificado de una CA interna, añade `Strict-Transport-Security`.
- **Protección CSRF**: todo lo que cambia algo comprueba que la petición venga de la propia web (Origin/Referer), también las acciones por enlace (iniciar / detener).
- **TFTP**: un paquete de configuración subido solo se aplica solo si está **firmado por este router** (HMAC-SHA256 con una clave que nunca sale de él, `/etc/dvelazquez/config-firma.key`); los demás se cargan desde la web, que avisa si no es de este router. Las subidas tienen un tamaño máximo.
- **DNS local**: protección contra DNS rebinding; un equipo no puede quedarse con nombres reservados (`router`, `wpad`, `isatap`) por DHCP; las listas propias solo pueden estar en servidores de Internet (puerto 443, sin redirecciones, nunca la red local).
- **DNS dinámico**: el token solo se envía al proveedor y servidor para los que se escribió; si cambian, hay que volver a escribirlo.
- **VPN** (GESTIÓN → VPN): el puerto UDP de WireGuard no contesta a quien no tenga una clave válida. Quien tenga el `.conf` o el QR de un cliente puede entrar: si se pierde un equipo, **desactiva o borra ese cliente** (y pulsa «Olvidar la clave privada» cuando el cliente ya la tenga). Las redes remotas de un cliente solo pueden ser privadas.
- **Firewall → Conexiones**: pon en **Confianza** tu red de administración para no quedarte fuera. Los bloqueos son solo IPv4.
- El instalador copia solo los ficheros del programa, siempre como root (nadie más puede cambiar lo que ejecuta root), y crea las claves (TLS, sesión) sin que otros usuarios puedan leerlas nunca.
