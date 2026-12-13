# JSBach — Router Linux con administración web

JSBach convierte un PC con Ubuntu 24.04 y varias tarjetas de red en un router:

- **WAN**: salida a Internet por DHCP o con IP fija.
- **LAN**: bridge `br0` con VLANs (untagged / tagged) en los puertos físicos.
- **Enrutar**: reenvío IPv4 y NAT de las VLANs hacia la WAN.
- **Web** de administración con usuarios (autenticación básica de Apache).

```
Navegador ─► Apache (CGI /jsbach) ─► servicio jsbach_srv (127.0.0.1:1234, root) ─► scripts wan / lan / enrutar
```

---

## 1. Requisitos

| | |
|---|---|
| Sistema | **Ubuntu 24.04 Desktop** (recomendado: usa NetworkManager, que JSBach para al iniciar la WAN) |
| Red | Mínimo 2 tarjetas de red cableadas: 1 WAN + 1 o más LAN (la PoC: 6 → 1 WAN + 5 LAN) |
| Usuario | Con permisos `sudo` |
| Internet | Durante la instalación (para `apt`) |

> **Ubuntu Server**: también funciona, pero la red la gestiona netplan/systemd-networkd y JSBach no la para.
> Deja en `/etc/netplan/` solo la interfaz que uses para administrar y **no** configures en netplan los puertos del router.

---

## 2. Instalación (5 minutos)

### Paso 1 — Instalar git y clonar el repositorio

```bash
sudo apt update
sudo apt install -y git
git clone <URL-DEL-REPOSITORIO> JSBach
cd JSBach
```

### Paso 2 — (Opcional) Revisar la configuración del instalador

Abre `install/install_variables.conf`. Lo único que normalmente querrás tocar:

