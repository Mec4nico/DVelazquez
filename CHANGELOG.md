# Registro de cambios

La versión está en `scripts/utils/variables.conf` (`VERSIO`) y se ve en la barra superior de la web y en el prompt del servicio (`JSBACH_v<versión>`).

Numeración `MAYOR.MENOR.PARCHE`:

| Cambio | Se suma a | Ejemplo |
|---|---|---|
| Gran cambio (rediseño, módulo nuevo, cambio incompatible) | MAYOR | 1.4.2 → 2.0.0 |
| Funcionalidad nueva pequeña | MENOR | 1.4.2 → 1.5.0 |
| Pequeño extra o corrección | PARCHE | 1.4.2 → 1.4.3 |

Cada versión tiene su etiqueta git `v<versión>`.

---

## 1.0.0 — 2026-12-13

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
- Enrutar: regla MASQUERADE única y marcada (`jsbach-nat`); se borra aunque cambie la WAN.
- `wan iniciar` mantiene IPv6 en el loopback (web local por `::1`).
- Detección automática de los puertos físicos cableados.

### Instalación y pruebas
- Instalador completo para Ubuntu 24.04 (`sudo bash install/install_jsb`): paquetes, ficheros, base de datos nueva, Apache, usuarios y servicio. Al reinstalar conserva base de datos, WAN, bridge y usuarios.
- Laboratorio WSL con interfaces veth (`test/lab_wsl.sh`) y batería de 145 pruebas (`test/proves.sh`).

## 0.01

Versión inicial: CLI `jsbach` con módulos WAN, Enrutar y LAN, y web CGI básica.