| Variable | Por defecto | Para qué |
|---|---|---|
| `APACHE_IP_PORT` | `127.0.0.1:80 [::1]:80` | Desde dónde se puede abrir la web. Por defecto **solo desde el propio PC**. Ver [administrar desde otro equipo](#administrar-desde-otro-equipo). |
| `AUTH_USUARI` / `AUTH_CONTRASENYA` | `admin` / `admin` | Usuario inicial de la web (lo cambiarás en el paso 4). |

### Paso 3 — Ejecutar el instalador

```bash
sudo bash install/install_jsb
```

> Usa `sudo bash ...` (no `./install_jsb`): así funciona aunque git no haya guardado el permiso de ejecución.

El instalador, en este orden:

1. Instala los paquetes: `socat sqlite3 apache2 apache2-utils netcat-openbsd iproute2 iptables dhcpcd-base`.
2. Copia el proyecto a `/usr/local/JSBach` (sin `.git`) y pone permisos.
3. Crea una base de datos nueva con las VLANs por defecto **Admin (1)** `10.0.1.0/24` y **DMZ (2)** `10.0.2.0/24`.
4. Crea el usuario web `admin` / `admin`.
5. Configura Apache (`/etc/apache2/sites-available/jsbach.conf`).
6. Instala y arranca el servicio `jsbach_srv`.

Al final debe salir:

```
✅ Servei jsbach_srv actiu (JSBACH_v1.0.0)
🎵 JSBach instal·lat: http://127.0.0.1:80/jsbach/main/main.cgi  (usuari admin / admin)
```

Apache y `jsbach_srv` quedan habilitados: **arrancan solos al encender el PC**.

---

## 3. Configuración desde la web

### Paso 4 — Entrar y cambiar la contraseña

1. En el navegador del PC: **http://localhost/jsbach/main/main.cgi**
2. Usuario `admin`, contraseña `admin`.
3. Arriba a la derecha, menú **☰ → Canviar contrasenya** (mínimo 8 caracteres).
   El navegador te volverá a pedir usuario y contraseña.

Desde **☰ → Gestionar usuaris** (solo `admin`) puedes crear más usuarios. Los usuarios normales pueden usar la web pero no gestionar usuarios.

### Paso 5 — Elegir el puerto WAN

1. Pestaña **WAN → Configuració**.
2. Haz clic en el **puerto conectado a Internet** (el de tu router/ISP). Se marca en naranja.
3. Modo **DHCP** (lo normal) o **Manual** (IP/máscara, puerta de enlace y DNS).
4. **Desar**.

Los números de puerto (1, 2, 3…) siguen el orden de las tarjetas (`enp1s0`, `enp2s0`…). Para saber cuál es cuál, conecta un cable: el puerto con cable muestra el **punto verde**.

### Paso 6 — VLANs

Pestaña **LAN → VLANs**. Ya existen **Admin (1)** y **DMZ (2)** (están protegidas: no se pueden borrar).

- **+ Crear VLAN**: nombre (sin espacios), VLAN ID (1–4094), red en CIDR (`10.0.10.0/24`) y puerta de enlace (`10.0.10.1/24`).
- En la misma pantalla, **haz clic en cada puerto** para elegir su estado en esa VLAN:
  `—` (no pertenece) → **Untagged** (azul) → **Tagged** (azul claro) → `—`
- **Modificar** en una VLAN existente abre la misma pantalla.

### Paso 7 — Puertos

Pestaña **LAN → Ports**: frontal con todos los puertos. Haz clic en un puerto (o en **Modificar**) para ver todas las VLANs de ese puerto y elegir para cada una **Untagged / Tagged / —**.

- **Untagged (VLAN nativa)**: para un PC, impresora, etc. Solo puede haber **una** por puerto.
- **Tagged**: para un switch gestionable, un punto de acceso o un servidor con VLANs (trunk).

Ejemplo de la PoC (6 tarjetas):

| Puerto | Uso | Configuración |
|---|---|---|
| 1 | WAN | (Internet) |
| 2 | PC de administración | Admin untagged |
| 3 | Servidor DMZ | DMZ untagged |
| 4 | Switch gestionable | Admin, DMZ y Convidats tagged |
| 5 | Wi-Fi invitados | Convidats untagged |
| 6 | Libre | — |

### Paso 7b — Bridge (opcional)

Pestaña **LAN → Bridge**: esquema del bridge `br0` con las tres capas del router:

- **Arriba**: una interfaz por VLAN (`br0.<vid>`), la puerta de enlace de cada red.
- **Centro**: el bridge `br0`, con su MAC y la configuración.
- **Abajo**: los puertos, con su estado: **Forwarding** (verde, pasa tráfico), **Listening/Learning** (naranja, STP arrancando), **sin enlace** o **fuera del bridge** (si no tiene ninguna VLAN).

Desde ahí también puedes:

- Activar **Spanning Tree (STP)** si conectas varios switches entre sí (evita bucles). Con STP, un puerto tarda unos 30 s en pasar tráfico al activarse.
- Cambiar la **memoria de las MAC** (300 s por defecto).
- Ver los **equipos conectados**: MAC, IP, puerto y VLAN de cada equipo que ha enviado tráfico. Se puede **vaciar la tabla MAC**.

Estos cambios se aplican al momento si la LAN está activa y se guardan en `scripts/lan/bridge.conf`.

### DEBUG-LOG (para encontrar fallos)

Pestaña **DEBUG-LOG** (a la derecha de LAN): una terminal con todo lo que hace el router, agrupado por orden:

```
19:15:51 jsbach> enrutar iniciar
19:15:51   # sysctl -w net.ipv4.ip_forward=1
             net.ipv4.ip_forward = 1
19:15:51   # iptables -t nat -A POSTROUTING -o wan0 -m comment --comment jsbach-nat -j MASQUERADE
         → NAT (MASQUERADE) actiu: sortida per wan0
19:15:51   └ correcte · 44 ms
```

- `jsbach>` orden recibida · `#` comando de Linux (con su **código** si falla) · en rojo los **errores** · atenuados los errores esperados (comprobaciones que el script ignora) · `→` respuesta a la web.
- **Només errors** deja solo las órdenes que han fallado; el buscador filtra por cualquier texto (`br0`, `iptables`, `Error`...).
- Por defecto se ven las **acciones**; "Tot" muestra también las consultas de estado que hace la web al cargar cada página.
- El fichero es `/var/log/jsbach/debug.log` y se puede descargar desde la web.

### Paso 8 — Arrancar el router (en este orden)

1. **WAN → Iniciar**
   ⚠️ Para NetworkManager y desactiva IPv6: el PC pierde la red "normal" de Ubuntu y pasa a gestionarla JSBach.
2. **LAN → Iniciar** — crea `br0`, las VLANs y añade los puertos.
3. **ENRUTAR → Iniciar** — activa el reenvío IPv4 y el NAT (MASQUERADE) por la interfaz WAN.
   En **ENRUTAR → Estat** se ve el detalle: reenvío, NAT, interfaz de salida y conexiones traducidas.

En **INICI** (tablero) las tres tarjetas deben estar en verde **Actiu**.

> Si cambias VLANs o puertos con la LAN ya activa, aparece **"Aplicar ara"**: reinicia la LAN para aplicar los cambios.

### Paso 9 — Conectar equipos

JSBach **no incluye servidor DHCP en la LAN**: configura los equipos con IP fija de su VLAN. Ejemplo en la VLAN Admin:

| | |
|---|---|
| IP | `10.0.1.10` / `255.255.255.0` |
| Puerta de enlace | `10.0.1.1` |
| DNS | `1.1.1.1` o `8.8.8.8` |

Comprueba con `ping 10.0.1.1` (router) y `ping 8.8.8.8` (Internet).

---

## 4. Uso diario

| Qué | Cómo |
|---|---|
| Tras reiniciar el PC | La web y el servicio arrancan solos. La configuración se conserva, pero **WAN, LAN y Enrutar hay que iniciarlos** (paso 8). |
| Parar el router | ENRUTAR → Aturar, LAN → Aturar, WAN → Aturar (vuelve NetworkManager). |
| Línea de comandos | `bash /usr/local/JSBach/system/client_jsbach` → `wan estat`, `lan estat`, `help`… |
| Ver el log desde la consola | `sudo tail -f /var/log/jsbach/debug.log` |
| Actualizar | `cd JSBach && git pull && sudo bash install/install_jsb` — se conservan la base de datos (VLANs y puertos), la WAN, el bridge y los usuarios. |

### Administrar desde otro equipo

Por defecto la web solo responde en el propio PC. Dos opciones:

- **Túnel SSH** (sin tocar nada): desde el otro equipo
  `ssh -L 8080:127.0.0.1:80 usuario@IP-DEL-ROUTER` y abre `http://localhost:8080/jsbach/main/main.cgi`.
- **Desde la VLAN Admin**: en `install/install_variables.conf` pon
  `APACHE_IP_PORT="127.0.0.1:80 [::1]:80 10.0.1.1:80"` y ejecuta `sudo bash install/install_jsb -w`.
  (Funciona cuando la LAN está iniciada, porque `10.0.1.1` es la IP del router en la VLAN Admin.)

### Opciones del instalador

```
sudo bash install/install_jsb       # todo
sudo bash install/install_jsb -a    # solo paquetes apt
sudo bash install/install_jsb -f    # solo copiar ficheros
sudo bash install/install_jsb -w    # solo Apache
sudo bash install/install_jsb -u    # solo usuario web inicial
sudo bash install/install_jsb -s    # solo servicio jsbach_srv
```

---

## 5. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `$'\r': command not found` al instalar | Ficheros con saltos de línia de Windows: `sed -i 's/\r$//' install/install_jsb install/install_variables.conf` y vuelve a instalar. |
| La web da **404** | `sudo a2ensite jsbach && sudo systemctl reload apache2`. Abre `localhost` en el **mismo** PC (o ver *Administrar desde otro equipo*). |
| La web se queda en blanco o da error 500 | `systemctl status jsbach_srv apache2` y `sudo tail /var/log/apache2/error_jsbach.log` |
| No aparecen los puertos | Solo se muestran tarjetas **cableadas físicas** (no Wi-Fi ni virtuales). En una VM o con nombres raros, lístalas a mano en `/usr/local/JSBach/scripts/utils/variables.conf`: `INTERFICIES_FISIQUES="enp1s0 enp2s0 ..."` |
| He perdido la red al iniciar la WAN | Es normal (para NetworkManager). **WAN → Aturar** lo devuelve. Revisa que el puerto WAN elegido sea el del cable de Internet. |
| WAN en DHCP pero "Inactiu" | El cable no llega a un router con DHCP, o el DNS no responde. Mira el detalle en **WAN → Estat**. |
| He olvidado la contraseña de admin | `sudo htpasswd -B /usr/local/JSBach/auth/jsbach.htpasswd admin` |

---

## 6. Probarlo sin 6 tarjetas (WSL o máquina virtual)

`test/lab_wsl.sh` simula los 6 puertos con interfaces virtuales (veth) conectadas a 5 "PCs" y a un "ISP" con DHCP, cada uno en su propio namespace de red. No toca la red real de la máquina.

```bash
sudo bash install/install_jsb          # instalar
sudo bash test/lab_wsl.sh crear        # puertos wan0 + port1..port5
sudo bash test/proves.sh               # batería de pruebas (~167)
sudo bash test/lab_wsl.sh destruir     # borrar el laboratorio
```

> ⚠️ `proves.sh` **cambia la configuración** (crea la VLAN 10, reasigna puertos, inicia y para WAN/LAN/Enrutar).
> Solo se ejecuta si existe el laboratorio, y no hay que usar la web mientras corre.

> El laboratorio no sobrevive a un reinicio: vuelve a ejecutar `lab_wsl.sh crear`.
> Tras reinstalar (`install_jsb`) también hay que volver a crearlo.

---

## 7. Versiones

La versión instalada se ve en la barra superior de la web. Los cambios de cada versión están en [`CHANGELOG.md`](CHANGELOG.md) y cada una tiene su etiqueta git (`v1.0.0`, …). Para instalar una versión concreta: `git checkout v1.0.0 && sudo bash install/install_jsb`.

## 8. Seguridad (léelo antes de conectarlo a Internet)

- **Cambia la contraseña `admin`** nada más instalar (paso 4).
- El servicio `jsbach_srv` escucha en el **puerto 1234 de todas las interfaces** sin autenticación y ejecuta órdenes como root (`bind=*` en `install/jsbach_srv.service`). La web solo lo usa en local, así que lo recomendable es limitarlo **antes de instalar**:

  ```bash
  sed -i 's/bind=\*/bind=127.0.0.1/' install/jsbach_srv.service
  ```

- La web usa autenticación básica sin cifrar: si la abres a la red (`10.0.1.1:80`), hazlo solo desde la VLAN Admin.
