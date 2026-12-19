#!/bin/bash

# Pruebas de extremo a extremo de DVelázquez sobre el laboratorio (lab_wsl.sh).
# Requiere DVelázquez instalado (install_dvz), el laboratorio creado y
# el usuario web admin con contraseña admin.
#
# Uso: sudo ./proves.sh

DVELAZQUEZ="${DVELAZQUEZ:-/usr/local/DVelazquez}"
WEB="https://127.0.0.1/dvelazquez"
AUTH="admin:admin"
ORIGIN="Origin: https://127.0.0.1"
TLS_CERT="/etc/dvelazquez/tls/dvelazquez.crt"

# El certificado es autofirmado: curl lo verifica contra el propio certificado
curl() { command curl --cacert "$TLS_CERT" "$@"; }
export -f curl
export TLS_CERT

PASS=0
FAIL=0
FALLADES=()

ok() { PASS=$((PASS + 1)); printf '  \e[32m✔\e[0m %s\n' "$1"; }
ko() { FAIL=$((FAIL + 1)); FALLADES+=("$1"); printf '  \e[31m✘ %s\e[0m\n' "$1"; [ -n "$2" ] && printf '      %s\n' "$2"; }
seccio() { printf '\n\e[1m== %s ==\e[0m\n' "$1"; }

# comprova "descripción" orden...   (éxito si la orden devuelve 0)
comprova() {
	local desc="$1"; shift
	if "$@" >/dev/null 2>&1; then ok "$desc"; else ko "$desc" "orden: $*"; fi
}
# comprova_no "descripción" orden... (éxito si la orden FALLA)
comprova_no() {
	local desc="$1"; shift
	if "$@" >/dev/null 2>&1; then ko "$desc" "se esperaba que fallara: $*"; else ok "$desc"; fi
}

cli() {
	echo "$*" | nc -U /run/dvelazquez-srv/ordres.sock
	# Después de (re)arrancar la LAN el bridge tarda unos segundos en reenviar:
	# se espera (hasta 8 s, sin comprobar nada) a que pc1 llegue al router
	case "$*" in
	"lan iniciar" | "lan reiniciar") espera_ping pc1 10.0.1.1 ;;
	esac
}

# Login con el formulario (mod_auth_form): deja la cookie de sesión en un fichero
# sessio usuario:contraseña [base]  -> escribe la ruta del fichero de cookies
GALETES=$(mktemp -d)
trap 'rm -rf "$GALETES"' EXIT
sessio() {
	local base="${2:-$WEB}" f
	f="$GALETES/$(printf '%s %s' "$1" "$base" | md5sum | cut -c1-12)"
	rm -f "$f"
	curl -s -o /dev/null -c "$f" --data-urlencode "httpd_username=${1%%:*}" \
		--data-urlencode "httpd_password=${1#*:}" "$base/entrar"
	echo "$f"
}
web() { curl -s -b "$(sessio "$AUTH")" "$WEB/$1"; }
web_codi() { curl -s -o /dev/null -w '%{http_code}' -b "$(sessio "${2:-$AUTH}")" "$WEB/$1"; }
web_post() { curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" -o /dev/null -w '%{http_code} %{redirect_url}' --data "$2" "$WEB/$1"; }
web_post_html() { curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data "$2" "$WEB/$1"; }
conte() { grep -q -- "$2" <<< "$1"; }
pc() { local n="$1"; shift; ip netns exec "$n" "$@"; }
ping_pc() { pc "$1" ping -c 2 -W 1 -i 0.3 "$2"; }
# Después de reiniciar la LAN el bridge y el DHCP tardan unos segundos: espera
# (hasta 8 s) a que el PC llegue a la IP; no comprueba nada, solo espera
espera_ping() { local _; for _ in 1 2 3 4 5 6 7 8; do ping_pc "$1" "$2" >/dev/null 2>&1 && return 0; sleep 1; done; return 0; }
# Pide IP por DHCP desde un PC del laboratorio (dhcpcd sin scripts: no toca
# el resolv.conf de la máquina). Escribe la dirección obtenida (vacía si ninguna)
dhcp_pc() {
	rm -f /var/lib/dhcpcd/"$2"*.lease*
	pc "$1" ip -4 addr flush dev "$2"
	# /run/dhcpcd propio (ip netns exec da un espacio de montajes nuevo): si en la
	# máquina hay un dhcpcd para una interfaz con el mismo nombre (eth0), el del PC
	# le mandaría la orden a él en lugar de pedir la dirección
	timeout 25 ip netns exec "$1" sh -c 'mount -t tmpfs tmpfs /run/dhcpcd && exec dhcpcd -1 -4 -t 12 -c /bin/true -L "$0"' "$2" >/dev/null 2>&1
	pc "$1" ip -4 -br addr show dev "$2" | awk '{print $3}'
}

# Estado del puerto para una VLAN según el servicio: U / T / N
estat_port() {
	local fila untag tags
	fila=$(cli lan configurar bridge mostrar ports | grep "^$1|")
	IFS='|' read -r _ _ _ _ untag tags _ <<< "$fila"
	if [ "$untag" = "$2" ]; then echo U
	elif [[ ",$tags," == *",$2,"* ]]; then echo T
	else echo N; fi
}

if [[ "$EUID" -ne 0 ]]; then
	echo "Este script se debe ejecutar como root" >&2
	exit 1
fi

# Las pruebas cambian la configuración (VLANs, puertos, WAN): solo en el laboratorio
if ! ip netns list | grep -qw pc1 || ! ip link show port1 >/dev/null 2>&1; then
	echo "No se ha encontrado el laboratorio (test/lab_wsl.sh crear)." >&2
	echo "Estas pruebas MODIFICAN la configuración: no las ejecutes en un router en uso." >&2
	exit 1
fi

# Estado inicial limpio
cli enrutar aturar >/dev/null 2>&1
cli lan aturar >/dev/null 2>&1
cli wan aturar >/dev/null 2>&1

######################################################################
seccio "1. Servicio e instalación"
######################################################################
comprova "servicio dvelazquez_srv activo" systemctl is-active --quiet dvelazquez_srv
comprova "el servicio responde (prompt)" grep -q DVELAZQUEZ <<< "$(cli prompt)"
comprova "Apache activo" systemctl is-active --quiet apache2
comprova "fichero de usuarios con permisos 640 www-data" test "$(stat -c '%a %U' "$DVELAZQUEZ/auth/dvelazquez.htpasswd")" = "640 www-data"
comprova "CGIs ejecutables" test -x "$DVELAZQUEZ/cgi-bin/lan/lan_modificar_vlan.cgi"
comprova "nombre DVelázquez: no queda nada del nombre anterior (JSBach) instalado" bash -c "! test -e /usr/local/JSBach && ! test -e /etc/jsbach && ! test -e /etc/systemd/system/jsbach_srv.service && ! test -e /etc/apache2/sites-enabled/jsbach.conf && ! systemctl is-active --quiet jsbach_srv && ! iptables-save | grep -qi jsbach"
comprova "nombre DVelázquez: login con el nombre y el logo nuevos" bash -c "curl -sk https://127.0.0.1/dvelazquez/login/login.cgi | grep -q 'login-nom\">DVelázquez<' && curl -sk https://127.0.0.1/dvelazquez/login/login.cgi | grep -q 'login-logo\">D<'"

######################################################################
seccio "2. Puertos físicos"
######################################################################
# En el laboratorio la WAN es wan0 (en el PC real se elige desde la web)
cli wan configurar guardar dhcp wan0 >/dev/null
ports=$(cli lan configurar bridge mostrar ports)
comprova "se detectan 6 puertos" test "$(grep -c '|' <<< "$ports")" -eq 6
comprova "wan0 tiene el rol WAN" grep -q "^wan0|wan|" <<< "$ports"
comprova "port1..port5 tienen el rol LAN" test "$(grep -c '^port[1-5]|lan|' <<< "$ports")" -eq 5
comprova "la lista de WAN solo ofrece puertos físicos" test "$(cli wan configurar mostrar interfaces | tr '\n' ' ')" = "wan0 port1 port2 port3 port4 port5 "
comprova "eth0 de WSL no aparece como puerto" bash -c "! grep -q '^eth0|' <<< \"$ports\""

######################################################################
seccio "2b. HTTPS"
######################################################################
comprova "certificado con localhost y 127.0.0.1" bash -c "openssl x509 -in $TLS_CERT -noout -ext subjectAltName | grep -q 'DNS:localhost' && openssl x509 -in $TLS_CERT -noout -ext subjectAltName | grep -q 'IP Address:127.0.0.1'"
comprova "clave privada solo legible por root (600)" test "$(stat -c '%a %U' /etc/dvelazquez/tls/dvelazquez.key)" = "600 root"
comprova "HTTPS con el certificado verificado: 200" test "$(web_codi main/main.cgi)" = 200
comprova "https://localhost verifica el nombre del certificado" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH https://localhost/dvelazquez)" https://localhost/dvelazquez/main/main.cgi)" = 200
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1/)
comprova "http://IP/ (raíz) lleva a HTTPS" test "$r" = "301 https://127.0.0.1/"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' https://localhost/)
comprova "https://localhost/ lleva a la web (no a la página de Apache)" test "$r" = "302 https://localhost/dvelazquez/main/main.cgi"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' https://localhost/index.html)
comprova "cualquier otra ruta también lleva a la web" test "$r" = "302 https://localhost/dvelazquez/main/main.cgi"
r=$(curl -s -L -o /dev/null -w '%{http_code} %{url_effective}' http://localhost)
comprova "http://localhost acaba en el login por HTTPS" test "$r" = "200 https://localhost/dvelazquez/login/login.cgi"
IP_EXT=$(hostname -I | awk '{print $1}')
r=$(command curl -sk -L -o /dev/null -w '%{http_code} %{url_effective}' "http://$IP_EXT")
comprova "por la IP del PC ($IP_EXT) también se llega al login" test "$r" = "200 https://$IP_EXT/dvelazquez/login/login.cgi"
comprova "el sitio por defecto de Apache está desactivado" test ! -e /etc/apache2/sites-enabled/000-default.conf
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1/dvelazquez/main/main.cgi)
comprova "HTTP redirige a HTTPS (301)" test "$r" = "301 https://127.0.0.1/dvelazquez/main/main.cgi"
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' 'http://localhost/dvelazquez/lan/lan.cgi?comand=estat')
comprova "la redirección conserva el host y la consulta" test "$r" = "301 https://localhost/dvelazquez/lan/lan.cgi?comand=estat"
comprova "por HTTP no se pide la contraseña (no hay 401)" bash -c "! command curl -s -D - -o /dev/null http://127.0.0.1/dvelazquez/main/main.cgi | grep -qi 'WWW-Authenticate'"
comprova "TLS 1.3 aceptado" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_3 </dev/null 2>&1 | grep -q 'TLSv1.3'"
comprova "TLS 1.2 aceptado" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_2 </dev/null 2>&1 | grep -q 'TLSv1.2'"
comprova "TLS 1.1 rechazado por el servidor" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_1 -cipher 'DEFAULT:@SECLEVEL=0' </dev/null 2>&1 | grep -q 'alert protocol version'"
comprova "TLS 1.0 rechazado por el servidor" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1 -cipher 'DEFAULT:@SECLEVEL=0' </dev/null 2>&1 | grep -q 'alert protocol version'"
cap=$(curl -s -D - -o /dev/null -b "$(sessio $AUTH)" "$WEB/main/main.cgi")
comprova "cabecera X-Content-Type-Options" grep -qi '^X-Content-Type-Options: nosniff' <<< "$cap"
comprova "cabecera X-Frame-Options" grep -qi '^X-Frame-Options: SAMEORIGIN' <<< "$cap"

######################################################################
seccio "3. Autenticación web"
######################################################################
LOGIN="https://127.0.0.1/dvelazquez/login/login.cgi"
comprova "sin sesión: redirige al login" test "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' $WEB/main/main.cgi)" = "302 $LOGIN"
comprova "la página de login se abre sin sesión" grep -q 'name="httpd_password"' <<< "$(curl -s $LOGIN)"
comprova "el login tiene el estilo de la web" grep -q 'class="card login-card"' <<< "$(curl -s $LOGIN)"
comprova "el navegador no muestra la ventana de autenticación" bash -c "! curl -s -D - -o /dev/null $WEB/main/main.cgi | grep -qi 'WWW-Authenticate'"
r=$(curl -s -D - -o /dev/null --data 'httpd_username=admin&httpd_password=admin' $WEB/entrar)
comprova "login correcto: cookie HttpOnly, Secure y SameSite" grep -qiE '^Set-Cookie: dvelazquez_sessio=.*HttpOnly.*Secure.*SameSite=Strict' <<< "$r"
comprova "login correcto: entra en la web" grep -qi '^Location: /dvelazquez/main/main.cgi' <<< "$r"
valor=$(sed -n 's/^Set-Cookie: dvelazquez_sessio=\([^;]*\).*/\1/Ip' <<< "$r")
comprova "la cookie va cifrada (no contiene usuario ni contraseña)" bash -c "[ \${#1} -gt 40 ] && ! grep -qi 'admin\|httpd' <<< \"\$1\"" _ "$valor"
comprova "admin:admin entra: 200" test "$(web_codi main/main.cgi)" = 200
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --data 'httpd_username=admin&httpd_password=dolenta' $WEB/entrar)
comprova "contraseña incorrecta: vuelve al login con error" test "$r" = "302 $LOGIN?error=1"
comprova "contraseña incorrecta: sin sesión" test "$(web_codi main/main.cgi admin:dolenta)" = 302
comprova "el login avisa del error" grep -q 'msg-error' <<< "$(curl -s "$LOGIN?error=1")"
j=$(sessio $AUTH)
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$j" -c "$j" $WEB/sortir)
comprova "cerrar sesión vuelve al login" grep -qxE "30[27] $LOGIN\?sortit=1" <<< "$r"
comprova "después de cerrar la sesión ya no se entra" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$j" $WEB/main/main.cgi)" = 302
comprova "el menú tiene la opción Cerrar sesión" grep -q '/dvelazquez/sortir' <<< "$(web main/main.cgi)"
comprova "ficheros estáticos (dvelazquez.js): 200" test "$(web_codi utils/dvelazquez.js)" = 200
r=$(web_post usuaris/usuaris-gestio.cgi "accio=crear&usuari=prova&nova=Prova1234&repeteix=Prova1234")
comprova "admin crea el usuario prova" grep -q "^200" <<< "$r"
comprova "prova entra en la web" test "$(web_codi main/main.cgi prova:Prova1234)" = 200
comprova "prova NO puede abrir la gestión de usuarios" test "$(web_codi usuaris/usuaris-gestio.cgi prova:Prova1234)" != 200
comprova "prova NO puede abrir la desinstalación" test "$(web_codi usuaris/usuaris-desinstalar.cgi prova:Prova1234)" != 200
comprova "prova NO puede desinstalar (POST)" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio prova:Prova1234)" -H "$ORIGIN" --data-urlencode 'accio=desinstalar' --data-urlencode "confirmacio=Si estoy seguro de que deseo borrarlo" $WEB/usuaris/usuaris-desinstalar.cgi)" != 200
comprova "el menú de prova no tiene Desinstalar" bash -c "! grep -q usuaris-desinstalar <<< \"\$1\"" _ "$(curl -s -b "$(sessio prova:Prova1234)" $WEB/main/main.cgi)"
comprova "petición de otro origen rechazada (CSRF)" grep -q "origen no válido" <<< "$(curl -s -b "$(sessio $AUTH)" -H 'Origin: https://evil.test' --data 'accio=esborrar&usuari=prova' $WEB/usuaris/usuaris-gestio.cgi)"
jp=$(sessio prova:Prova1234)
web_post usuaris/usuaris-gestio.cgi "accio=esborrar&usuari=prova" >/dev/null
comprova "admin borra el usuario prova: ya no puede entrar" test "$(web_codi main/main.cgi prova:Prova1234)" = 302
comprova "la sesión abierta de prova también queda cerrada" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$jp" $WEB/main/main.cgi)" = 302

######################################################################
seccio "4. Validación (CLI por el socket de órdenes)"
######################################################################
comprova "VID 4095 rechazado" grep -q "VID no válido" <<< "$(cli lan configurar vlan guardar 4095 X 10.9.0.0/24 10.9.0.1/24)"
comprova "VID 0 rechazado" grep -q "VID no válido" <<< "$(cli lan configurar vlan guardar 0 X 10.9.0.0/24 10.9.0.1/24)"
comprova "CIDR /33 rechazado" grep -q "no válida" <<< "$(cli lan configurar vlan guardar 9 X 10.9.0.0/33 10.9.0.1/24)"
comprova "IP 256.x rechazada" grep -q "no válida" <<< "$(cli lan configurar vlan guardar 9 X 256.9.0.0/24 10.9.0.1/24)"
comprova "inyección SQL en el VID rechazada" grep -qE "VID no válido|caracteres no permitidos" <<< "$(cli "lan configurar vlan esborrar 1');DROP")"
comprova "nombre con comilla rechazado" grep -qE "nombre no válido|caracteres no permitidos" <<< "$(cli "lan configurar vlan guardar 9 a'b 10.9.0.0/24 10.9.0.1/24")"
comprova "lista de tags 10,5000 rechazada" grep -q "no válidas" <<< "$(cli lan configurar bridge establir port1 0 10,5000)"
comprova "no se puede poner la WAN en el bridge" grep -q "no es un puerto LAN" <<< "$(cli lan configurar bridge establir wan0 1 0)"
comprova "estado de puerto no válido rechazado" grep -q "estado no válido" <<< "$(cli lan configurar vlan ports 1 port1:X)"
comprova "WAN manual: CIDR no válido rechazado" grep -q "no válida" <<< "$(cli wan configurar guardar manual wan0 1.2.3.4 1.2.3.1 8.8.8.8)"

######################################################################
seccio "5. VLANs y puertos desde la web"
######################################################################
# Limpieza de pruebas anteriores
cli lan configurar vlan esborrar 10 >/dev/null
for p in port1 port2 port3 port4 port5; do cli lan configurar bridge establir "$p" 0 0 >/dev/null; done

# Crear VLAN 10 con port4 untagged y port3 tagged (selector gráfico: campos p_<port>)
r=$(web_post lan/lan_nova_vlan.cgi "accio=desar&nom=Convidats&vid=10&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24&p_port1=N&p_port2=N&p_port3=T&p_port4=U&p_port5=N")
comprova "crear VLAN 10 redirige a la lista (303)" grep -q "^303 .*ok=creada" <<< "$r"
comprova "VLAN 10 guardada" grep -q "^Convidats|10|10.0.10.0/24|10.0.10.1/24|br0$" <<< "$(cli lan configurar vlan mostrar)"
comprova "port4 untagged en la VLAN 10" test "$(estat_port port4 10)" = U
comprova "port3 tagged en la VLAN 10" test "$(estat_port port3 10)" = T

# Errores de formulario
r=$(web_post_html lan/lan_nova_vlan.cgi "accio=desar&nom=Dup&vid=10&ip_xarxa=10.0.11.0%2F24&ip_gateway=10.0.11.1%2F24")
comprova "VID duplicado: mensaje de error" grep -q "Ya existe la VLAN 10 en br0" <<< "$r"
r=$(web_post_html lan/lan_nova_vlan.cgi "accio=desar&nom=Dup&vid=3901&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24")
comprova "red duplicada: mensaje de error" grep -q "ya la usa br0.10" <<< "$r"
comprova "red duplicada: la VLAN 3901 no se crea" bash -c "! echo 'lan configurar vlan mostrar' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '|3901|'"
r=$(web_post_html lan/lan_modificar_vlan.cgi "accio=desar&vid=10&nom=Convidats&ip_xarxa=10.0.1.0%2F24&ip_gateway=10.0.10.1%2F24")
comprova "modificar con red de otra VLAN: error" grep -q "ya la usa br0.1" <<< "$r"

# Modificar VLAN 1 (Admin) y 2 (DMZ): port1 untagged en la 1, port2 y port5 untagged en la 2, port3 trunk
r=$(web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=1&nom=Admin&ip_xarxa=10.0.1.0%2F24&ip_gateway=10.0.1.1%2F24&p_port1=U&p_port2=N&p_port3=T&p_port4=N&p_port5=N")
comprova "modificar VLAN 1 (303)" grep -q "^303 .*ok=modificada" <<< "$r"
r=$(web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=2&nom=DMZ&ip_xarxa=10.0.2.0%2F24&ip_gateway=10.0.2.1%2F24&p_port1=N&p_port2=U&p_port3=T&p_port4=N&p_port5=U")
comprova "modificar VLAN 2 (303)" grep -q "^303" <<< "$r"
comprova "port1 = U en VLAN 1" test "$(estat_port port1 1)" = U
comprova "port2 = U en VLAN 2" test "$(estat_port port2 2)" = U
comprova "port3 = trunk tagged 1,2,10" grep -q "^port3|lan|.*|0|1,2,10|br0$" <<< "$(cli lan configurar bridge mostrar ports)"

# Untagged en otra VLAN sustituye la nativa anterior
web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=10&nom=Convidats&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24&p_port3=T&p_port4=U&p_port5=U&p_port1=N&p_port2=N" >/dev/null
comprova "port5 pasa a nativa VLAN 10 (antes 2)" test "$(estat_port port5 10)/$(estat_port port5 2)" = "U/N"

# Editor de puerto: port5 -> nativa 2, tagged 10
r=$(web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=N&v_2=U&v_10=T")
comprova "editor de puerto guarda (303)" grep -q "^303 .*ok=port" <<< "$r"
comprova "port5: nativa 2, tagged 10" grep -q "^port5|lan|.*|2|10|br0$" <<< "$(cli lan configurar bridge mostrar ports)"
r=$(web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=U&v_2=U&v_10=N")
comprova "dos untagged: solo la primera es nativa" grep -q "^port5|lan|.*|1|2|br0$" <<< "$(cli lan configurar bridge mostrar ports)"
web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=N&v_2=U&v_10=T" >/dev/null
comprova "editor de puerto: la WAN no se puede editar" grep -q "no es un puerto LAN" <<< "$(web 'lan/lan_modificar_bridge.cgi?interface=wan0')"

# Borrar una VLAN la quita de los puertos
cli lan configurar vlan guardar 30 Temp 10.0.30.0/24 10.0.30.1/24 >/dev/null
cli lan configurar vlan ports 30 port4:T port5:T >/dev/null
r=$(web_post lan/lan_configurar_vlan.cgi "accio=esborrar&vid=30")
comprova "borrar VLAN 30 desde la web (303)" grep -q "^303 .*ok=esborrada" <<< "$r"
comprova "VLAN 30 eliminada de los puertos" bash -c "! echo 'lan configurar bridge mostrar ports' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '30'"
comprova "las VLANs 1 y 2 no se pueden borrar" grep -q "protegidas" <<< "$(web_post_html lan/lan_configurar_vlan.cgi 'accio=esborrar&vid=1')"

# Páginas
html=$(web lan/lan_modificar_vlan.cgi?vid=10)
comprova "editor VLAN: frontal con 6 puertos" test "$(grep -c 'class="port ' <<< "$html")" -eq 6
comprova "editor VLAN: WAN marcada y no editable" grep -q 'div class="port is-W' <<< "$html"
comprova "editor VLAN: port4 marcado Untagged" grep -q 'class="port is-U amb-nota" data-iface="port4"' <<< "$html"
comprova "editor VLAN: port3 marcado Tagged" grep -q 'class="port is-T amb-nota" data-iface="port3"' <<< "$html"
comprova "editor VLAN: campos ocultos por puerto" test "$(grep -c 'name="p_port' <<< "$html")" -eq 5
html=$(web lan/lan_modificar_bridge.cgi?interface=port3)
n_vlans=$(cli lan configurar vlan mostrar | grep -c '|')
comprova "editor de puerto: control U/T/— para cada VLAN ($n_vlans)" test "$(grep -c 'name="v_' <<< "$html")" -eq $((n_vlans * 3))
for pg in main/main.cgi main/index-admin.cgi main/estat.cgi main/blanc.cgi wan/wan.cgi wan/wan-menu.cgi wan/wan-configurar.cgi \
	enrutar/enrutar.cgi enrutar/enrutar-menu.cgi lan/lan.cgi lan/lan-menu.cgi lan/lan_configurar_vlan.cgi lan/lan_nova_vlan.cgi \
	lan/lan_configurar_bridge.cgi lan/lan_bridge.cgi lan/lan_dhcp.cgi usuaris/usuaris-desinstalar.cgi config/config.cgi debug/debug.cgi debug/debug-menu.cgi usuaris/usuaris-menu.cgi usuaris/usuaris-contrasenya.cgi usuaris/usuaris-gestio.cgi; do
	codi=$(web_codi "$pg")
	[ "$codi" = 200 ] && ok "página $pg (200)" || ko "página $pg ($codi)"
done
comprova "ningún error de CGI en el log de Apache" bash -c "! grep -E 'AH01215|syntax error|command not found' /var/log/apache2/error_dvelazquez.log 2>/dev/null | grep -q ."

######################################################################
seccio "6. WAN (DHCP del laboratorio)"
######################################################################
r=$(web_post_html wan/wan-configurar.cgi "int=wan0&mode=dhcp")
comprova "guardar WAN dhcp en wan0 desde la web" grep -q "Configuración guardada" <<< "$r"
# Primero se detiene: si el laboratorio se ha recreado con la WAN activa queda un dhcpcd antiguo
cli wan aturar >/dev/null 2>&1
cli wan iniciar >/dev/null 2>&1
for i in $(seq 1 20); do ip -4 -br addr show dev wan0 | grep -q 203.0.113 && break; sleep 0.5; done
comprova "wan0 recibe dirección por DHCP (203.0.113.x)" grep -q "203.0.113.1[0-5][0-9]" <<< "$(ip -4 -br addr show dev wan0)"
# El estado comprueba también la puerta de enlace y el DNS: justo después del DHCP puede tardar un momento
for i in $(seq 1 10); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && break; sleep 1; done
comprova "estado WAN: ACTIVAT" test "$(cli wan estat | head -1)" = ACTIVAT
comprova "la web muestra la WAN activa" grep -q "badge-ok" <<< "$(web wan/wan.cgi?comand=estat)"
comprova "IPv6 desactivado en wan0" test "$(cat /proc/sys/net/ipv6/conf/wan0/disable_ipv6)" = 1
comprova "IPv6 activo en el loopback (web local por ::1)" test "$(cat /proc/sys/net/ipv6/conf/lo/disable_ipv6)" = 0
comprova "la web responde por localhost con la WAN activa" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH https://localhost/dvelazquez)" 'https://localhost/dvelazquez/main/main.cgi')" = 200
# Si Apache escucha en IPv6 (arrancado antes de la WAN), ::1 debe dar DVelázquez y no el sitio por defecto
if ss -ltn | grep -qE '\[::(1)?\]:443 '; then
	comprova "por [::1] responde DVelázquez (no el 404 del sitio por defecto)" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH 'https://[::1]/dvelazquez')" 'https://[::1]/dvelazquez/main/main.cgi')" = 200
fi

######################################################################
seccio "7. LAN: bridge, VLANs y tráfico real"
######################################################################
comprova "LAN iniciar" test -z "$(cli lan iniciar | grep -i error)"
comprova "estado LAN: ACTIVAT" test "$(cli lan estat | head -1)" = ACTIVAT
comprova "iniciar dos veces: 'Ya está activo'" grep -q "Ya está activo" <<< "$(cli lan iniciar)"
comprova "wan0 no está en el bridge" bash -c "! ip link show wan0 | grep -q 'master br0'"
comprova "port1: VLAN 1 PVID untagged" bridge vlan show dev port1 | grep -qE "^\S*\s+1 PVID Egress Untagged|\s1 PVID Egress Untagged"
comprova "port3: VLANs 1, 2 y 10 tagged sin PVID" test "$(bridge vlan show dev port3 | grep -cE '\s(1|2|10)\s*$')" -eq 3

# Clientes
pc pc1 ip addr add 10.0.1.10/24 dev eth0; pc pc1 ip route add default via 10.0.1.1
pc pc2 ip addr add 10.0.2.20/24 dev eth0; pc pc2 ip route add default via 10.0.2.1
pc pc4 ip addr add 10.0.10.40/24 dev eth0; pc pc4 ip route add default via 10.0.10.1
pc pc5 ip addr add 10.0.1.50/24 dev eth0                       # IP de la VLAN 1 en un puerto de la VLAN 2
pc pc3 ip link add link eth0 name eth0.10 type vlan id 10      # trunk: VLAN 10 etiquetada
pc pc3 ip link set eth0.10 up; pc pc3 ip addr add 10.0.10.30/24 dev eth0.10
pc pc3 ip link add link eth0 name eth0.1 type vlan id 1
pc pc3 ip link set eth0.1 up; pc pc3 ip addr add 10.0.1.30/24 dev eth0.1

comprova "pc1 (untagged VLAN 1) llega a la puerta de enlace 10.0.1.1" ping_pc pc1 10.0.1.1
comprova "pc2 (untagged VLAN 2) llega a 10.0.2.1" ping_pc pc2 10.0.2.1
comprova "pc4 (untagged VLAN 10) llega a 10.0.10.1" ping_pc pc4 10.0.10.1
comprova "pc3 (trunk, tagged 10) llega a 10.0.10.1" ping_pc pc3 10.0.10.1
comprova "pc3 (trunk, tagged 1) llega a 10.0.1.1" ping_pc pc3 10.0.1.1
comprova "pc4 untagged ↔ pc3 tagged en la misma VLAN 10 (nivel 2)" ping_pc pc4 10.0.10.30
comprova "pc1 ↔ pc3 en la VLAN 1 (nivel 2)" ping_pc pc1 10.0.1.30
comprova_no "aislamiento: pc5 (puerto de la VLAN 2) NO llega a 10.0.1.1" ping_pc pc5 10.0.1.1
comprova_no "aislamiento: pc5 NO ve a pc1 aunque tenga IP de la VLAN 1" ping_pc pc5 10.0.1.10

######################################################################
seccio "7b. Bridge (LAN → Bridge)"
######################################################################
br=$(cli lan bridge estat)
comprova "bridge estado: activo con vlan_filtering" bash -c "grep -qx 'actiu|1' <<< \"$br\" && grep -qx 'vlan_filtering|1' <<< \"$br\""
comprova "bridge estado: STP y memoria MAC de bridge.conf (0 / 300 s)" bash -c "grep -qx 'stp|0' <<< \"$br\" && grep -qx 'ageing|300' <<< \"$br\""
comprova "bridge puertos: port1 en forwarding" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
comprova "bridge puertos: wan0 no está" bash -c "! grep -q '^wan0|' <<< \"$(cli lan bridge ports)\""
comprova "bridge interfaces: br0.1 con 10.0.1.1/24" grep -q '^br0.1|1|10.0.1.1/24|' <<< "$(cli lan bridge interficies)"
mac_pc1=$(pc pc1 cat /sys/class/net/eth0/address)
mac_pc3=$(pc pc3 cat /sys/class/net/eth0/address)
fdb=$(cli lan bridge fdb)
comprova "tabla MAC: pc1 en port1, VLAN 1, con IP 10.0.1.10" grep -qx "$mac_pc1|port1|1|10.0.1.10" <<< "$fdb"
comprova "tabla MAC: pc3 (trunk) aparece en port3 en la VLAN 10" grep -q "^$mac_pc3|port3|10|" <<< "$fdb"
comprova "configurar: STP 2 rechazado" grep -qi error <<< "$(cli lan bridge configurar 2 300)"
comprova "configurar: memoria 5 s rechazada" grep -qi error <<< "$(cli lan bridge configurar 0 5)"
comprova "configurar: memoria 'abc' rechazada" grep -qi error <<< "$(cli lan bridge configurar 0 abc)"
comprova "configurar: inyección rechazada" grep -qi error <<< "$(cli 'lan bridge configurar 0;id 300')"
comprova "bridge.conf intacto después de los errores" grep -qx 'BRIDGE_AGEING=300' /usr/local/DVelazquez/scripts/lan/bridge.conf
html=$(web lan/lan_bridge.cgi)
comprova "página Bridge: esquema con br0 activo" grep -q 'class="topo-bus"' <<< "$html"
comprova "página Bridge: una interfaz por VLAN" test "$(grep -cE 'class="topo-if( is-off)?"' <<< "$html")" -eq "$(cli lan configurar vlan mostrar | grep -c '|')"
comprova "página Bridge: port1 Forwarding" grep -q 'class="port is-F' <<< "$html"
comprova "página Bridge: MAC de pc1 en la tabla" grep -q "$mac_pc1" <<< "$html"
comprova "menú LAN: entrada Bridge" grep -q 'lan_bridge.cgi' <<< "$(web lan/lan-menu.cgi)"
r=$(web_post lan/lan_bridge.cgi "accio=desar&stp=1&ageing=120")
comprova "web: guardar STP activado y 120 s (303)" grep -q "^303 .*ok=desat" <<< "$r"
br=$(cli lan bridge estat)
comprova "aplicado en vivo: STP activo y memoria 120 s" bash -c "grep -qx 'stp|1' <<< \"$br\" && grep -qx 'ageing|120' <<< \"$br\""
comprova "web: memoria 5 s rechazada" grep -q "msg-error" <<< "$(web_post_html lan/lan_bridge.cgi 'accio=desar&stp=0&ageing=5')"
comprova "web: POST sin origen rechazado" grep -q "origen no válido" <<< "$(curl -s -b "$(sessio "$AUTH")" --data 'accio=buidar' "$WEB/lan/lan_bridge.cgi")"
web_post lan/lan_bridge.cgi "accio=desar&stp=0&ageing=300" >/dev/null
comprova "STP desactivado: port1 vuelve a forwarding" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
comprova "después del STP pc1 vuelve a llegar a 10.0.1.1" ping_pc pc1 10.0.1.1
r=$(web_post lan/lan_bridge.cgi "accio=buidar")
comprova "web: vaciar tabla MAC (303)" grep -q "^303 .*ok=buidat" <<< "$r"
comprova "tabla MAC vaciada: pc1 ya no está" bash -c "! grep -q '$mac_pc1' <<< \"$(cli lan bridge fdb)\""

######################################################################
seccio "7c. Bridge automático y menú LAN (LAN / Switch / Acciones)"
######################################################################
barra=$(web main/index-admin.cgi)
comprova_no "barra superior: ya no hay pestaña SWITCH (está dentro de LAN)" bash -c "grep -qE '>SWITCH<|switchMenu' <<< \"\$1\"" _ "$barra"
comprova "barra superior: pestaña LAN" grep -q ">LAN</button>" <<< "$barra"
menu_lan=$(web lan/lan-menu.cgi)
comprova "menú LAN: secciones LAN, Switch y Acciones, en este orden" test "$(grep -o 'nav-title">[^<]*' <<< "$menu_lan" | cut -d'>' -f2 | tr '\n' ' ')" = "LAN Switch Acciones "
comprova "menú LAN: sección LAN con Estado, VLANs y Bridge" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'nav-grup-bridge.*>LAN<.*lan.cgi\?comand=estat.*lan_configurar_vlan.cgi.*lan_bridge.cgi.*nav-grup-fisic'" _ "$menu_lan"
comprova "menú LAN: sección Switch (puertos físicos) con Puertos y DHCP justo después de Bridge; Acciones por POST" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'lan_bridge.cgi.*nav-grup-fisic.*>Switch<.*lan_configurar_bridge.cgi.*lan_dhcp.cgi.*>Acciones<.*method=\"post\" action=\"/dvelazquez/lan/lan.cgi\".*name=\"comand\" value=\"iniciar\".*value=\"aturar\".*value=\"reiniciar\"'" _ "$menu_lan"
comprova "páginas de puertos físicos y de interfaces bridge marcadas" bash -c "grep -q 'tipus-fisic' <<< \"\$1\" && grep -q 'tipus-bridge' <<< \"\$2\"" _ "$(web lan/lan_configurar_bridge.cgi)" "$(web lan/lan_bridge.cgi)"

# Un puerto que no se ha configurado nunca se queda FUERA del bridge (sin configurar)
fila4=$(sqlite3 "$DVELAZQUEZ/scripts/bd/dvelazquez.db" "SELECT vlan_untag, vlans_tag FROM bridge_ports WHERE interface='port4'")
sqlite3 "$DVELAZQUEZ/scripts/bd/dvelazquez.db" "DELETE FROM bridge_ports WHERE interface='port4'"
comprova "puerto sin configurar: sin VLANs y sin bridge (sin configurar)" grep -q "^port4|lan|.*|0|0|$" <<< "$(cli lan configurar bridge mostrar ports)"
r=$(cli lan reiniciar 2>&1)
comprova "al iniciar la LAN el puerto sin configurar NO entra en br0" bash -c "! ip link show port4 | grep -q 'master br0'"
comprova "... y lan iniciar avisa de que está sin configurar" grep -q "port4 sin configurar" <<< "$r"
comprova "la VLAN 1 es la subinterfaz br0.1 con su puerta de enlace" bash -c "ip -4 addr show dev br0.1 | grep -q '10.0.1.1/24'"
# Sacado del bridge a propósito (sin ninguna VLAN): se queda fuera
cli lan configurar bridge establir port4 0 0 >/dev/null
comprova "puerto sin VLANs: se guarda como 0|0" grep -q "^port4|lan|.*|0|0|br0$" <<< "$(cli lan configurar bridge mostrar ports)"
cli lan reiniciar >/dev/null 2>&1
comprova "puerto sin VLANs: fuera del bridge" bash -c "! ip link show port4 | grep -q 'master br0'"
IFS='|' read -r u4 t4 <<< "$fila4"
cli lan configurar bridge establir port4 "${u4:-0}" "${t4:-0}" >/dev/null
cli lan reiniciar >/dev/null 2>&1
espera_ping pc4 10.0.10.1
comprova "port4 vuelve a su configuración (pc4 llega a 10.0.10.1)" ping_pc pc4 10.0.10.1

######################################################################
seccio "7d. Varios bridges: interfaces de bridge independientes (LAN → Bridge)"
######################################################################
BDJ="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
fila4=$(sqlite3 "$BDJ" "SELECT vlan_untag, vlans_tag, bridge FROM bridge_ports WHERE interface='port4'")
cli lan configurar vlan esborrar br1.10 >/dev/null 2>&1
cli lan configurar vlan esborrar br1.20 >/dev/null 2>&1

# Migración de una base de datos de una versión anterior (sin bridge, DHCP por VID)
dir_mig=$(mktemp -d)
sqlite3 "$dir_mig/vella.db" "
CREATE TABLE lan (id INTEGER PRIMARY KEY AUTOINCREMENT, ip_xarxa TEXT NOT NULL UNIQUE, ip_gateway TEXT NOT NULL, if_lan TEXT NOT NULL UNIQUE);
CREATE TABLE vlan (id INTEGER PRIMARY KEY AUTOINCREMENT, vid INTEGER NOT NULL UNIQUE, nom TEXT NOT NULL, lan_id INTEGER NOT NULL UNIQUE, FOREIGN KEY(lan_id) REFERENCES lan(id) ON DELETE CASCADE);
CREATE TABLE bridge_ports (interface TEXT PRIMARY KEY, vlan_untag INTEGER DEFAULT '0', vlans_tag TEXT DEFAULT '0');
CREATE TABLE dhcp (vid INTEGER PRIMARY KEY, actiu INTEGER NOT NULL DEFAULT 0, inici TEXT NOT NULL, fi TEXT NOT NULL, hores INTEGER NOT NULL DEFAULT 12, dns TEXT NOT NULL DEFAULT '1.1.1.1,8.8.8.8');
INSERT INTO lan VALUES (1,'10.0.1.0/24','10.0.1.1/24','br0.1'),(2,'10.0.2.0/24','10.0.2.1/24','br0.2'),(3,'10.0.10.0/24','10.0.10.1/24','br0.10');
INSERT INTO vlan VALUES (1,1,'Admin',1),(2,2,'DMZ',2),(3,10,'Convidats',3);
INSERT INTO bridge_ports VALUES ('port4',10,'0');
INSERT INTO dhcp VALUES (10,1,'10.0.10.100','10.0.10.150',12,'1.1.1.1');"
DIR_BD="$dir_mig" BD=vella.db bash -c "source '$DVELAZQUEZ/scripts/bd/lan_bd'; fnc_lan_inici_bd; fnc_lan_inici_bd"
comprova "migración: las VLANs quedan en br0" test "$(sqlite3 "$dir_mig/vella.db" 'SELECT group_concat(bridge || "." || vid) FROM vlan ORDER BY vid')" = "br0.1,br0.2,br0.10"
comprova "migración: el puerto queda en br0" test "$(sqlite3 "$dir_mig/vella.db" "SELECT vlan_untag || '|' || bridge FROM bridge_ports")" = "10|br0"
comprova "migración: el DHCP pasa a ir por interfaz (br0.10)" test "$(sqlite3 "$dir_mig/vella.db" 'SELECT iface || "|" || inici FROM dhcp')" = "br0.10|10.0.10.100"
comprova "migración: ya se puede repetir la VLAN 10 en br1" sqlite3 "$dir_mig/vella.db" "INSERT INTO lan (ip_xarxa, ip_gateway, if_lan) VALUES ('10.0.110.0/24','10.0.110.1/24','br1.10'); INSERT INTO vlan (vid, nom, lan_id, bridge) SELECT 10, 'Otra', id, 'br1' FROM lan WHERE if_lan='br1.10';"
rm -rf "$dir_mig"

# Validaciones de la CLI
comprova "editar: la VLAN 10 ya está en br0" grep -q "ya está en br0" <<< "$(cli lan configurar vlan editar nova br0 10 Lab 10.0.99.1/24)"
comprova "editar: bridge 'brX' rechazado" grep -q "bridge no válido" <<< "$(cli lan configurar vlan editar nova brX 10 Lab 10.0.99.1/24)"
comprova "editar: IP de red (10.0.110.0/24) rechazada" grep -q "dirección de red" <<< "$(cli lan configurar vlan editar nova br1 10 Lab 10.0.110.0/24)"
comprova "editar: CIDR /31 rechazado" grep -q "CIDR" <<< "$(cli lan configurar vlan editar nova br1 10 Lab 10.0.110.1/31)"
comprova "editar: red de otra interfaz rechazada" grep -q "ya la usa br0.1" <<< "$(cli lan configurar vlan editar nova br1 10 Lab 10.0.1.5/24)"
comprova "editar: Admin (br0.1) no puede cambiar de bridge" grep -q "protegida" <<< "$(cli lan configurar vlan editar br0.1 br1 1 Admin 10.0.1.1/24)"
comprova "borrar: Admin (br0.1) protegida" grep -q "protegida" <<< "$(cli lan configurar vlan esborrar br0.1)"
comprova "interfaz con inyección rechazada" grep -qE "VID no válido|caracteres no permitidos" <<< "$(cli "lan configurar vlan esborrar br1.10';DROP")"

# Web: crear br1.10 (misma VLAN 10 que br0, otra red) con port4 untagged en un bridge nuevo
r=$(web_post lan/lan_bridge.cgi "accio=iface_desar&iface=&nom=Lab&bridge=nou&bridge_nou=br1&vid=10&ip=10.0.110.1&cidr=24&p_port1=N&p_port2=N&p_port3=N&p_port4=U&p_port5=N")
comprova "web: crear interfaz br1.10 (303)" grep -q "^303 .*ok=iface" <<< "$r"
comprova "br1.10 guardada (red calculada 10.0.110.0/24)" grep -qx "Lab|10|10.0.110.0/24|10.0.110.1/24|br1" <<< "$(cli lan configurar vlan mostrar)"
comprova "la VLAN 10 de br0 sigue igual" grep -qx "Convidats|10|10.0.10.0/24|10.0.10.1/24|br0" <<< "$(cli lan configurar vlan mostrar)"
comprova "port4 se mueve a br1 (untagged 10)" grep -q "^port4|lan|.*|10|0|br1$" <<< "$(cli lan configurar bridge mostrar ports)"
r=$(web_post_html lan/lan_bridge.cgi "accio=iface_desar&iface=&nom=Dup&bridge=br1&vid=10&ip=10.0.111.1&cidr=24")
# Las páginas grandes (más de 128 KB) no caben en un argumento de bash -c: se miran con funciones
conte() { local t="$1" p; shift; for p in "$@"; do grep -qF -- "$p" <<< "$t" || return 1; done; }
comprova "web: repetir br1.10 da error y deja el editor abierto" conte "$r" 'ya está en br1' '<details class="if-ed" id="ed-nova" open>'
cli lan dhcp guardar br1.10 1 10.0.110.100 10.0.110.110 1 1.1.1.1 >/dev/null
cli lan reiniciar >/dev/null 2>&1
comprova "lan iniciar: crea br1 con vlan_filtering" test "$(cat /sys/class/net/br1/bridge/vlan_filtering 2>/dev/null)" = 1
comprova "lan iniciar: br1.10 con 10.0.110.1/24" bash -c "ip -4 addr show dev br1.10 | grep -q '10.0.110.1/24'"
comprova "lan iniciar: port4 en br1 (no en br0)" bash -c "ip link show port4 | grep -q 'master br1'"
comprova "lan iniciar: port4 sin etiquetar en la VLAN 10 de br1" bash -c "bridge vlan show dev port4 | grep -qE '\s10 PVID Egress Untagged'"
comprova "bridge estat: lista los dos bridges" grep -qx "bridges|br0,br1" <<< "$(cli lan bridge estat)"
comprova "bridge interficies: br1.10" grep -q "^br1.10|10|10.0.110.1/24|" <<< "$(cli lan bridge interficies)"
comprova "DHCP: sirve también en br1.10" grep -qx "interface=br1.10" /run/dvelazquez/dhcp.conf
# Misma VLAN 10, otro bridge: a nivel 2 son redes distintas
pc pc4 ip -4 addr flush dev eth0
pc pc4 ip addr add 10.0.10.41/24 dev eth0
comprova_no "aislamiento: pc4 (VLAN 10 de br1) NO ve a pc3 (VLAN 10 de br0)" ping_pc pc4 10.0.10.30
ip4b=$(dhcp_pc pc4 eth0)
comprova "pc4 (br1, VLAN 10) recibe IP de 10.0.110.100-110 ($ip4b)" grep -qE '^10\.0\.110\.1(0[0-9]|10)/24$' <<< "$ip4b"
comprova "pc4 llega a su puerta de enlace en br1 (10.0.110.1)" ping_pc pc4 10.0.110.1
html=$(web lan/lan_bridge.cgi)
br_topo() { conte "$1" 'id="topo-br0"' 'id="topo-br1"' && [ "$(grep -c 'class="topo-bus"' <<< "$1")" -eq 2 ]; }
br_editors() { [ "$(grep -c '<details class="if-ed"' <<< "$1")" -eq $(($2 + 1)) ] && conte "$1" 'Añadir interfaz bridge'; }
br_admin() { ! grep -q 'id="br-br0_1"' <<< "$1" && conte "$1" 'id="br-br1_10"'; }
comprova "página Bridge: un esquema por bridge (br0 y br1)" br_topo "$html"
n_if=$(cli lan configurar vlan mostrar | grep -c '|')
comprova "página Bridge: un editor por interfaz ($n_if) y el de añadir" br_editors "$html" "$n_if"
comprova "página Bridge: Admin protegida (sin selector de bridge)" br_admin "$html"
comprova "Switch → Puertos: columna Bridge con br1" grep -q '<td class="mono">br1</td>' <<< "$(web lan/lan_configurar_bridge.cgi)"
comprova "editor de puerto: selector de bridge" grep -q 'data-filtra-bridge' <<< "$(web lan/lan_modificar_bridge.cgi?interface=port4)"
comprova "DHCP: tarjeta de br1.10" grep -q 'id="if-br1_10"' <<< "$(web lan/lan_dhcp.cgi)"

# Web: editar br1.10 -> VLAN 20, IP 10.0.120.1/25 (se renombra con su DHCP)
r=$(web_post lan/lan_bridge.cgi "accio=iface_desar&iface=br1.10&nom=Lab2&bridge=br1&vid=20&ip=10.0.120.1&cidr=25&p_port1=N&p_port2=N&p_port3=N&p_port4=U&p_port5=N")
comprova "web: editar br1.10 -> br1.20 (303)" grep -q "^303 .*ok=iface&iface=br1.20" <<< "$r"
comprova "br1.20: nombre, VLAN, IP y CIDR nuevos" grep -qx "Lab2|20|10.0.120.0/25|10.0.120.1/25|br1" <<< "$(cli lan configurar vlan mostrar)"
comprova "port4: untagged en la VLAN 20 de br1" grep -q "^port4|lan|.*|20|0|br1$" <<< "$(cli lan configurar bridge mostrar ports)"
comprova "el DHCP pasa a br1.20 con un rango que cabe en la red nueva" grep -qE "^br1\.20\|1\|10\.0\.120\." <<< "$(cli lan dhcp mostrar)"
# Marcar el puerto en una interfaz de br0 lo devuelve a br0
cli lan configurar vlan ports br0.10 port4:U >/dev/null
comprova "vlan ports br0.10 port4:U devuelve port4 a br0" grep -q "^port4|lan|.*|10|0|br0$" <<< "$(cli lan configurar bridge mostrar ports)"
r=$(web_post lan/lan_bridge.cgi "accio=iface_esborrar&iface=br1.20")
comprova "web: borrar br1.20 (303)" grep -q "^303 .*ok=esborrada" <<< "$r"
comprova "borrar br1.20 borra su DHCP" test -z "$(sqlite3 "$BDJ" "SELECT iface FROM dhcp WHERE iface LIKE 'br1.%'")"
cli lan reiniciar >/dev/null 2>&1
comprova "sin interfaces ni puertos, br1 ya no se crea" bash -c "! ip link show br1 2>/dev/null"

# Se deja port4 como estaba
IFS='|' read -r u4 t4 b4 <<< "$fila4"
if [ -n "$fila4" ]; then
	cli lan configurar bridge establir port4 "${u4:-0}" "${t4:-0}" "${b4:-br0}" >/dev/null
else
	sqlite3 "$BDJ" "DELETE FROM bridge_ports WHERE interface='port4'"
fi
pc pc4 ip -4 addr flush dev eth0
pc pc4 ip addr add 10.0.10.40/24 dev eth0; pc pc4 ip route replace default via 10.0.10.1
cli lan reiniciar >/dev/null 2>&1
comprova "port4 vuelve a br0 (pc4 llega a 10.0.10.1)" ping_pc pc4 10.0.10.1

######################################################################
seccio "8. Enrutamiento y NAT"
######################################################################
comprova_no "sin enrutar: pc1 NO llega a Internet (203.0.113.1)" ping_pc pc1 203.0.113.1
cli enrutar iniciar >/dev/null 2>&1
comprova "estado enrutar: ACTIVAT" test "$(cli enrutar estat)" = ACTIVAT
comprova "pc1 (VLAN 1) llega a Internet con NAT" ping_pc pc1 203.0.113.1
comprova "pc4 (VLAN 10) llega a Internet con NAT" ping_pc pc4 203.0.113.1
comprova "pc1 → pc2 entre VLANs (enrutado)" ping_pc pc1 10.0.2.20
comprova "regla MASQUERADE en wan0" iptables -t nat -C POSTROUTING -o wan0 -m comment --comment dvelazquez-nat -j MASQUERADE
# La respuesta vuelve a la IP de la WAN: se leen las IPs reales de pc1 y de wan0
ip_pc1=$(pc pc1 ip -4 -o addr show dev eth0 | awk '{print $4}' | cut -d/ -f1 | head -n 1)
ip_wan0=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | cut -d/ -f1 | head -n 1)
ping_pc pc1 203.0.113.1 >/dev/null 2>&1
comprova "el NAT traduce el origen a la IP de la WAN ($ip_pc1 → $ip_wan0)" grep -qF "src=$ip_pc1 dst=203.0.113.1 " /proc/net/nf_conntrack
grep "dst=203.0.113.1 " /proc/net/nf_conntrack | grep -qF "src=203.0.113.1 dst=$ip_wan0 " || { echo "pc1=$ip_pc1 wan0=$ip_wan0"; grep "203.0.113" /proc/net/nf_conntrack; } > /tmp/proves-nat.txt
comprova "conntrack: la respuesta vuelve a la IP de la WAN ($ip_wan0)" bash -c "grep -F 'src=$ip_pc1 dst=203.0.113.1 ' /proc/net/nf_conntrack | grep -qF 'src=203.0.113.1 dst=$ip_wan0 '"
comprova "enrutar estado detalle: nat|1" grep -qx 'nat|1' <<< "$(cli enrutar estat detall)"
comprova "la página Enrutar muestra MASQUERADE activo" grep -q 'MASQUERADE</span><span class="badge badge-ok"' <<< "$(web enrutar/enrutar.cgi)"
comprova "enrutar iniciar dos veces: 'Ya está activo'" grep -q "Ya está activo" <<< "$(cli enrutar iniciar)"
comprova "una sola regla MASQUERADE" test "$(iptables -t nat -S POSTROUTING | grep -c MASQUERADE)" = 1
comprova "el panel muestra los 3 módulos activos" test "$(web main/estat.cgi | grep -c 'badge-ok')" -ge 3

######################################################################
seccio "8b. Servidor DHCP (LAN → DHCP)"
######################################################################
# pc5 está en port5: VLAN 2 (DMZ) untagged y VLAN 10 tagged
pc pc5 ip -4 addr flush dev eth0
# Se parte de ningún DHCP configurado
sqlite3 "$DVELAZQUEZ/scripts/bd/dvelazquez.db" "DELETE FROM dhcp; DELETE FROM dhcp_reserva;"
cli lan dhcp aplicar >/dev/null
pg=$(web lan/lan_dhcp.cgi)
comprova "página DHCP: una tarjeta por VLAN (1, 2, 10)" bash -c "grep -q 'id=\"if-br0_1\"' <<< \"\$1\" && grep -q 'id=\"if-br0_2\"' <<< \"\$1\" && grep -q 'id=\"if-br0_10\"' <<< \"\$1\"" _ "$pg"
comprova "página DHCP: dice qué puertos reciben IP (VLAN 2: puertos 3 y 6 del frontal)" grep -q 'Reciben IP los puertos <b>3, 6</b> (untagged)' <<< "$pg"
comprova "menú LAN (sección Switch) con la entrada DHCP" grep -q 'lan_dhcp.cgi' <<< "$(web lan/lan-menu.cgi)"
comprova "rango por defecto .100 - .200" grep -qx 'br0.2|0|10.0.2.100|10.0.2.200|12|1.1.1.1,8.8.8.8' <<< "$(cli lan dhcp mostrar)"
comprova "sin ninguna VLAN activada no hay servidor" bash -c "! systemctl is-active --quiet dvelazquez-dhcp"
comprova "rango fuera de la red rechazado" grep -q "dentro de la red" <<< "$(cli lan dhcp guardar 2 1 10.0.3.100 10.0.3.150 12 1.1.1.1)"
comprova "rango con la puerta de enlace rechazado" grep -q "puerta de enlace" <<< "$(cli lan dhcp guardar 2 1 10.0.2.1 10.0.2.50 12 1.1.1.1)"
comprova "rango al revés rechazado" grep -q "menor o igual" <<< "$(cli lan dhcp guardar 2 1 10.0.2.150 10.0.2.100 12 1.1.1.1)"
comprova "broadcast en el rango rechazado" grep -q "dentro de la red" <<< "$(cli lan dhcp guardar 2 1 10.0.2.100 10.0.2.255 12 1.1.1.1)"
comprova "DNS con órdenes rechazado" grep -qE "DNS no válidos|caracteres no permitidos" <<< "$(cli 'lan dhcp guardar 2 1 10.0.2.100 10.0.2.150 12 1.1.1.1;reboot')"
comprova "duración 0 rechazada" grep -q "duración" <<< "$(cli lan dhcp guardar 2 1 10.0.2.100 10.0.2.150 0 1.1.1.1)"
comprova "VLAN inexistente rechazada" grep -q "no existe" <<< "$(cli lan dhcp guardar 77 1 10.0.2.100 10.0.2.150 12 1.1.1.1)"
r=$(web_post_html lan/lan_dhcp.cgi "accio=desar&vid=2&actiu=1&inici=10.0.3.100&fi=10.0.3.150&hores=12&dns=1.1.1.1")
comprova "web: rango erróneo muestra el error" grep -q "dentro de la red" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" --data "accio=desar&vid=2&actiu=1&inici=10.0.2.100&fi=10.0.2.150&hores=12&dns=1.1.1.1" "$WEB/lan/lan_dhcp.cgi")
comprova "web: POST sin origen rechazado (CSRF)" grep -q "origen no válido" <<< "$r"
r=$(web_post lan/lan_dhcp.cgi "accio=desar&vid=2&actiu=1&inici=10.0.2.100&fi=10.0.2.150&hores=12&dns=1.1.1.1%2C8.8.8.8")
comprova "web: activar DHCP en la DMZ (303)" grep -q "^303 .*ok=desat" <<< "$r"
comprova "servidor DHCP activo (unidad dvelazquez-dhcp)" systemctl is-active --quiet dvelazquez-dhcp
comprova "solo sirve a las VLANs activadas" bash -c "grep -qx 'interface=br0.2' /run/dvelazquez/dhcp.conf && ! grep -qx 'interface=br0.1' /run/dvelazquez/dhcp.conf"
ip5=$(dhcp_pc pc5 eth0)
comprova "pc5 (port5, VLAN 2 untagged) recibe IP del rango ($ip5)" grep -qE '^10\.0\.2\.(1[0-4][0-9]|150)/24$' <<< "$ip5"
comprova "pc5 recibe la puerta de enlace 10.0.2.1" grep -q "default via 10.0.2.1" <<< "$(pc pc5 ip -4 route)"
comprova "pc5 llega a la puerta de enlace y a Internet" bash -c "ip netns exec pc5 ping -c1 -W2 10.0.2.1 && ip netns exec pc5 ping -c1 -W2 203.0.113.1"
pc pc5 ip link add link eth0 name eth0.10 type vlan id 10; pc pc5 ip link set eth0.10 up
comprova "VLAN 10 sin DHCP: pc5 (tagged 10) no recibe IP" test -z "$(dhcp_pc pc5 eth0.10)"
cli lan dhcp guardar 10 1 10.0.10.200 10.0.10.210 1 9.9.9.9 >/dev/null
ip5t=$(dhcp_pc pc5 eth0.10)
comprova "pc5 por la VLAN 10 tagged (trunk) recibe 10.0.10.200-210 ($ip5t)" grep -qE '^10\.0\.10\.2(0[0-9]|10)/24$' <<< "$ip5t"
M5=$(pc pc5 cat /sys/class/net/eth0/address)
conc=$(cli lan dhcp concessions)
comprova "concesiones: pc5 en port5, interfaz br0.2" grep -q "^$M5|${ip5%/*}||[0-9]*|br0.2|port5$" <<< "$conc"
comprova "web: lista el equipo con el botón Fijar IP" bash -c "grep -q '$M5' <<< \"\$1\" && grep -q 'Fijar IP' <<< \"\$1\"" _ "$(web lan/lan_dhcp.cgi)"
comprova "reserva: IP de la puerta de enlace rechazada" grep -q "puerta de enlace" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 10.0.2.1)"
comprova "reserva: IP de ninguna VLAN rechazada" grep -q "no pertenece a ninguna VLAN" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 192.168.50.5)"
comprova "reserva: MAC no válida rechazada" grep -q "MAC no válida" <<< "$(cli "lan dhcp reservar 02:00:00:00:00:0z 10.0.2.60")"
r=$(web_post lan/lan_dhcp.cgi "accio=reservar&mac=$M5&ip=10.0.2.50&nom=pc5")
comprova "web: reservar 10.0.2.50 para pc5 (303)" grep -q "^303 .*ok=reservat" <<< "$r"
comprova "reserva: la misma IP para otra MAC rechazada" grep -q "ya está reservada" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 10.0.2.50)"
comprova "pc5 recibe la IP reservada 10.0.2.50" test "$(dhcp_pc pc5 eth0)" = "10.0.2.50/24"
comprova "web: la reserva sale en la lista" grep -q "10.0.2.50" <<< "$(web lan/lan_dhcp.cgi)"
comprova "el panel muestra el DHCP activo" grep -q "Activo · 2 VLAN" <<< "$(web main/estat.cgi)"
cli lan configurar vlan guardar 31 Temp 10.0.31.0/24 10.0.31.1/24 >/dev/null
cli lan dhcp guardar 31 1 10.0.31.100 10.0.31.110 12 1.1.1.1 >/dev/null
comprova "VLAN nueva (sin interfaz hasta reiniciar): el servidor sigue activo" systemctl is-active --quiet dvelazquez-dhcp
cli lan configurar vlan esborrar 31 >/dev/null
comprova "borrar la VLAN borra su DHCP" test -z "$(sqlite3 "$DVELAZQUEZ/scripts/bd/dvelazquez.db" "SELECT iface FROM dhcp WHERE iface='br0.31'")"
cli lan reiniciar >/dev/null 2>&1
comprova "lan reiniciar: el DHCP vuelve a arrancar" systemctl is-active --quiet dvelazquez-dhcp
systemctl restart dvelazquez_srv; sleep 1
comprova "reiniciar dvelazquez_srv no detiene el DHCP" systemctl is-active --quiet dvelazquez-dhcp
comprova "reiniciar dvelazquez_srv no mata el dhcpcd de la WAN" pgrep -f "dhcpcd.*wan0"
r=$(web_post lan/lan_dhcp.cgi "accio=alliberar&mac=$M5")
comprova "web: borrar la reserva (303)" grep -q "^303 .*ok=alliberat" <<< "$r"
comprova "reserva borrada" test -z "$(cli lan dhcp reserves)"
comprova "DEBUG-LOG: registra el arranque del DHCP (systemd-run)" grep -q "systemd-run.*dvelazquez-dhcp" /var/log/dvelazquez/debug.log

######################################################################
seccio "8c. Guardar Config (configuración de arranque)"
######################################################################
# La configuración guardada del router se aparta y se devuelve al final
CONFIG_GUARDADA=/etc/dvelazquez/config
COPIA_CONFIG=$(mktemp -d)
[ -d "$CONFIG_GUARDADA" ] && cp -a "$CONFIG_GUARDADA" "$COPIA_CONFIG/usuari"
espera_wan() { local i; for i in $(seq 1 15); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && return 0; sleep 2; done; return 1; }
vlans() { cli lan configurar vlan mostrar | cut -d'|' -f2 | sort -n | tr '\n' ' '; }

comprova "servicio de arranque dvelazquez-arranque habilitado" test "$(systemctl is-enabled dvelazquez-arranque)" = enabled
comprova "detener dvelazquez-arranque no mata los demonios que ha lanzado (KillMode=process)" test "$(systemctl show -p KillMode --value dvelazquez-arranque)" = process
comprova "barra superior: botón Guardar Config a la izquierda del menú" bash -c "grep -q 'Guardar Config' <<< \"\$1\" && [ \$(grep -n 'id=\"desa-config\"' <<< \"\$1\" | head -1 | cut -d: -f1) -lt \$(grep -n 'class=\"compte-boto\"' <<< \"\$1\" | head -1 | cut -d: -f1) ]" _ "$(web main/index-admin.cgi)"
comprova "config guardar" grep -q "^OK Configuración guardada" <<< "$(cli config guardar)"
comprova "recién guardada: sin cambios pendientes" grep -qx 'canvis|0' <<< "$(cli config estat)"
comprova "guarda qué módulos están en marcha" grep -qx 'moduls|wan=1 lan=1 enrutar=1' <<< "$(cli config estat)"
comprova "carpeta guardada solo para root (700)" test "$(stat -c %a $CONFIG_GUARDADA)" = 700
comprova "web: sin cambios, el botón no avisa" grep -q 'class="desa-config"' <<< "$(web main/index-admin.cgi)"
cli lan configurar vlan guardar 40 Guardada 10.0.40.0/24 10.0.40.1/24 >/dev/null
comprova "un cambio (VLAN 40) queda pendiente de guardar" grep -qx 'canvis|1' <<< "$(cli config estat)"
comprova "web: el botón avisa de cambios sin guardar" grep -q 'class="desa-config pendent"' <<< "$(web main/index-admin.cgi)"
comprova "panel: aviso de cambios sin guardar" grep -q "Hay cambios sin guardar" <<< "$(web main/estat.cgi)"
r=$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio "$AUTH")" --data accio=guardar "$WEB/config/config.cgi")
comprova "web: guardar sin origen rechazado (CSRF, 403)" test "$r" = 403
r=$(web_post_html config/config.cgi "accio=guardar")
comprova "web: Guardar Config" grep -q "^OK Configuración guardada" <<< "$r"
comprova "web: guardada, el botón ya no avisa" grep -q 'class="desa-config"' <<< "$(web main/index-admin.cgi)"
comprova_no "panel: sin aviso después de guardar" grep -q "Hay cambios sin guardar" <<< "$(web main/estat.cgi)"
comprova "web: estado para el botón (GET)" grep -qx 'canvis|0' <<< "$(web config/config.cgi)"
cli lan bridge configurar 0 200 >/dev/null; cli lan bridge configurar 0 300 >/dev/null
comprova "deshacer un cambio no deja cambios pendientes" grep -qx 'canvis|0' <<< "$(cli config estat)"
cli lan configurar vlan guardar 41 SinGuardar 10.0.41.0/24 10.0.41.1/24 >/dev/null
cli lan bridge configurar 1 120 >/dev/null
systemctl restart dvelazquez_srv; sleep 1
comprova "reiniciar dvelazquez_srv no carga la configuración guardada (VLAN 41 sigue)" grep -q " 41 " <<< " $(vlans)"

# Reinicio del PC: lo que hace dvelazquez-arranque.service al encender
r=$(cli config arrencar)
comprova "arranque: carga la configuración guardada" grep -q "^Cargando la configuración guardada" <<< "$r"
comprova "arranque: el cambio sin guardar (VLAN 41) se pierde" bash -c "! grep -q ' 41 ' <<< \" \$1\"" _ "$(vlans)"
comprova "arranque: el cambio guardado (VLAN 40) se mantiene" grep -q " 40 " <<< " $(vlans)"
comprova "arranque: bridge.conf vuelve al guardado (300 s)" grep -qx 'BRIDGE_AGEING=300' /usr/local/DVelazquez/scripts/lan/bridge.conf
comprova "arranque: LAN en marcha" test "$(cli lan estat | head -1)" = ACTIVAT
comprova "arranque: ENRUTAR en marcha" test "$(cli enrutar estat | head -1)" = ACTIVAT
comprova "arranque: WAN en marcha" espera_wan
comprova "arranque: el DHCP vuelve a funcionar" systemctl is-active --quiet dvelazquez-dhcp
comprova "arranque: pc1 llega a Internet" ping_pc pc1 203.0.113.1
comprova "arranque: sin cambios pendientes" grep -qx 'canvis|0' <<< "$(cli config estat)"
comprova "DEBUG-LOG: registra el arranque" bash -c "cat /var/log/dvelazquez/debug.log.1 /var/log/dvelazquez/debug.log 2>/dev/null | grep -q '|REQ|.*|config arrencar'"

# Sin nada guardado: configuración por defecto
cp -a "$CONFIG_GUARDADA" "$COPIA_CONFIG/proves"
rm -rf "$CONFIG_GUARDADA"
comprova "sin configuración guardada: guardada|0" grep -qx 'guardada|0' <<< "$(cli config estat)"
comprova "panel: avisa de que no hay nada guardado" grep -q "No hay ninguna configuración guardada" <<< "$(web main/estat.cgi)"
# Direcciones de los PCs del laboratorio: el DHCP de fábrica las cambia y
# después se dejan como estaban para las pruebas siguientes
declare -A PC_IPS PC_GW
for n in pc1 pc2 pc3 pc4 pc5; do
	PC_IPS[$n]=$(pc $n ip -4 -o addr show dev eth0 | awk '{print $4}')
	PC_GW[$n]=$(pc $n ip -4 route show default | awk '{print $3; exit}')
done
restaura_pcs() {
	local n a
	for n in pc1 pc2 pc3 pc4 pc5; do
		pc $n ip -4 addr flush dev eth0
		for a in ${PC_IPS[$n]}; do pc $n ip addr add "$a" dev eth0; done
		[ -n "${PC_GW[$n]}" ] && pc $n ip route replace default via "${PC_GW[$n]}" 2>/dev/null
	done
}
xarxa_pc() { dhcp_pc "$1" eth0 | cut -d. -f1-3; }

# Secretos de prueba: arrancar sin configuración guardada no los puede borrar
SEC_PROVA=""
for d in /etc/dvelazquez/alertes /etc/dvelazquez/ddns; do
	[ -e "$d/token" ] || { install -d -m 700 "$d"; echo prova > "$d/token"; chmod 600 "$d/token"; SEC_PROVA+=" $d"; }
done
r=$(cli config arrencar)
comprova "arranque sin guardar: configuración de fábrica" grep -q "configuración de fábrica" <<< "$r"
comprova "arranque sin guardar: no borra los tokens (Telegram, DuckDNS)" test -s /etc/dvelazquez/alertes/token -a -s /etc/dvelazquez/ddns/token
for d in $SEC_PROVA; do rm -rf "$d"; done
comprova "fábrica: VLANs Admins (1), SCADA (2), Camaras (3) y Usuarios (10)" test "$(vlans)" = "1 2 3 10 "
comprova "fábrica: nombres y redes (Admins 10.0.1.x, Usuarios 10.0.10.x, SCADA 10.0.2.x, Camaras 10.0.3.x)" test "$(cli lan configurar vlan mostrar | cut -d'|' -f1-4 | sort | tr '\n' ' ')" = "Admins|1|10.0.1.0/24|10.0.1.1/24 Camaras|3|10.0.3.0/24|10.0.3.1/24 SCADA|2|10.0.2.0/24|10.0.2.1/24 Usuarios|10|10.0.10.0/24|10.0.10.1/24 "
comprova "fábrica: todo en el bridge br0" test "$(cli lan configurar vlan mostrar | cut -d'|' -f5 | sort -u)" = br0
comprova "fábrica: el primer puerto (wan0) es la WAN, por DHCP" bash -c "grep -qx 'WAN_INT=wan0' $DVELAZQUEZ/scripts/wan/wan.conf && grep -qx 'WAN_MODE=dhcp' $DVELAZQUEZ/scripts/wan/wan.conf"
comprova "fábrica: un puerto por VLAN (port1 Admins, port2 Usuarios, port3 SCADA, port4 Camaras) y el que sobra (port5) a Usuarios" test "$(cli lan configurar bridge mostrar ports | awk -F'|' '$2 == "lan" {printf "%s=%s/%s/%s ", $1, $5, $6, $7}')" = "port1=1/0/br0 port2=10/0/br0 port3=2/0/br0 port4=3/0/br0 port5=10/0/br0 "
comprova "fábrica: arranca la LAN" test "$(cli lan estat | head -1)" = ACTIVAT
comprova "fábrica: arranca ENRUTAR" test "$(cli enrutar estat | head -1)" = ACTIVAT
comprova "fábrica: arranca la WAN" espera_wan
comprova "fábrica: la WAN no entra en el bridge" bash -c "! ip link show wan0 | grep -q 'master br0'"
comprova "fábrica: port1 sin etiquetar en la VLAN 1 del bridge" bash -c "bridge vlan show dev port1 | grep -qE '\s1 PVID Egress Untagged'"
comprova "fábrica: DHCP activo en las 4 VLANs" bash -c "systemctl is-active --quiet dvelazquez-dhcp && test \"\$(echo 'lan dhcp mostrar' | nc -U /run/dvelazquez-srv/ordres.sock | awk -F'|' '\$2 == 1' | wc -l)\" = 4"
comprova "fábrica: pc1 (port1) recibe IP de Admins (10.0.1.x)" test "$(xarxa_pc pc1)" = 10.0.1
comprova "fábrica: pc2 (port2) recibe IP de Usuarios (10.0.10.x)" test "$(xarxa_pc pc2)" = 10.0.10
comprova "fábrica: pc3 (port3) recibe IP de SCADA (10.0.2.x)" test "$(xarxa_pc pc3)" = 10.0.2
comprova "fábrica: pc4 (port4) recibe IP de Camaras (10.0.3.x)" test "$(xarxa_pc pc4)" = 10.0.3
comprova "fábrica: pc5 (port5, el que sobra) recibe IP de Usuarios (10.0.10.x)" test "$(xarxa_pc pc5)" = 10.0.10
pc pc2 ip route replace default via 10.0.10.1
comprova "fábrica: pc2 (Usuarios) llega a Internet" ping_pc pc2 203.0.113.1
# Justo después de arrancar, los temporizadores (p. ej. Monitor → Equipos) pueden tardar un poco
for _ in 1 2 3 4 5; do diag_fb=$(cli config diagnosi); grep -qx 'ok|tot|0|Todo correcto' <<< "$diag_fb" && break; sleep 2; done
comprova "fábrica: el diagnóstico no encuentra nada" grep -qx 'ok|tot|0|Todo correcto' <<< "$diag_fb"
grep -qx 'ok|tot|0|Todo correcto' <<< "$diag_fb" || echo "      diagnóstico: $(paste -sd' ' <<< "$diag_fb")"
restaura_pcs

# Se vuelve a la configuración de las pruebas y después a la del router
cp -a "$COPIA_CONFIG/proves" "$CONFIG_GUARDADA"
cli config arrencar >/dev/null
espera_wan
comprova "se recupera la configuración guardada (VLAN 40 y LAN en marcha)" bash -c "grep -q ' 40 ' <<< \" \$1\" && [ \"\$(echo 'lan estat' | nc -U /run/dvelazquez-srv/ordres.sock | head -1)\" = ACTIVAT ]" _ "$(vlans)"
cli lan configurar vlan esborrar 40 >/dev/null
rm -rf "$CONFIG_GUARDADA"
[ -d "$COPIA_CONFIG/usuari" ] && cp -a "$COPIA_CONFIG/usuari" "$CONFIG_GUARDADA"
rm -rf "$COPIA_CONFIG"

######################################################################
seccio "8d. Gestión interna → TFTP y modo oscuro"
######################################################################
barra=$(web main/index-admin.cgi)
comprova "barra superior: pestaña GESTIÓN entre LAN y DEBUG-LOG" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE \">LAN</button>.*>GESTIÓN</button>.*>DEBUG-LOG</button>\"" _ "$barra"
comprova "barra superior: GESTIÓN abre el menú y la página del TFTP" bash -c "grep -q 'gestio/gestio-menu.cgi' <<< \"\$1\" && grep -q 'gestio/gestio_tftp.cgi' <<< \"\$1\"" _ "$barra"
comprova "barra superior: interruptor sol / luna a la izquierda de Guardar Config" bash -c "grep -q 'tema-sol' <<< \"\$1\" && grep -q 'tema-lluna' <<< \"\$1\" && [ \$(grep -n 'id=\"tema-switch\"' <<< \"\$1\" | cut -d: -f1) -lt \$(grep -n 'id=\"desa-config\"' <<< \"\$1\" | cut -d: -f1) ]" _ "$barra"
comprova "modo oscuro: paleta en todas las páginas" grep -q 'html\[data-tema="fosc"\]' <<< "$(web lan/lan_bridge.cgi)"
comprova "modo oscuro: se aplica antes de pintar (localStorage)" grep -q "localStorage.getItem('dvelazquez-tema')" <<< "$(web main/estat.cgi)"
comprova "modo oscuro: también en el login" grep -q "dvelazquez-tema" <<< "$(curl -s "$WEB/login/login.cgi")"
comprova "menú Gestión: TFTP" grep -q 'gestio_tftp.cgi' <<< "$(web gestio/gestio-menu.cgi)"
pg=$(web gestio/gestio_tftp.cgi)
comprova "página TFTP: estado, acceso, archivos, configuración y registro" bash -c "for i in acces fitxers configuracio registre; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done; grep -q 'Gestión interna · TFTP' <<< \"\$1\"" _ "$pg"
comprova "página TFTP: solo VLAN Admin (br0.1)" grep -q "br0.1" <<< "$pg"

# Parámetros (no se guarda nada si no son válidos)
TFTP_CONF="$DVELAZQUEZ/scripts/gestio/tftp.conf"
cp -a "$TFTP_CONF" /tmp/proves-tftp.conf
comprova "TFTP: puerto 67 (DHCP) rechazado" grep -q "^Error: port" <<< "$(cli gestio tftp guardar port=67)"
comprova "TFTP: carpeta /etc rechazada" grep -q "^Error: carpeta" <<< "$(cli gestio tftp guardar carpeta=/etc)"
comprova "TFTP: carpeta con .. rechazada" grep -q "^Error: carpeta" <<< "$(cli gestio tftp guardar carpeta=/srv/../etc)"
comprova "TFTP: IP de otra VLAN rechazada" grep -q "no es de la VLAN Admin" <<< "$(cli gestio tftp guardar ip=10.0.2.5)"
comprova "TFTP: clientes fuera de la VLAN Admin rechazados" grep -q "dentro de la VLAN Admin" <<< "$(cli gestio tftp guardar clients=10.0.0.0/16)"
comprova "TFTP: nombre de archivo con carpeta rechazado" grep -q "^Error: fitxer_pujada" <<< "$(cli gestio tftp guardar fitxer_pujada=../x)"
comprova "TFTP: opción desconocida rechazada" grep -q "^Error: rebutja" <<< "$(cli gestio tftp guardar rebutja=foo)"
comprova "TFTP: los errores no cambian tftp.conf" cmp -s "$TFTP_CONF" /tmp/proves-tftp.conf
r=$(web_post gestio/gestio_tftp.cgi "accio=desar&ip_mode=auto&clients_mode=auto&port=67&carpeta=/srv/tftp/dvelazquez&pujada=0&publica=1&fitxer_baixada=a.tgz&fitxer_pujada=b.tgz&autoaplica=0&umask=022&bloc=0&reintent=1000&ports_dades=&detall=1&permissiu=0")
comprova "web: error al guardar → vuelve a la página con el error (303)" grep -qE "^303 .*gestio_tftp.cgi\?m=.*&e=%.*#configuracio" <<< "$r"
r=$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio "$AUTH")" --data accio=activar "$WEB/gestio/gestio_tftp.cgi")
comprova "web: activar sin origen rechazado (CSRF)" bash -c "test '$r' = 200 && grep -qx 'actiu|0' <<< \"\$(echo 'gestio tftp mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\""

# Exportar e importar: un paquete subido por TFTP no es de fiar
P=$(mktemp -d)
comprova "config exportar: paquete .tgz" grep -q "^OK" <<< "$(cli config exportar $P/ok.tgz)"
comprova "el paquete tiene la base de datos y los .conf (sin la huella)" test "$(tar -tzf $P/ok.tgz | LC_ALL=C sort | tr '\n' ' ')" = "alertes.conf bridge.conf data ddns.conf dns.conf dvelazquez.db firewall.conf firma moduls sequencia tftp.conf us versio vigila.conf vpn.conf wan.conf "
comprova "config importar comprovar: paquete válido" grep -q "^OK Paquete válido" <<< "$(cli config importar comprovar $P/ok.tgz)"
# Paquete para modificar: $1 (por defecto el exportado al principio)
mal() { rm -rf $P/x; mkdir $P/x; tar -xzf "${1:-$P/ok.tgz}" -C $P/x; }
# Firma un paquete preparado en $1 con la clave del router (como si lo hubiera
# exportado él). La clave la lee python3 del archivo: nunca en la línea de órdenes
signa() {
	local f h
	rm -f "$1/firma"
	h=$(for f in $(cd "$1" && LC_ALL=C ls -1); do
		printf '%s %s\n' "$f" "$(sha256sum < "$1/$f" | cut -d' ' -f1)"
	done | python3 -I -c 'import sys, hmac, hashlib; k = bytes.fromhex(open(sys.argv[1]).read().strip()); print(hmac.new(k, sys.stdin.buffer.read(), hashlib.sha256).hexdigest())' /etc/dvelazquez/config-firma.key)
	echo "$h" > "$1/firma"
}
# Aplicación automática: entre una subida y la siguiente hay que esperar (gestio_tftp
# ignora las que llegan menos de 15 s después de la anterior o mientras se carga otra)
espera_pujada() {
	local t i
	t=$(cat /var/lib/dvelazquez/tftp/darrera_pujada 2>/dev/null); [[ "$t" =~ ^[0-9]+$ ]] || t=0
	while [ $(($(date +%s) - t)) -lt 16 ]; do sleep 1; done
	for i in $(seq 1 60); do systemctl is-active --quiet dvelazquez-tftp-importacio || break; sleep 1; done
}
empaqueta() { tar -czf $P/mal.tgz -C $P/x . 2>/dev/null; cli config importar comprovar $P/mal.tgz; }
mal; sed -i 's/^WAN_INT=.*/WAN_INT=wan0;touch \/tmp\/proves-pwn/' $P/x/wan.conf
comprova "importar: wan.conf con órdenes rechazado" grep -q "^Error: wan.conf" <<< "$(empaqueta)"
mal; rm $P/x/data; ln -s /etc/shadow $P/x/data
comprova "importar: enlace simbólico rechazado" grep -q "^Error: el paquete contiene" <<< "$(empaqueta)"
mal; echo id > $P/x/evil.sh
comprova "importar: archivo extra rechazado" grep -q "^Error: el paquete contiene" <<< "$(empaqueta)"
mal; sqlite3 $P/x/dvelazquez.db "CREATE TRIGGER t AFTER INSERT ON vlan BEGIN SELECT 1; END;"
comprova "importar: base de datos con disparador rechazada" grep -q "^Error: la base de datos del paquete tiene objetos" <<< "$(empaqueta)"
mal; sqlite3 $P/x/dvelazquez.db "UPDATE vlan SET nom='a;b' WHERE vid=2;"
comprova "importar: valor con ; en la base de datos rechazado" grep -q "^Error: base de datos no válida" <<< "$(empaqueta)"
mal; sed -i 's#^TFTP_CARPETA=.*#TFTP_CARPETA=/etc#' $P/x/tftp.conf
comprova "importar: tftp.conf con carpeta /etc rechazado" grep -q "^Error: tftp.conf" <<< "$(empaqueta)"
mal; mv $P/x/dvelazquez.db $P/x/jsbach.db
comprova "importar: paquete exportado con JSBach (jsbach.db) aceptado" grep -q "^OK Paquete válido" <<< "$(empaqueta)"
mal; cp $P/x/dvelazquez.db $P/x/jsbach.db
comprova "importar: paquete con dos bases de datos rechazado" grep -q "^Error: el paquete tiene dos bases de datos" <<< "$(empaqueta)"
comprova "modo oscuro: la preferencia guardada con JSBach se conserva" grep -q "localStorage.getItem('jsbach-tema')" <<< "$(curl -s "$WEB/login/login.cgi")"
echo hola > $P/mal.tgz
comprova "importar: archivo que no es .tgz rechazado" grep -q "^Error: no es un paquete" <<< "$(cli config importar comprovar $P/mal.tgz)"
comprova "importar: no se ha ejecutado nada" test ! -e /tmp/proves-pwn

if [ -x /usr/sbin/in.tftpd ] && id tftp >/dev/null 2>&1; then
	espera_wan() { local i; for i in $(seq 1 15); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && return 0; sleep 2; done; return 1; }
	CARPETA=/srv/tftp/dvelazquez-proves
	rm -rf "$CARPETA"
	# pc5 está en la VLAN 2 (DMZ): llega al router por br0.2
	pc pc5 ip -4 addr flush dev eth0; pc pc5 ip addr add 10.0.2.60/24 dev eth0; pc pc5 ip route replace default via 10.0.2.1
	tftp_get() { pc "$1" curl -s --max-time 6 -o "$3" "tftp://$2"; }
	tftp_put() { pc "$1" curl -s --max-time 6 -T "$2" "tftp://$3"; }

	r=$(web_post gestio/gestio_tftp.cgi "accio=desar&ip_mode=auto&clients_mode=auto&port=69&carpeta=$CARPETA&pujada=1&publica=1&fitxer_baixada=dvelazquez-config.tgz&fitxer_pujada=dvelazquez-subida.tgz&autoaplica=0&umask=077&bloc=0&reintent=1000&ports_dades=&detall=1&permissiu=0")
	comprova "web: guardar la configuración del TFTP (303)" grep -q "^303" <<< "$r"
	comprova "web: activar el TFTP (303)" grep -q "^303" <<< "$(web_post gestio/gestio_tftp.cgi accio=activar)"
	comprova "TFTP: servidor en marcha (dvelazquez-tftp)" systemctl is-active --quiet dvelazquez-tftp
	comprova "TFTP: escucha solo en la IP Admin (10.0.1.1:69)" bash -c "ss -Hulpn 'sport = :69' | grep -q '10.0.1.1:69' && ! ss -Hulpn 'sport = :69' | grep -qE '(0.0.0.0|\*):69'"
	comprova "TFTP: cortafuegos (cadena DVELAZQUEZ_TFTP solo para br0.1)" bash -c "iptables -S DVELAZQUEZ_TFTP | grep -q -- '-s 10.0.1.0/24 -d 10.0.1.1/32 -i br0.1 -j ACCEPT' && iptables -S DVELAZQUEZ_TFTP | grep -q -- '-A DVELAZQUEZ_TFTP -j DROP' && iptables -S INPUT | grep -q -- '--dport 69 .*-j DVELAZQUEZ_TFTP'"
	comprova "TFTP: configuración publicada en la carpeta" test -s "$CARPETA/dvelazquez-config.tgz"
	rm -f /tmp/proves-baixada.tgz
	tftp_get pc1 10.0.1.1/dvelazquez-config.tgz /tmp/proves-baixada.tgz
	comprova "TFTP: pc1 (VLAN Admin) descarga la configuración" grep -q dvelazquez.db <<< "$(tar -tzf /tmp/proves-baixada.tgz 2>/dev/null)"
	comprova "TFTP: lo descargado es un paquete válido" grep -q "^OK" <<< "$(cli config importar comprovar /tmp/proves-baixada.tgz)"
	comprova "TFTP: pc5 (DMZ) llega al router (10.0.2.1)" ping_pc pc5 10.0.2.1
	comprova_no "TFTP: pc5 (DMZ) NO puede descargar (enrutado a 10.0.1.1)" tftp_get pc5 10.0.1.1/dvelazquez-config.tgz /tmp/proves-dmz.tgz
	comprova_no "TFTP: pc5 tampoco por la IP de su VLAN (10.0.2.1)" tftp_get pc5 10.0.2.1/dvelazquez-config.tgz /tmp/proves-dmz.tgz
	comprova "TFTP: el cortafuegos ha descartado lo de pc5" test "$(iptables -L DVELAZQUEZ_TFTP -v -n -x | awk '$3=="DROP" {print $1}')" -gt 0

	# Subida: solo el nombre configurado
	comprova_no "TFTP: subir con otro nombre se rechaza" tftp_put pc1 $P/ok.tgz 10.0.1.1/otro.tgz
	comprova "TFTP: no se ha creado otro.tgz" test ! -e "$CARPETA/otro.tgz"
	# Paquete con una VLAN nueva (77), exportado con el TFTP en marcha (si no, el
	# tftp.conf del paquete lo apagaría)
	cli config exportar $P/actiu.tgz >/dev/null
	mal $P/actiu.tgz; sqlite3 $P/x/dvelazquez.db "INSERT INTO lan (ip_xarxa, ip_gateway, if_lan) VALUES ('10.0.77.0/24','10.0.77.1/24','br0.77'); INSERT INTO vlan (vid, nom, lan_id, bridge) VALUES (77, 'Tftp77', last_insert_rowid(), 'br0');"
	tar -czf $P/v77.tgz -C $P/x .
	comprova "TFTP: pc1 sube dvelazquez-subida.tgz" tftp_put pc1 $P/v77.tgz 10.0.1.1/dvelazquez-subida.tgz
	comprova "TFTP: el archivo subido está en la carpeta" cmp -s $P/v77.tgz "$CARPETA/dvelazquez-subida.tgz"
	comprova "TFTP: el archivo subido no lo pueden leer otros clientes (umask 077)" test "$(stat -c '%a %U' "$CARPETA/dvelazquez-subida.tgz")" = "600 tftp"
	comprova "página TFTP: muestra el archivo recibido con Aplicar ahora" grep -q 'value="ara"' <<< "$(web gestio/gestio_tftp.cgi)"
	comprova "web: comprobar el archivo subido" grep -qE "^303 .*m=" <<< "$(web_post gestio/gestio_tftp.cgi accio=comprovar)"
	r=$(web_post gestio/gestio_tftp.cgi accio=ara)
	espera_wan
	comprova "web: aplicar ahora (303)" grep -q "^303" <<< "$r"
	comprova "importado: la VLAN 77 existe y br0.77 está creada" bash -c "echo 'lan configurar vlan mostrar' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^Tftp77|77|' && ip link show br0.77"
	comprova "importado: queda como cambio sin guardar" grep -qx 'canvis|1' <<< "$(cli config estat)"
	comprova "importado: el TFTP vuelve a estar en marcha (va con la LAN)" systemctl is-active --quiet dvelazquez-tftp
	comprova "importado: se apunta el resultado y el archivo pasa al historial" bash -c "echo 'gestio tftp estat' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^darrera|[0-9]*|ara|ok|' && test ! -e $CARPETA/dvelazquez-subida.tgz && ls /var/lib/dvelazquez/tftp/importats/*-ara.tgz"
	comprova "importado: pc1 sigue llegando a Internet" ping_pc pc1 203.0.113.1

	# Aplicación automática: al acabar la subida se carga sola
	cli gestio tftp guardar autoaplica=1 >/dev/null
	comprova "aplicación automática: vigila el archivo de subida (dvelazquez-tftp-auto.path)" systemctl is-active --quiet dvelazquez-tftp-auto.path
	cli config exportar $P/auto.tgz >/dev/null
	mal $P/auto.tgz; sqlite3 $P/x/dvelazquez.db "INSERT INTO lan (ip_xarxa, ip_gateway, if_lan) VALUES ('10.0.78.0/24','10.0.78.1/24','br0.78'); INSERT INTO vlan (vid, nom, lan_id, bridge) VALUES (78, 'Tftp78', last_insert_rowid(), 'br0');"
	rm -f $P/x/firma; tar -czf $P/v78.tgz -C $P/x .
	# Sin la firma del router (lo ha hecho otro equipo): no se aplica solo
	espera_pujada
	tftp_put pc1 $P/v78.tgz 10.0.1.1/dvelazquez-subida.tgz
	for i in $(seq 1 15); do cli gestio tftp estat | grep -q '^darrera|[0-9]*|auto|error|.*firmado' && break; sleep 1; done
	comprova "aplicación automática: un paquete sin la firma del router no se aplica" bash -c "echo 'gestio tftp estat' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^darrera|[0-9]*|auto|error|.*firmado' && ! echo 'lan configurar vlan mostrar' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^Tftp78|'"
	for i in $(seq 1 10); do systemctl is-active --quiet dvelazquez-tftp-auto.path && break; sleep 1; done
	# Firmado por el router: se aplica solo
	signa $P/x; tar -czf $P/v78.tgz -C $P/x .
	espera_pujada
	tftp_put pc1 $P/v78.tgz 10.0.1.1/dvelazquez-subida.tgz
	for i in $(seq 1 20); do cli lan configurar vlan mostrar | grep -q '^Tftp78|' && break; sleep 1; done
	espera_wan
	comprova "aplicación automática: la VLAN 78 se carga sola" grep -q '^Tftp78|78|' <<< "$(cli lan configurar vlan mostrar)"
	comprova "aplicación automática: queda en el DEBUG-LOG" bash -c "cat /var/log/dvelazquez/debug.log.1 /var/log/dvelazquez/debug.log 2>/dev/null | grep -q '|REQ|.*|gestio tftp importar auto'"
	for i in $(seq 1 10); do systemctl is-active --quiet dvelazquez-tftp-auto.path && break; sleep 1; done
	comprova "aplicación automática: sigue vigilando después" systemctl is-active --quiet dvelazquez-tftp-auto.path
	# Aunque esté firmado, lo que no es válido se rechaza igual
	mal; sed -i 's/^WAN_INT=.*/WAN_INT=wan0;touch \/tmp\/proves-pwn/' $P/x/wan.conf; signa $P/x; tar -czf $P/mal.tgz -C $P/x .
	# Si la subida llega justo cuando el TFTP se reinicia (tras la carga anterior), se repite
	for intent in 1 2; do
		espera_pujada
		tftp_put pc1 $P/mal.tgz 10.0.1.1/dvelazquez-subida.tgz
		for i in $(seq 1 15); do cli gestio tftp estat | grep -q '^darrera|[0-9]*|auto|error|.*wan.conf' && break 2; sleep 1; done
	done
	comprova "aplicación automática: un paquete malicioso no se carga" bash -c "echo 'gestio tftp estat' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^darrera|[0-9]*|auto|error|.*wan.conf' && test ! -e /tmp/proves-pwn"
	comprova "aplicación automática: el paquete rechazado se borra" test ! -e /var/lib/dvelazquez/tftp/rebut.tgz

	# IP y puerto propios
	r=$(cli gestio tftp guardar ip=10.0.1.250 port=6969 autoaplica=0)
	comprova "TFTP: IP propia 10.0.1.250 y puerto 6969" bash -c "ip -4 addr show dev br0.1 | grep -q '10.0.1.250/24' && ss -Hulpn 'sport = :6969' | grep -q '10.0.1.250:6969'" 
	rm -f /tmp/proves-baixada.tgz
	tftp_get pc1 10.0.1.250:6969/dvelazquez-config.tgz /tmp/proves-baixada.tgz
	comprova "TFTP: pc1 descarga por 10.0.1.250:6969" grep -q dvelazquez.db <<< "$(tar -tzf /tmp/proves-baixada.tgz 2>/dev/null)"
	comprova "web: desactivar (303)" grep -q "^303" <<< "$(web_post gestio/gestio_tftp.cgi accio=desactivar)"
	comprova "desactivado: servidor parado, sin cortafuegos ni IP propia" bash -c "! systemctl is-active --quiet dvelazquez-tftp && ! iptables -S DVELAZQUEZ_TFTP 2>/dev/null && ! ip -4 addr show dev br0.1 | grep -q 10.0.1.250"

	# Limpieza
	cli lan configurar vlan esborrar 78 >/dev/null; cli lan configurar vlan esborrar 77 >/dev/null
	rm -rf "$CARPETA" /tmp/proves-baixada.tgz /tmp/proves-dmz.tgz /var/lib/dvelazquez/tftp/darrera_importacio /var/lib/dvelazquez/tftp/importats
	pc pc5 ip -4 addr flush dev eth0
else
	printf '  \e[33m(omitido: falta tftpd-hpa; las transferencias TFTP no se prueban)\e[0m\n'
fi
cp -a /tmp/proves-tftp.conf "$TFTP_CONF"; rm -f /tmp/proves-tftp.conf
cli gestio tftp aplicar >/dev/null
rm -rf "$P" /tmp/proves-pwn

######################################################################
seccio "8e. Firewall (nftables)"
######################################################################
barra=$(web main/index-admin.cgi)
comprova "barra superior: pestaña FIREWALL entre LAN y GESTIÓN" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE \">LAN</button>[^<]*<button[^>]*>FIREWALL</button>[^<]*<button[^>]*>GESTIÓN</button>\"" _ "$barra"
comprova "barra superior: FIREWALL abre su menú y su página" bash -c "grep -q 'firewall/firewall-menu.cgi' <<< \"\$1\" && grep -q 'firewall/firewall.cgi' <<< \"\$1\"" _ "$barra"
comprova "menú Firewall: resumen, motor, tablas y reglas" bash -c "for i in 'firewall.cgi\"' '#motor' '#taules' '#regles'; do grep -q -- \"\$i\" <<< \"\$1\" || exit 1; done" _ "$(web firewall/firewall-menu.cgi)"
e=$(cli firewall estat)
comprova "CLI firewall estat: nftables instalado con versión" bash -c "grep -qx 'instalat|1' <<< \"\$1\" && grep -qE '^versio\|[0-9]+\.[0-9]+' <<< \"\$1\"" _ "$e"
comprova "CLI firewall estat: iptables va sobre nftables" grep -qx 'iptables|nf_tables' <<< "$e"
comprova "CLI firewall estat: tablas, reglas, conntrack y reenvío" bash -c "for k in taula taules regles conntrack forward; do grep -q \"^\$k|\" <<< \"\$1\" || exit 1; done" _ "$e"
cli enrutar iniciar >/dev/null 2>&1
wan_fw=$(cli wan estat | head -1)
abans=$(nft -s -t list ruleset 2>/dev/null | sha256sum)
fw=$(web firewall/firewall.cgi)
comprova "página Firewall: motor, tablas y reglas" bash -c "for i in motor taules regles; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done; grep -q 'Motor del cortafuegos' <<< \"\$1\"" _ "$fw"
t=$(cli firewall taules)
comprova "CLI firewall taules: la NAT de Enrutar (ip nat) la gestiona iptables" grep -qE '^ip\|nat\|[0-9]+\|[1-9][0-9]*\|iptables$' <<< "$t"
iptables -t filter -S INPUT >/dev/null 2>&1   # con iptables-nft crea la tabla si no estaba
comprova "CLI firewall taules: la tabla ip filter (aunque esté vacía) es de iptables" grep -qE '^ip\|filter\|[0-9]+\|[0-9]+\|iptables$' <<< "$(cli firewall taules)"
comprova "CLI firewall regles ip nat: la regla MASQUERADE" grep -q "masquerade" <<< "$(cli firewall regles ip nat)"
comprova "página Firewall: tabla ip nat con enlace a sus reglas" grep -q 'firewall.cgi?taula=ip+nat#regles' <<< "$(web firewall/firewall.cgi)"
comprova "página Firewall: reglas de una tabla (?taula=ip+nat)" bash -c "grep -q 'masquerade' <<< \"\$1\" && grep -q 'Ver todas' <<< \"\$1\"" _ "$(web 'firewall/firewall.cgi?taula=ip+nat')"
comprova "CLI firewall regles: tabla que no existe rechazada" grep -q "^Error: tabla no válida" <<< "$(cli firewall regles ip noexisteix)"
comprova "CLI firewall regles: familia no válida rechazada" grep -q "^Error: tabla no válida" <<< "$(cli firewall regles foo nat)"
comprova "CLI firewall regles: nombre con ; rechazado" grep -qE "^Error: (tabla no válida|la orden contiene caracteres no permitidos)" <<< "$(cli 'firewall regles ip nat;touch /tmp/proves-fw')"
comprova "página Firewall: ?taula con órdenes se ignora" bash -c "! grep -q 'Ver todas' <<< \"\$1\" && test ! -e /tmp/proves-fw" _ "$(web 'firewall/firewall.cgi?taula=ip+nat%0Awan+aturar')"
comprova "página Firewall: la WAN sigue igual tras la URL maliciosa" test "$(cli wan estat | head -1)" = "$wan_fw"
comprova "Firewall: consultar no cambia ninguna regla" test "$abans" = "$(nft -s -t list ruleset 2>/dev/null | sha256sum)"
comprova "DEBUG-LOG: firewall estat / taules / regles son consultas (C)" bash -c "tail -n 400 /var/log/dvelazquez/debug.log | grep -E '\|REQ\|[0-9]+\|A\|\|firewall' | grep -q . && exit 1 || tail -n 400 /var/log/dvelazquez/debug.log | grep -qE '\|REQ\|[0-9]+\|C\|\|firewall estat'"
comprova "instalador: nftables en la lista de paquetes" grep -q "nftables" "$DVELAZQUEZ/install/install_variables.conf"

######################################################################
seccio "8f. Configuración de fábrica (plan) y diagnóstico"
######################################################################
pla_ports() { bash -c 'source '"$DVELAZQUEZ"'/scripts/utils/variables.conf; source $DIR_SCRIPTS/utils/utils; INTERFICIES_FISIQUES="$1"; DIR_CONFIG=$DIR_SCRIPTS/config; source $DIR_SCRIPTS/config/config_fabrica; fnc_fabrica_pla | tr "\n" " "' _ "$1"; }
comprova "plan con 1 puerto: solo WAN" test "$(pla_ports 'e1')" = "wan|e1 "
comprova "plan con 2 puertos: WAN y Admins (Admins siempre tiene puerto)" test "$(pla_ports 'e1 e2')" = "wan|e1 port|e2|1|Admins "
comprova "plan con 3 puertos: WAN, Admins y Usuarios" test "$(pla_ports 'e1 e2 e3')" = "wan|e1 port|e2|1|Admins port|e3|10|Usuarios "
comprova "plan con 7 puertos: los que sobran a Usuarios" test "$(pla_ports 'e1 e2 e3 e4 e5 e6 e7')" = "wan|e1 port|e2|1|Admins port|e3|10|Usuarios port|e4|2|SCADA port|e5|3|Camaras port|e6|10|Usuarios port|e7|10|Usuarios "
comprova "plan sin puertos: nada" test -z "$(SYS_NET=/nonexistent pla_ports '')"
comprova "CLI config fabrica pla (laboratorio): wan0 WAN, port1 Admins ... port5 Usuarios" bash -c "grep -q '^WAN: wan0' <<< \"\$1\" && grep -q '^port1: VLAN Admins (1)' <<< \"\$1\" && grep -q '^port5: VLAN Usuarios (10)' <<< \"\$1\"" _ "$(cli config fabrica pla)"
T=$(mktemp -d)
bash -c 'source '"$DVELAZQUEZ"'/scripts/utils/variables.conf; DIR_BD=$1; source $DIR_SCRIPTS/bd/lan_bd; fnc_lan_inici_bd; fnc_lan_inici_bd' _ "$T"
comprova "base de datos nueva: las 4 VLANs de fábrica, sin duplicarse" test "$(sqlite3 $T/dvelazquez.db 'SELECT COUNT(*) FROM vlan; SELECT COUNT(*) FROM dhcp WHERE actiu=1;' | tr '\n' ' ')" = "4 4 "
sqlite3 $T/dvelazquez.db "DELETE FROM vlan WHERE vid <> 1;"
bash -c 'source '"$DVELAZQUEZ"'/scripts/utils/variables.conf; DIR_BD=$1; source $DIR_SCRIPTS/bd/lan_bd; fnc_lan_inici_bd' _ "$T"
comprova "base de datos existente: no se añaden VLANs de fábrica" test "$(sqlite3 $T/dvelazquez.db 'SELECT COUNT(*) FROM vlan;')" = 1
rm -rf "$T"

# Diagnóstico sobre la configuración de las pruebas
BD_PROVES="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
comprova "diagnóstico: configuración de las pruebas sin errores" bash -c "! grep -q '^error|' <<< \"\$1\"" _ "$(cli config diagnosi)"
fila4=$(sqlite3 "$BD_PROVES" "SELECT vlan_untag || '|' || vlans_tag || '|' || bridge FROM bridge_ports WHERE interface='port4';")
dhcp2=$(sqlite3 "$BD_PROVES" "SELECT inici || '|' || fi FROM dhcp WHERE iface='br0.2';")
sqlite3 "$BD_PROVES" "INSERT INTO bridge_ports (interface, vlan_untag, vlans_tag, bridge) VALUES ('fantasma0', 1, '0', 'br0');"
sqlite3 "$BD_PROVES" "UPDATE bridge_ports SET vlan_untag=77 WHERE interface='port4';"
if [ -n "$dhcp2" ]; then
	sqlite3 "$BD_PROVES" "UPDATE dhcp SET inici='192.168.9.100', fi='192.168.9.200' WHERE iface='br0.2';"
else
	sqlite3 "$BD_PROVES" "INSERT INTO dhcp (iface, actiu, inici, fi) VALUES ('br0.2', 0, '192.168.9.100', '192.168.9.200');"
fi
d=$(cli config diagnosi)
comprova "diagnóstico: puerto que no existe (reparable)" grep -q '^avis|port_inexistent|1|fantasma0' <<< "$d"
comprova "diagnóstico: VLAN que no existe en un puerto (reparable)" grep -q '^avis|vlan_inexistent|1|port4 usa la VLAN 77' <<< "$d"
comprova "diagnóstico: rango DHCP fuera de su red (reparable)" grep -q '^avis|dhcp_fora|1|' <<< "$d"
comprova "panel: tarjeta de diagnóstico con el botón Reparar" bash -c "grep -q 'Diagnóstico: 0 error(es), 3 aviso(s)' <<< \"\$1\" && grep -q 'value=\"reparar\"' <<< \"\$1\"" _ "$(web main/estat.cgi)"
r=$(curl -s -b "$(sessio "$AUTH")" --data accio=reparar "$WEB/main/estat.cgi")
comprova "panel: Reparar sin origen rechazado (CSRF)" bash -c "grep -q 'origen no válido' <<< \"\$1\" && sqlite3 '$BD_PROVES' \"SELECT COUNT(*) FROM bridge_ports WHERE interface='fantasma0';\" | grep -qx 1" _ "$r"
r=$(cli config diagnosi auto)
comprova "reparación automática (arranque): no borra puertos que no aparecen" bash -c "grep -q '^avis|port_inexistent' <<< \"\$1\" && sqlite3 '$BD_PROVES' \"SELECT COUNT(*) FROM bridge_ports WHERE interface='fantasma0';\" | grep -qx 1" _ "$r"
comprova "reparación automática: sí arregla la VLAN que no existe y el rango DHCP" bash -c "! grep -qE '^avis\|(vlan_inexistent|dhcp_fora)' <<< \"\$1\" && sqlite3 '$BD_PROVES' \"SELECT vlan_untag FROM bridge_ports WHERE interface='port4';\" | grep -qx 0 && sqlite3 '$BD_PROVES' \"SELECT inici FROM dhcp WHERE iface='br0.2';\" | grep -qx 10.0.2.100" _ "$r"
r=$(web_post_html main/estat.cgi "accio=reparar")
comprova "panel: Reparar borra el puerto que no existe y lo dice" bash -c "grep -q 'Reparado:' <<< \"\$1\" && grep -q 'fantasma0' <<< \"\$1\" && sqlite3 '$BD_PROVES' \"SELECT COUNT(*) FROM bridge_ports WHERE interface='fantasma0';\" | grep -qx 0" _ "$r"
comprova "panel: después de reparar, todo correcto" grep -q "Diagnóstico:</b> todo correcto" <<< "$(web main/estat.cgi)"
# (el registro puede haberse rotado a debug.log.1 justo en esa petición)
comprova "DEBUG-LOG: reparar es una acción (A)" bash -c "cat /var/log/dvelazquez/debug.log.1 /var/log/dvelazquez/debug.log 2>/dev/null | grep -qE '\|REQ\|[0-9]+\|A\|\|config diagnosi reparar'"
IFS='|' read -r u t b <<< "$fila4"; sqlite3 "$BD_PROVES" "UPDATE bridge_ports SET vlan_untag=$u, vlans_tag='$t', bridge='$b' WHERE interface='port4';"
if [ -n "$dhcp2" ]; then sqlite3 "$BD_PROVES" "UPDATE dhcp SET inici='${dhcp2%|*}', fi='${dhcp2#*|}' WHERE iface='br0.2';"; else sqlite3 "$BD_PROVES" "DELETE FROM dhcp WHERE iface='br0.2';"; fi
# Redes que se solapan: se avisa (no se puede arreglar solo)
sqlite3 "$BD_PROVES" "INSERT INTO lan (ip_xarxa, ip_gateway, if_lan) VALUES ('10.0.0.0/16', '10.0.0.1/16', 'br0.99'); INSERT INTO vlan (vid, nom, lan_id, bridge) SELECT 99, 'Solapada', id, 'br0' FROM lan WHERE if_lan='br0.99';"
comprova "diagnóstico: redes que se solapan (error, no reparable)" grep -q '^error|xarxes_solapades|0|' <<< "$(cli config diagnosi)"
sqlite3 "$BD_PROVES" "DELETE FROM vlan WHERE vid=99; DELETE FROM lan WHERE if_lan='br0.99';"

# Página de configuración de fábrica (menú de la cuenta, solo admin)
fb=$(web usuaris/usuaris-fabrica.cgi)
comprova "web fábrica: muestra el plan de este PC" bash -c "grep -q 'WAN: wan0' <<< \"\$1\" && grep -q 'port1: VLAN Admins (1)' <<< \"\$1\" && grep -q '10.0.10.0/24' <<< \"\$1\"" _ "$fb"
comprova "menú de la cuenta: Configuración de fábrica" grep -q "usuaris-fabrica.cgi" <<< "$(web main/main.cgi)"
abans_fb=$(cli lan configurar vlan mostrar)
r=$(web_post_html usuaris/usuaris-fabrica.cgi "accio=aplicar")
comprova "web fábrica: sin confirmar no cambia nada" bash -c "grep -q 'Marca la casilla' <<< \"\$1\" && test \"\$(echo 'lan configurar vlan mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\" = \"\$2\"" _ "$r" "$abans_fb"
r=$(curl -s -b "$(sessio "$AUTH")" --data "accio=aplicar&confirmacio=1" "$WEB/usuaris/usuaris-fabrica.cgi")
comprova "web fábrica: sin origen rechazado (CSRF)" bash -c "grep -q 'origen no válido' <<< \"\$1\" && test \"\$(echo 'lan configurar vlan mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\" = \"\$2\"" _ "$r" "$abans_fb"
comprova "Apache: la página de fábrica solo para admin" grep -q 'usuaris-(gestio|desinstalar|fabrica)' "$DVELAZQUEZ/install/dvelazquez_cgi_bin_site.conf"

######################################################################
seccio "8g. Gestión interna → VPN (WireGuard)"
######################################################################
VPN_CONF="$DVELAZQUEZ/scripts/gestio/vpn.conf"
VPN_CLAUS=/etc/dvelazquez/wireguard
cp -a "$VPN_CONF" /tmp/proves-vpn.conf
urlenc() { sed -e 's/+/%2B/g' -e 's#/#%2F#g' -e 's/=/%3D/g' <<< "$1"; }
cli gestio vpn desactivar >/dev/null 2>&1
comprova "instalador: wireguard-tools y qrencode en la lista de paquetes" bash -c "grep -q wireguard-tools '$DVELAZQUEZ/install/install_variables.conf' && grep -q qrencode '$DVELAZQUEZ/install/install_variables.conf'"
comprova "menú Gestión: TFTP y VPN" bash -c "grep -q 'gestio_tftp.cgi' <<< \"\$1\" && grep -q 'gestio_vpn.cgi#clients' <<< \"\$1\" && grep -q 'gestio_vpn.cgi#requisits' <<< \"\$1\"" _ "$(web gestio/gestio-menu.cgi)"
e=$(cli gestio vpn estat)
comprova "CLI gestio vpn estat: WireGuard instalado y en el núcleo" bash -c "grep -qx 'instalat|1' <<< \"\$1\" && grep -qx 'kernel|1' <<< \"\$1\" && grep -qx 'qr|1' <<< \"\$1\"" _ "$e"
comprova "CLI gestio estat incluye la VPN" grep -q '^vpn_actiu|' <<< "$(cli gestio estat)"
p=$(web gestio/gestio_vpn.cgi)
comprova "página VPN: estado, qué hace falta, clientes, alta de cliente y configuración" bash -c "for i in estat requisits clients form-client configuracio; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done" _ "$p"
comprova "qué hace falta: avisa de que falta la dirección pública" grep -q '^error|endpoint|' <<< "$(cli gestio vpn requisits)"
comprova "qué hace falta: con IP pública en la WAN no pide redirigir puertos" grep -q '^ok|wan|La WAN tiene una IP pública' <<< "$(cli gestio vpn requisits)"
# Validaciones
comprova "guardar: puerto 67 rechazado" grep -q '^Error: port' <<< "$(cli gestio vpn guardar port=67)"
comprova "guardar: red de la VPN que pisa la VLAN Admin rechazada" grep -q 'se solapa con la VLAN' <<< "$(cli gestio vpn guardar xarxa=10.0.1.0/24)"
comprova "guardar: red que no es dirección de red rechazada" grep -q '^Error: xarxa' <<< "$(cli gestio vpn guardar xarxa=10.8.0.5/24)"
comprova "guardar: dirección pública con caracteres raros rechazada" grep -qE '^Error: (endpoint|la orden contiene caracteres no permitidos)' <<< "$(cli 'gestio vpn guardar endpoint=a;touch/tmp/proves-vpn')"
comprova "guardar: DNS no válido rechazado" grep -q '^Error: dns' <<< "$(cli gestio vpn guardar dns=1.1.1)"
comprova "guardar: activo no se cambia con guardar" grep -q '^Error: para encender' <<< "$(cli gestio vpn guardar actiu=1)"
r=$(curl -s -b "$(sessio "$AUTH")" -o /dev/null -w '%{http_code}' --data "accio=endpoint&endpoint=203.0.113.200" "$WEB/gestio/gestio_vpn.cgi")
comprova "web: POST sin origen rechazado (CSRF)" bash -c "! grep -q '^VPN_ENDPOINT=203.0.113.200' '$VPN_CONF'"
WAN_VPN=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | head -1); WAN_VPN=${WAN_VPN%/*}
r=$(web_post gestio/gestio_vpn.cgi "accio=endpoint&endpoint=$WAN_VPN")
comprova "web: guardar la dirección pública" bash -c "grep -q '^303' <<< \"\$1\" && grep -qx 'VPN_ENDPOINT=$WAN_VPN' '$VPN_CONF'" _ "$r"
r=$(web_post gestio/gestio_vpn.cgi "accio=activar")
comprova "web: activar la VPN crea wg0 en el UDP 51820" bash -c "ip link show wg0 && wg show wg0 listen-port | grep -qx 51820"
comprova "clave del servidor solo para root (600) en /etc/dvelazquez/wireguard" test "$(stat -c '%a %U' $VPN_CLAUS/servidor.key)" = "600 root"
comprova "cortafuegos: tabla inet dvelazquez_vpn de DVelázquez" grep -qE '^inet\|dvelazquez_vpn\|2\|[0-9]+\|dvelazquez$' <<< "$(cli firewall taules)"
# Clientes
r=$(web_post gestio/gestio_vpn.cgi "accio=client_nou&nom=portatil&ip_mode=auto&origen=router&psk=1&a_router=1&a_br0.1=1&a_inet=1&tunel=complet&keepalive=25&remotes=&actiu=1")
comprova "web: añadir cliente (claves del router) lleva a su configuración" bash -c "grep -q '^303 .*client=portatil#client' <<< \"\$1\" && grep -q '^VPN_CLIENT=portatil|10.8.0.2|' '$VPN_CONF'" _ "$r"
comprova "cliente: clave privada y precompartida guardadas (600)" bash -c "test \"\$(stat -c %a $VPN_CLAUS/clients/portatil.key)\" = 600 && test -s $VPN_CLAUS/clients/portatil.psk"
comprova "cliente: está en wg0 con su IP" grep -q '10.8.0.2/32' <<< "$(wg show wg0 allowed-ips)"
comprova "cliente: vpn.conf no tiene ninguna clave privada" bash -c "! grep -qF \"\$(cat $VPN_CLAUS/clients/portatil.key)\" '$VPN_CONF'"
priv_c=$(wg genkey); pub_c=$(wg pubkey <<< "$priv_c")
r=$(web_post gestio/gestio_vpn.cgi "accio=client_nou&nom=tecnic&ip_mode=manual&ip=10.8.0.20&origen=client&clau_publica=$(urlenc "$pub_c")&psk=0&a_br0.2=1&tunel=dividit&keepalive=0&remotes=&actiu=1")
comprova "web: añadir cliente con su propia clave pública" bash -c "grep -qF 'VPN_CLIENT=tecnic|10.8.0.20|$pub_c|0|0|dividit|br0.2||1|client' '$VPN_CONF' && test ! -e $VPN_CLAUS/clients/tecnic.key"
r=$(web_post gestio/gestio_vpn.cgi "accio=client_nou&nom=portatil&ip_mode=auto&origen=router&psk=1&tunel=complet&keepalive=25&actiu=1")
comprova "web: nombre repetido rechazado (vuelve al formulario con el error)" bash -c "grep -q 'nou=1#form-client' <<< \"\$1\" && grep -q 'e=' <<< \"\$1\" && test \"\$(grep -c '^VPN_CLIENT=portatil' '$VPN_CONF')\" = 1" _ "$r"
comprova "CLI: clave pública no válida rechazada" grep -q '^Error: clau' <<< "$(cli gestio vpn client afegir nom=mal clau=AAAA)"
comprova "CLI: IP fuera de la red de la VPN rechazada" grep -q '^Error: ip' <<< "$(cli gestio vpn client afegir nom=mal ip=10.9.0.2)"
comprova "CLI: la IP del router (.1) no se puede dar a un cliente" grep -q '^Error: ip' <<< "$(cli gestio vpn client afegir nom=mal ip=10.8.0.1)"
comprova "CLI: acceso a algo que no es una VLAN rechazado" grep -q '^Error: acces' <<< "$(cli gestio vpn client afegir nom=mal acces=router,eth0)"
comprova "CLI: nombre con ; rechazado" bash -c "grep -qE '^Error: (nom|la orden contiene caracteres no permitidos)' <<< \"\$(echo 'gestio vpn client afegir nom=a;touch/tmp/proves-vpn' | nc -U /run/dvelazquez-srv/ordres.sock)\" && test ! -e /tmp/proves-vpn"
conf=$(cli gestio vpn client config portatil)
comprova "configuración del cliente: claves, IP, DNS, dirección y túnel completo" bash -c "grep -qE '^PrivateKey = [A-Za-z0-9+/]{43}=' <<< \"\$1\" && grep -qx 'Address = 10.8.0.2/32' <<< \"\$1\" && grep -qx 'Endpoint = $WAN_VPN:51820' <<< \"\$1\" && grep -qx 'AllowedIPs = 0.0.0.0/0, ::/0' <<< \"\$1\" && grep -q '^PresharedKey = ' <<< \"\$1\" && grep -qx \"PublicKey = \$(wg show wg0 public-key)\" <<< \"\$1\"" _ "$conf"
conf_t=$(cli gestio vpn client config tecnic)
comprova "configuración del cliente con clave propia: sin clave privada, túnel dividido" bash -c "grep -q '^PrivateKey = <pega' <<< \"\$1\" && grep -qx 'AllowedIPs = 10.8.0.0/24, 10.0.2.0/24' <<< \"\$1\" && ! grep -q PresharedKey <<< \"\$1\" && ! grep -q PersistentKeepalive <<< \"\$1\"" _ "$conf_t"
comprova "QR del cliente (SVG)" grep -q '<svg' <<< "$(cli gestio vpn client qr portatil)"
comprova "QR de un cliente con clave propia: no se puede" grep -q '^Error: el router no tiene la clave privada' <<< "$(cli gestio vpn client qr tecnic)"
d=$(curl -s -b "$(sessio "$AUTH")" -D - "$WEB/gestio/gestio_vpn_descarga.cgi?client=portatil")
comprova "web: descargar portatil.conf (adjunto, sin caché)" bash -c "grep -qi 'Content-Disposition: attachment; filename=\"portatil.conf\"' <<< \"\$1\" && grep -qi 'Cache-Control: no-store' <<< \"\$1\" && grep -q '^PrivateKey = ' <<< \"\$1\"" _ "$d"
comprova "web: descarga con un nombre no válido rechazada" grep -q 'cliente no válido' <<< "$(web 'gestio/gestio_vpn_descarga.cgi?client=..%2F..%2Fetc%2Fpasswd')"
pc_cli=$(web 'gestio/gestio_vpn.cgi?client=portatil')
# (la página es grande: más de lo que cabe en un argumento de bash -c)
comprova "página del cliente: archivo de configuración" grep -q 'id="conf-client"' <<< "$pc_cli"
comprova "página del cliente: código QR" grep -q '<svg' <<< "$pc_cli"
comprova "página del cliente: botón de descarga" grep -q 'gestio_vpn_descarga.cgi?client=portatil' <<< "$pc_cli"
comprova "DEBUG-LOG: ninguna clave privada ni precompartida" bash -c "! grep -qF \"\$(cat $VPN_CLAUS/clients/portatil.key)\" /var/log/dvelazquez/debug.log && ! grep -qF \"\$(cat $VPN_CLAUS/clients/portatil.psk)\" /var/log/dvelazquez/debug.log && ! grep -qF \"\$(cat $VPN_CLAUS/servidor.key)\" /var/log/dvelazquez/debug.log"
comprova "DEBUG-LOG: la orden config/qr se registra, su respuesta no" bash -c "grep -qE '\|REQ\|[0-9]+\|C\|\|gestio vpn client config portatil' /var/log/dvelazquez/debug.log && grep -q 'respuesta no registrada: contiene claves' /var/log/dvelazquez/debug.log"
regles=$(nft list table inet dvelazquez_vpn)
comprova "cortafuegos: portatil al router, a la VLAN Admin y a Internet" bash -c "grep -q 'ip saddr 10.8.0.2 accept comment \"portatil: router\"' <<< \"\$1\" && grep -q 'ip saddr 10.8.0.2 ip daddr 10.0.1.0/24 accept' <<< \"\$1\" && grep -q 'ip saddr 10.8.0.2 oifname \"wan0\" accept' <<< \"\$1\"" _ "$regles"
comprova "cortafuegos: tecnic solo a la DMZ; el resto se descarta" bash -c "grep -q 'ip saddr 10.8.0.20 ip daddr 10.0.2.0/24 accept' <<< \"\$1\" && ! grep -q '10.8.0.20 oifname' <<< \"\$1\" && grep -q 'iifname \"wg0\" drop' <<< \"\$1\"" _ "$regles"

# Cliente real desde "Internet": netns vpncli detrás del ISP del laboratorio
ip netns del vpncli 2>/dev/null; ip netns exec isp ip link del vc1 2>/dev/null
ip netns add vpncli
ip link add vc0 type veth peer name vc1
ip link set vc1 netns isp; ip link set vc0 netns vpncli
pc isp ip addr add 198.51.100.1/24 dev vc1; pc isp ip link set vc1 up; pc isp sysctl -qw net.ipv4.ip_forward=1
pc isp ip addr add 192.0.2.80/32 dev lo 2>/dev/null
pc vpncli ip addr add 198.51.100.10/24 dev vc0; pc vpncli ip link set vc0 up; pc vpncli ip link set lo up
pc vpncli ip route add default via 198.51.100.1
v_priv=$(sed -n 's/^PrivateKey = //p' <<< "$conf"); v_pub=$(sed -n 's/^PublicKey = //p' <<< "$conf"); v_psk=$(sed -n 's/^PresharedKey = //p' <<< "$conf")
pc vpncli ip link add wgc type wireguard
pc vpncli wg set wgc private-key <(echo "$v_priv") peer "$v_pub" preshared-key <(echo "$v_psk") endpoint "$WAN_VPN:51820" allowed-ips 0.0.0.0/0 persistent-keepalive 25
pc vpncli ip addr add 10.8.0.2/32 dev wgc; pc vpncli ip link set wgc up
for r in 10.0.0.0/16 10.8.0.0/24 192.0.2.80/32; do pc vpncli ip route add $r dev wgc; done
vping() { pc vpncli ping -c 1 -W 2 "$1"; }
PC1_IP=$(pc pc1 ip -4 -o addr show | awk '$2!="lo"{print $4}' | head -1); PC1_IP=${PC1_IP%/*}
# pc1 contesta a la VPN a través del router (por si no tiene ruta por defecto)
ruta_pc1=""; pc pc1 ip route get 10.8.0.2 >/dev/null 2>&1 || { pc pc1 ip route add 10.8.0.0/16 via 10.0.1.1 && ruta_pc1=1; }
comprova "cliente desde Internet: ping al router por la VPN (10.8.0.1)" vping 10.8.0.1
comprova "cliente desde Internet: llega a pc1 en la VLAN Admin ($PC1_IP)" vping "$PC1_IP"
comprova "cliente desde Internet: sale a Internet a través del router" vping 192.0.2.80
comprova "cliente desde Internet: el panel web del router por la VPN" test "$(pc vpncli curl -sk -o /dev/null -w '%{http_code}' --max-time 5 https://10.8.0.1/dvelazquez/)" = 302
comprova_no "cliente desde Internet: el puerto 1234 del servicio, siempre cerrado desde la VPN" pc vpncli nc -z -w 2 10.8.0.1 1234
comprova "página VPN: el cliente sale como conectado" grep -q 'badge-ok">Conectado' <<< "$(web gestio/gestio_vpn.cgi)"
comprova "pc1 no puede abrir conexiones hacia el cliente VPN (solo respuestas)" bash -c "! ip netns exec pc1 ping -c 1 -W 2 10.8.0.2"
cli gestio vpn client modificar nom=portatil acces=router,br0.2 >/dev/null
comprova "quitar acceso a la VLAN Admin y a Internet (sin reconectar)" bash -c "! ip netns exec vpncli ping -c 1 -W 2 $PC1_IP && ! ip netns exec vpncli ping -c 1 -W 2 192.0.2.80 && ip netns exec vpncli ping -c 1 -W 2 10.8.0.1"
cli gestio vpn client modificar nom=portatil acces=br0.2 >/dev/null
comprova "sin acceso al router: la web se descarta, el ping a 10.8.0.1 sigue" bash -c "test \"\$(ip netns exec vpncli curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://10.8.0.1/dvelazquez/)\" = 000 && ip netns exec vpncli ping -c 1 -W 2 10.8.0.1 && ! ip netns exec vpncli ping -c 1 -W 2 10.0.1.1"
cli gestio vpn client modificar nom=portatil acces=router,br0.1,inet >/dev/null
r=$(web_post gestio/gestio_vpn.cgi "accio=client_desactivar&nom=portatil")
comprova "web: desactivar el cliente lo deja fuera" bash -c "! wg show wg0 peers | grep -qF '$v_pub' && test \"\$(wg show wg0 peers | wc -l)\" = 1 && ! ip netns exec vpncli ping -c 1 -W 2 10.8.0.1"
web_post gestio/gestio_vpn.cgi "accio=client_activar&nom=portatil" >/dev/null
# El cliente vuelve a saludar solo (keepalive / reintento de WireGuard, unos segundos)
torna=0; for i in $(seq 1 15); do vping 10.8.0.1 >/dev/null 2>&1 && { torna=1; break; }; sleep 2; done
comprova "web: activarlo de nuevo (el cliente vuelve a entrar solo)" test "$torna" = 1
cli lan reiniciar >/dev/null 2>&1
comprova "la VPN se para y vuelve a arrancar con la LAN" bash -c "ip link show wg0 && wg show wg0 peers | grep -q ."
torna=0; for i in $(seq 1 15); do vping 10.8.0.1 >/dev/null 2>&1 && { torna=1; break; }; sleep 2; done
comprova "tras reiniciar la LAN el cliente vuelve a conectarse solo" test "$torna" = 1

# Guardar Config / paquete: vpn.conf sí, claves no
cli config guardar >/dev/null 2>&1
comprova "Guardar Config: guarda vpn.conf con los clientes, sin claves privadas" bash -c "grep -q '^VPN_CLIENT=portatil' /etc/dvelazquez/config/vpn.conf && ! grep -rqF \"\$(cat $VPN_CLAUS/clients/portatil.key)\" /etc/dvelazquez/config/"
PAQ=/tmp/proves-vpn.tgz
cli config exportar "$PAQ" >/dev/null
comprova "paquete exportado: lleva vpn.conf y ninguna clave" bash -c "tar -tzf $PAQ | grep -qx vpn.conf && ! tar -xzOf $PAQ | grep -aqF \"\$(cat $VPN_CLAUS/servidor.key)\""
comprova "paquete exportado: se puede importar" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar "$PAQ")"
TD=$(mktemp -d); tar -xzf "$PAQ" -C "$TD"
echo 'VPN_PORT=1;reboot' >> "$TD/vpn.conf"; (cd "$TD" && tar -czf /tmp/proves-vpn-mal.tgz -- *)
comprova "paquete con vpn.conf manipulado: rechazado" grep -q 'vpn.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-vpn-mal.tgz)"
tar -xzf "$PAQ" -C "$TD"; echo 'VPN_CLIENT=x|10.8.0.9|nokey|0|0|complet|||1|router' >> "$TD/vpn.conf"; (cd "$TD" && tar -czf /tmp/proves-vpn-mal.tgz -- *)
comprova "paquete con un cliente no válido: rechazado" grep -q 'vpn.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-vpn-mal.tgz)"
rm -rf "$TD" /tmp/proves-vpn-mal.tgz "$PAQ"

# Cambiar la red de la VPN: los clientes conservan su número
r=$(cli gestio vpn guardar xarxa=10.9.0.0/24)
comprova "otra red: los clientes pasan a 10.9.0.x" bash -c "grep -q '^VPN_CLIENT=portatil|10.9.0.2|' '$VPN_CONF' && grep -q '^VPN_CLIENT=tecnic|10.9.0.20|' '$VPN_CONF' && ip -4 addr show wg0 | grep -q '10.9.0.1/24'"
cli gestio vpn guardar xarxa=10.8.0.0/24 >/dev/null
comprova "red demasiado pequeña para los clientes: rechazada" grep -q 'no cabe en la red' <<< "$(cli gestio vpn guardar xarxa=10.8.0.0/28)"
# Diagnóstico global: la red de la VPN pisa una VLAN
sed -i 's#^VPN_XARXA=.*#VPN_XARXA=10.0.2.0/24#' "$VPN_CONF"
comprova "diagnóstico: la red de la VPN pisa una VLAN (error)" grep -q '^error|vpn_solapada|0|VPN: la red de la VPN (10.0.2.0/24) se solapa con la VLAN' <<< "$(cli config diagnosi)"
sed -i 's#^VPN_XARXA=.*#VPN_XARXA=10.8.0.0/24#' "$VPN_CONF"
comprova "diagnóstico: sin errores de la VPN" bash -c "! grep -q vpn_solapada <<< \"\$1\"" _ "$(cli config diagnosi)"
# Claves
vella=$(wg show wg0 public-key)
cli gestio vpn claus >/dev/null
comprova "clave nueva del servidor: cambia en wg0" test "$(wg show wg0 public-key)" != "$vella"
cli gestio vpn client oblida portatil >/dev/null
comprova "olvidar la clave privada del cliente" bash -c "test ! -e $VPN_CLAUS/clients/portatil.key && grep -q '^PrivateKey = <pega' <<< \"\$(echo 'gestio vpn client config portatil' | nc -U /run/dvelazquez-srv/ordres.sock)\""
r=$(web_post gestio/gestio_vpn.cgi "accio=client_esborrar&nom=tecnic")
comprova "web: borrar un cliente" bash -c "! grep -q '^VPN_CLIENT=tecnic' '$VPN_CONF'"
comprova "Panel: tarjeta VPN después de la del Firewall, activa, con sus clientes" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'id=\"estat-firewall\".*id=\"estat-vpn\".*stat-label\">VPN</span><span class=\"badge badge-ok\">Activo</span>.*UDP 51820'" _ "$(web main/estat.cgi)"
r=$(web_post gestio/gestio_vpn.cgi "accio=desactivar")
comprova "Panel: con la VPN desactivada la tarjeta sale Inactiva" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'stat-label\">VPN</span><span class=\"badge badge-off\">Inactivo'" _ "$(web main/estat.cgi)"
comprova "web: desactivar la VPN quita wg0 y su tabla del cortafuegos" bash -c "! ip link show wg0 && ! nft list table inet dvelazquez_vpn"
comprova "DEBUG-LOG: estado, clientes y requisitos son consultas (C)" bash -c "cat /var/log/dvelazquez/debug.log.1 /var/log/dvelazquez/debug.log 2>/dev/null | grep -qE '\|REQ\|[0-9]+\|C\|\|gestio vpn requisits' && cat /var/log/dvelazquez/debug.log.1 /var/log/dvelazquez/debug.log 2>/dev/null | grep -qE '\|REQ\|[0-9]+\|C\|\|gestio vpn clients'"
# Limpieza
ip netns del vpncli 2>/dev/null; pc isp ip link del vc1 2>/dev/null; pc isp ip addr del 192.0.2.80/32 dev lo 2>/dev/null
[ -n "$ruta_pc1" ] && pc pc1 ip route del 10.8.0.0/16 via 10.0.1.1 2>/dev/null
install -m 644 /tmp/proves-vpn.conf "$VPN_CONF"; rm -f /tmp/proves-vpn.conf
rm -rf "$VPN_CLAUS/clients"
cli config guardar >/dev/null 2>&1

######################################################################
seccio "8h. Firewall → Conexiones (IPs vistas, listas y bloqueo automático)"
######################################################################
FW_CONF="$DVELAZQUEZ/scripts/firewall/firewall.conf"
cp -a "$FW_CONF" /tmp/proves-fw.conf
rm -f /run/dvelazquez/fw_temporals
cli wan iniciar >/dev/null 2>&1; cli enrutar iniciar >/dev/null 2>&1
# Estas pruebas abren la web desde Internet: el escudo WAN la cierra de fábrica
cli wan escut web 1 >/dev/null
WAN_FW=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | head -1); WAN_FW=${WAN_FW%/*}
GW_FW=$(ip -4 route show default | awk '{print $3; exit}')
# "Atacantes" en Internet: IPs de documentación en el netns del ISP
for a in 198.51.100.66 198.51.100.67 198.51.100.68; do pc isp ip addr add $a/32 dev lo 2>/dev/null; done
atac() { pc isp nc -z -w 2 -s "$1" "$WAN_FW" "${2:-22}" >/dev/null 2>&1; }
# Un puerto abierto en la WAN para probar si se llega (el panel web)
web_wan() { pc isp curl -sk -o /dev/null -w '%{http_code}' --max-time 3 --interface "$1" "https://$WAN_FW/dvelazquez/"; }

menu=$(web firewall/firewall-menu.cgi)
comprova "menú Firewall: pestaña Conexiones con mapa, IPs, listas y bloqueo automático" bash -c "for i in 'firewall_ips.cgi\"' 'firewall_ips.cgi#grafo' '#ips' '#llistes' '#auto' 'nou=1#afegir' 'firewall.cgi#estat'; do grep -q -- \"\$i\" <<< \"\$1\" || exit 1; done" _ "$menu"
comprova "CLI firewall aplicar: carga la tabla inet dvelazquez" grep -q "^OK Cortafuegos cargado" <<< "$(cli firewall aplicar)"
comprova "tabla con las cadenas input / forward / output y los conjuntos" bash -c "t=\$(nft list table inet dvelazquez); for i in 'hook input' 'hook forward' 'hook output' 'set vistes_r4' 'set bloq_e4' 'set bloq_t4' 'set conf4' 'set auto4'; do grep -q \"\$i\" <<< \"\$t\" || exit 1; done"
comprova "aplicar dos veces no falla (pone al día sin borrar)" grep -q "^OK" <<< "$(cli firewall aplicar)"
comprova "Firewall → Resumen: la tabla de DVelázquez sale cargada" grep -q "inet dvelazquez · cargada" <<< "$(web firewall/firewall.cgi)"
cli firewall oblidar >/dev/null
comprova "desde Internet se llega al panel por la WAN (antes de bloquear)" test "$(web_wan 198.51.100.66)" = 302
atac 198.51.100.66 22; atac 198.51.100.66 23
v=$(cli firewall vistes)
comprova "IPs vistas: la IP de Internet con su interfaz, zona y puertos" grep -qE '^198\.51\.100\.66\|[0-9]+\|[0-9]+\|0\|Internet\|inet\|wan0\|.*6/22:[0-9]+.*\|-\|' <<< "$v"
comprova "IPs vistas: el panel (127.0.0.1) no cuenta" bash -c "! grep -q '^127\.' <<< \"\$1\"" _ "$v"
if [ -n "$PC1_IP" ]; then
	espera_ping pc1 10.0.1.1
	pc pc1 nc -z -w 1 10.0.1.1 443 >/dev/null 2>&1
	comprova "IPs vistas: un PC de la LAN sale con el nombre de su VLAN" grep -qE "^${PC1_IP//./\\.}\|[0-9]+\|[1-9][0-9]*\|[0-9]+\|VLAN Admin\|lan\|br0\.1\|" <<< "$(cli firewall vistes)"
fi
pag=$(web firewall/firewall_ips.cgi)
comprova "página Conexiones: resumen, mapa, tabla, listas y bloqueo automático" bash -c "for i in grafo ips llistes auto; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done; grep -q 'fw-tiles' <<< \"\$1\"" _ "$pag"
comprova "página Conexiones: los datos del mapa llevan la IP vista" grep -qE '^198\.51\.100\.66\|' <<< "$(sed -n '/id="fw-dades"/,/<\/script>/p' <<< "$pag")"
comprova "página Conexiones: la tabla ofrece bloquearla" grep -q 'name="adreca" value="198.51.100.66"' <<< "$pag"

# Bloquear desde la web (1 hora)
r=$(web_post firewall/firewall_ips.cgi "accio=rapid&adreca=198.51.100.66&op=b3600&comentari=Prueba+de+bloqueo+%C3%A1&torna=ips")
comprova "web: bloquear 1 h (POST) redirige con OK" grep -q "^303 .*m=" <<< "$r"
comprova "bloqueada: queda como temporal con caducidad y su comentario" grep -qE '^temp\|bloqueig\|198\.51\.100\.66\|entrada\|[0-9]+\|1\|[0-9]+\|[0-9]+\|Prueba de bloqueo á$' <<< "$(cli firewall llistes)"
comprova "bloqueada: no está en firewall.conf (temporal)" bash -c "! grep -q 198.51.100.66 '$FW_CONF'"
comprova "bloqueada: el kernel la tiene con caducidad" grep -q "198.51.100.66 .*expires" <<< "$(nft list set inet dvelazquez bloq_e4)"
comprova "bloqueada: ya no llega al panel por la WAN" test "$(web_wan 198.51.100.66)" = 000
comprova "bloqueada: las demás IPs de Internet siguen llegando" test "$(web_wan 198.51.100.67)" = 302
comprova "bloqueada: el contador de paquetes descartados sube" grep -qE '^temp\|bloqueig\|198\.51\.100\.66\|.*\|[1-9][0-9]*\|Prueba' <<< "$(cli firewall llistes)"
comprova "bloqueada: en IPs vistas sale como bloqueada" grep -qE '^198\.51\.100\.66\|.*\|bloqueig\|' <<< "$(cli firewall vistes)"
comprova "web: la página la muestra en la lista con «Hacer permanente»" bash -c "grep -q '198.51.100.66' <<< \"\$1\" && grep -q 'value=\"permanent\"' <<< \"\$1\"" _ "$(web firewall/firewall_ips.cgi)"
r=$(web_post firewall/firewall_ips.cgi "accio=permanent&adreca=198.51.100.66")
comprova "web: hacerla permanente la pasa a firewall.conf" grep -qx "FW_ENTRADA=bloqueig|198.51.100.66|entrada|1|[0-9]*|Prueba de bloqueo á" "$FW_CONF"
comprova "permanente: el kernel ya no tiene caducidad" bash -c "nft list set inet dvelazquez bloq_e4 | grep -q '198.51.100.66' && ! nft list set inet dvelazquez bloq_e4 | grep -q '198.51.100.66.*expires'"
web_post firewall/firewall_ips.cgi "accio=desactivar&adreca=198.51.100.66" >/dev/null
w=$(web_wan 198.51.100.66)
comprova "web: desactivar una entrada no apaga el firewall entero" nft list table inet dvelazquez
comprova "web: desactivarla deja pasar otra vez (y sigue en la lista)" bash -c "test '$w' = 302 && grep -q '|198.51.100.66|entrada|0|' '$FW_CONF'"
web_post firewall/firewall_ips.cgi "accio=activar&adreca=198.51.100.66&llista=bloqueig" >/dev/null
comprova "web: activarla vuelve a bloquear" test "$(web_wan 198.51.100.66)" = 000
web_post firewall/firewall_ips.cgi "accio=editar&adreca=198.51.100.66&llista=bloqueig&abast=tot&comentari=Los+dos+sentidos" >/dev/null
comprova "web: editar el alcance a «en los dos sentidos» (el router tampoco le llega)" bash -c "grep -q '|198.51.100.66|tot|1|.*|Los dos sentidos' '$FW_CONF' && nft list set inet dvelazquez bloq_t4 | grep -q 198.51.100.66 && ! ping -c 1 -W 1 198.51.100.66 >/dev/null && ping -c 1 -W 1 198.51.100.67 >/dev/null"
r=$(web_post firewall/firewall_ips.cgi "accio=esborrar&adreca=198.51.100.66")
w=$(web_wan 198.51.100.66)
comprova "web: quitarla de la lista deja pasar otra vez" bash -c "test '$w' = 302 && ! grep -q 198.51.100.66 '$FW_CONF' && ! nft list set inet dvelazquez bloq_e4 | grep -q 198.51.100.66 && ! nft list set inet dvelazquez bloq_t4 | grep -q 198.51.100.66"

# Validación
comprova "CLI: no deja bloquear una IP del propio router" grep -q "^Error: .*propio router" <<< "$(cli firewall llista afegir adreca=$WAN_FW)"
comprova "CLI: no deja bloquear la puerta de enlace de la WAN" grep -q "^Error: .*puerta de enlace" <<< "$(cli firewall llista afegir adreca=$GW_FW)"
comprova "CLI: no deja bloquear una red más grande que /8 ni 0.0.0.0/0" bash -c "grep -q '^Error: la red' <<< \"\$(echo 'firewall llista afegir adreca=0.0.0.0/0' | nc -U /run/dvelazquez-srv/ordres.sock)\" && grep -q '^Error: la red' <<< \"\$(echo 'firewall llista afegir adreca=10.0.0.0/7' | nc -U /run/dvelazquez-srv/ordres.sock)\""
comprova "CLI: dirección reservada (127.x) rechazada" grep -q "^Error: dirección reservada" <<< "$(cli firewall llista afegir adreca=127.0.0.5)"
comprova "CLI: dirección no válida rechazada" grep -qE "^Error: (dirección no válida|la orden contiene caracteres no permitidos)" <<< "$(cli 'firewall llista afegir adreca=1.2.3.4;reboot')"
comprova "CLI: comentario con comillas rechazado" grep -q "^Error: comentario no válido" <<< "$(cli firewall llista afegir adreca=198.51.100.70 comentari=a%22b)"
comprova "CLI: duración fuera de rango rechazada" grep -q "^Error: duración no válida" <<< "$(cli firewall llista afegir adreca=198.51.100.70 durada=5)"
cli firewall llista afegir adreca=198.51.100.64/28 comentari=red >/dev/null
comprova "CLI: una IP dentro de una red ya bloqueada se rechaza (se solapan)" grep -q "se solapa con 198.51.100.64/28" <<< "$(cli firewall llista afegir adreca=198.51.100.70)"
comprova "CLI: una red se guarda como red (198.51.100.66/28 → .64/28)" grep -q "|198.51.100.64/28|" "$FW_CONF"
comprova "red bloqueada: sus IPs no llegan" test "$(web_wan 198.51.100.67)" = 000
# Encender / apagar el firewall
comprova "CLI firewall estat: activado, con listas y bloqueo automático" bash -c "grep -qx 'actiu|1' <<< \"\$1\" && grep -qE '^llista\|[1-9][0-9]*\|[0-9]+$' <<< \"\$1\" && grep -q '^auto|' <<< \"\$1\"" _ "$(cli firewall estat)"
panel=$(web main/estat.cgi)
comprova "Panel: tarjeta Firewall a la derecha de LAN, activa" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'stat-label\">LAN</span>.*id=\"estat-firewall\".*stat-label\">Firewall</span><span class=\"badge badge-ok\">Activo'" _ "$panel"
comprova "Firewall → Resumen: estado con botón Desactivar" bash -c "grep -q 'id=\"estat\"' <<< \"\$1\" && grep -q 'value=\"desactivar\"' <<< \"\$1\"" _ "$(web firewall/firewall.cgi)"
r=$(web_post firewall/firewall.cgi "accio=desactivar")
w=$(web_wan 198.51.100.67)
comprova "web: desactivar el firewall quita la tabla y deja pasar todo" bash -c "grep -q '^303 ' <<< '$r' && ! nft list table inet dvelazquez >/dev/null 2>&1 && grep -qx 'FW_ACTIU=0' '$FW_CONF' && test '$w' = 302"
comprova "desactivado: las listas se conservan" grep -q "|198.51.100.64/28|" "$FW_CONF"
comprova "desactivado: Panel muestra el Firewall Inactivo" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'stat-label\">Firewall</span><span class=\"badge badge-off\">Inactivo'" _ "$(web main/estat.cgi)"
comprova "desactivado: Conexiones lo dice y ofrece Activar" bash -c "grep -q 'Firewall desactivado' <<< \"\$1\" && grep -q 'value=\"fw_activar\"' <<< \"\$1\" && ! grep -q 'id=\"grafo\"' <<< \"\$1\"" _ "$(web firewall/firewall_ips.cgi)"
comprova "desactivado: aplicar (arranque) no vuelve a cargarlo" bash -c "echo 'firewall aplicar' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^OK Firewall desactivado' && ! nft list table inet dvelazquez >/dev/null 2>&1"
comprova "desactivado: añadir a la lista avisa de que se aplicará al activarlo" grep -q "^Aviso: el firewall está desactivado" <<< "$(cli firewall llista afegir adreca=198.51.100.80 durada=600)"
cli firewall llista esborrar 198.51.100.80 >/dev/null
r=$(web_post firewall/firewall.cgi "accio=activar")
comprova "web: activar el firewall vuelve a cargar las listas" bash -c "grep -qx 'FW_ACTIU=1' '$FW_CONF' && nft list set inet dvelazquez bloq_e4 | grep -q '198.51.100.64/28'"
comprova "activado: la red bloqueada vuelve a no llegar" test "$(web_wan 198.51.100.67)" = 000
cli firewall llista esborrar 198.51.100.64/28 >/dev/null
r=$(curl -s -b "$(sessio "$AUTH")" -o /dev/null -w '%{http_code}' --data "accio=rapid&adreca=198.51.100.66&op=b0" "$WEB/firewall/firewall_ips.cgi")
comprova "web: POST sin origen (CSRF) no bloquea nada" bash -c "! grep -q 198.51.100.66 '$FW_CONF' && ! nft list set inet dvelazquez bloq_e4 | grep -q 198.51.100.66"
r=$(web_post firewall/firewall_ips.cgi "accio=afegir&adreca=10.0.1.0%2F24&llista=confianca&comentari=Admin")
comprova "web: añadir una red de confianza (formulario)" grep -q "|10.0.1.0/24|tot|1|" "$FW_CONF"

# Bloqueo automático y confianza
cli firewall llista afegir adreca=198.51.100.67 llista=confianca comentari=Oficina >/dev/null
r=$(web_post firewall/firewall_ips.cgi "accio=auto&actiu=1&limit=5&temps=600")
comprova "web: activar el bloqueo automático (5/min, 10 min)" bash -c "grep -qx 'FW_AUTO=1' '$FW_CONF' && grep -qx 'FW_AUTO_LIMIT=5' '$FW_CONF' && nft list chain inet dvelazquez entrada | grep -q 'iifname \"wan0\" ct state new update @flood4'"
for i in $(seq 1 15); do atac 198.51.100.68 22; atac 198.51.100.67 22; done
comprova "bloqueo automático: quien abre muchas conexiones queda bloqueado" grep -qE '^auto\|bloqueig\|198\.51\.100\.68\|entrada\|[0-9]+\|1\|' <<< "$(cli firewall llistes)"
comprova "bloqueo automático: ya no llega" test "$(web_wan 198.51.100.68)" = 000
comprova "bloqueo automático: la de confianza no se bloquea nunca" bash -c "! echo 'firewall llistes' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^auto|bloqueig|198.51.100.67|' && test \"\$(ip netns exec isp curl -sk -o /dev/null -w '%{http_code}' --max-time 3 --interface 198.51.100.67 https://$WAN_FW/dvelazquez/)\" = 302"
comprova "página: la automática sale en las listas" grep -q "Bloqueo automático" <<< "$(web firewall/firewall_ips.cgi)"
cli firewall llista permanent 198.51.100.68 >/dev/null
comprova "automática → permanente: pasa a firewall.conf y sale de auto4" bash -c "grep -q '^FW_ENTRADA=bloqueig|198.51.100.68|entrada|1|' '$FW_CONF' && ! nft list set inet dvelazquez auto4 | grep -q 198.51.100.68"
cli firewall llista esborrar 198.51.100.68 >/dev/null
cli firewall auto guardar actiu=0 >/dev/null
comprova "desactivar el bloqueo automático quita su regla" bash -c "! nft list chain inet dvelazquez entrada | grep -q flood4"

# Guardar Config, paquete del TFTP y DEBUG-LOG
PAQ=/tmp/proves-fw.tgz
cli config exportar $PAQ >/dev/null
comprova "paquete exportado: lleva firewall.conf con las entradas" bash -c "tar -xzOf $PAQ firewall.conf | grep -q '|198.51.100.67|'"
comprova "paquete exportado: se puede importar" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar $PAQ)"
TD=$(mktemp -d); tar -xzf "$PAQ" -C "$TD"
echo 'FW_ENTRADA=bloqueig|0.0.0.0/0|entrada|1|1|todo' >> "$TD/firewall.conf"; (cd "$TD" && tar -czf /tmp/proves-fw-mal.tgz -- *)
comprova "paquete con firewall.conf manipulado (bloquear todo): rechazado" grep -q 'firewall.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-fw-mal.tgz)"
tar -xzf "$PAQ" -C "$TD"; echo 'FW_AUTO=1;reboot' >> "$TD/firewall.conf"; (cd "$TD" && tar -czf /tmp/proves-fw-mal.tgz -- *)
comprova "paquete con una línea extraña en firewall.conf: rechazado" grep -q 'firewall.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-fw-mal.tgz)"
rm -rf "$TD" /tmp/proves-fw-mal.tgz "$PAQ"
comprova "DEBUG-LOG: IPs vistas y listas son consultas (C); bloquear es una acción (A)" bash -c "grep -qE '\|REQ\|[0-9]+\|C\|\|firewall vistes' /var/log/dvelazquez/debug.log && grep -qE '\|REQ\|[0-9]+\|C\|\|firewall llistes' /var/log/dvelazquez/debug.log && grep -qE '\|REQ\|[0-9]+\|A\|\|firewall llista afegir' /var/log/dvelazquez/debug.log"
comprova "CLI: los argumentos con % llegan intactos (comentario codificado)" grep -q "firewall llista afegir adreca=198.51.100.66 llista=bloqueig durada=3600 comentari=%50%72%75%65%62%61" /var/log/dvelazquez/debug.log
comprova "desinstalación: quita la tabla inet dvelazquez" grep -q "nft delete table inet dvelazquez 2>/dev/null" "$DVELAZQUEZ/install/uninstall_dvz"
comprova "instalador: conserva firewall.conf al reinstalar" grep -q "scripts/firewall/firewall.conf" "$DVELAZQUEZ/install/install_variables.conf"

# Limpieza
for a in 198.51.100.66 198.51.100.67 198.51.100.68; do pc isp ip addr del $a/32 dev lo 2>/dev/null; done
install -m 644 /tmp/proves-fw.conf "$FW_CONF"; rm -f /tmp/proves-fw.conf /run/dvelazquez/fw_temporals
cli firewall aplicar >/dev/null; cli firewall oblidar >/dev/null
cli wan escut web 0 >/dev/null
cli config guardar >/dev/null 2>&1

######################################################################
seccio "8i. Gestión interna → TFTP: copia de un switch TP-Link Omada"
######################################################################
# Switch simulado (CLI de TP-Link por Telnet: User/Password, enable, copy ... tftp)
# en una IP extra de pc1 (VLAN Admin) que sube su configuración con curl
cat > /tmp/proves-sw.py <<'PYSW'
#!/usr/bin/env python3
"""Switch TP-Link simulado para las pruebas: CLI con enable y copy ... tftp.
  fake_sw.py cli              (por stdin/stdout: ForceCommand de sshd)
  fake_sw.py telnet IP PORT   (servidor Telnet)
Variables: FAKE_USER FAKE_PASS FAKE_ENABLE FAKE_CFG FAKE_LOG FAKE_MODE(ok|noupload|error)"""
import os, socket, subprocess, sys, re
E = os.environ
LOG = E.get("FAKE_LOG", "/tmp/fake_sw.log")
def MODE():
    try: return open("/tmp/fake_mode").read().strip()
    except OSError: return "ok"

def log(t):
    with open(LOG, "a") as f: f.write(t + "\n")

def cli(rd, wr):
    host = "SG2210MP"
    wr(f"\r\n{host}>")
    priv = False
    while True:
        l = rd()
        if l is None: return
        l = l.strip()
        log("CMD " + l)
        if l == "enable":
            if E.get("FAKE_ENABLE"):
                wr("\r\nPassword:")
                p = rd()
                if p is None or p.strip() != E["FAKE_ENABLE"]:
                    wr("\r\nError: Bad password.\r\n" + host + ">"); continue
            priv = True
        elif l == "copy running-config startup-config" and priv:
            wr("\r\nSaving user config...\r\nSaving user config OK!\r\n")
        elif m := re.match(r"copy startup-config tftp ip-address (\S+) filename (\S+)$", l):
            if not priv:
                wr("\r\nError: Bad command\r\n")
            elif MODE() == "error":
                wr("\r\nStart to backup user config file......\r\nBackup user config file failed: TFTP timeout.\r\n")
            else:
                if MODE() != "noupload":
                    r = subprocess.run(["curl", "-s", "-T", E["FAKE_CFG"], f"tftp://{m[1]}/{m[2]}"], capture_output=True)
                    log(f"TFTP rc={r.returncode}")
                wr("\r\nStart to backup user config file......\r\nBackup user config file OK.\r\n")
        elif l in ("exit", "quit"):
            if priv: priv = False
            else: return
        elif l:
            wr("\r\nError: Bad command\r\n")
        wr("\r\n" + host + ("#" if priv else ">"))

if sys.argv[1] == "cli":
    def rd():
        l = sys.stdin.readline()
        return l if l else None
    def wr(t):
        sys.stdout.write(t); sys.stdout.flush()
    cli(rd, wr)
else:
    ip, port = sys.argv[2], int(sys.argv[3])
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((ip, port)); srv.listen(1)
    while True:
        c, _ = srv.accept()
        f = c.makefile("rb")
        def rd():
            b = bytearray()
            while True:
                ch = f.read(1)
                if not ch: return None if not b else b.decode()
                if ch == b"\xff":          # IAC: se salta la orden
                    o = f.read(1)
                    if o and o[0] >= 251: f.read(1)
                    continue
                if ch in (b"\r", b"\n"):
                    if ch == b"\r":
                        pass
                    if b or ch == b"\n":
                        if ch == b"\r": continue
                        return b.decode()
                    continue
                b += ch
        def wr(t):
            c.sendall(t.encode())
        # Pide eco y SGA como un switch real
        c.sendall(bytes([255, 251, 1, 255, 251, 3]))
        wr("\r\nUser:")
        u = rd()
        wr("\r\nPassword:")
        p = rd()
        if u is None or p is None or u.strip() != E.get("FAKE_USER") or p.strip() != E.get("FAKE_PASS"):
            log("LOGIN FAIL")
            wr("\r\nLogin invalid.\r\n"); c.close(); continue
        try:
            cli(rd, wr)
        except Exception as e:
            log("EXC " + repr(e))
        c.close()
PYSW
SW_TFTP=$(mktemp); cp -a "$DVELAZQUEZ/scripts/gestio/tftp.conf" "$SW_TFTP"
SW_PASS='Cl@ve 1%x$é'; SW_EN='en4ble!'
enc() { printf '%s' "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
SW_NET=$(pc pc1 ip -4 -o addr show dev eth0 | awk '{print $4}' | head -1); SW_IP="${SW_NET%.*}.61"
printf '#\n hostname "SG2210MP"\n interface gigabitEthernet 1/0/1\n  description "SwMarca8i ñ"\n' > /tmp/proves-sw.cfg; printf '\x01\xfe end\n' >> /tmp/proves-sw.cfg
rm -f /tmp/fake_mode /tmp/proves-sw.log
pc pc1 ip addr add "$SW_IP/${SW_NET#*/}" dev eth0
pc pc1 env FAKE_USER=tecnic FAKE_PASS="$SW_PASS" FAKE_ENABLE="$SW_EN" FAKE_CFG=/tmp/proves-sw.cfg FAKE_LOG=/tmp/proves-sw.log python3 /tmp/proves-sw.py telnet "$SW_IP" 23 >/dev/null 2>&1 &
SW_PID=$!
sleep 1
sw() { cli gestio tftp switch baixar "ip=$SW_IP" usuari=tecnic "$@" metode=telnet; }
r=$(sw "clau=$(enc "$SW_PASS")" "enable=$(enc "$SW_EN")" desa=1)
comprova "switch: copia por Telnet (enable con contraseña, guardar antes) guardada en el router" grep -q "^OK Configuración del switch $SW_IP guardada" <<< "$r"
comprova "switch: antes de copiar guarda la configuración en uso del switch" grep -q 'CMD copy running-config startup-config' /tmp/proves-sw.log
comprova "switch: le pide la copia al TFTP del router (IP de la VLAN del switch)" grep -q "CMD copy startup-config tftp ip-address ${SW_NET%.*}.1 filename dvz-sw-" /tmp/proves-sw.log
SW_NOM=$(cli gestio tftp switch copies | head -1 | cut -d'|' -f1)
comprova "switch: copies la lista con su IP" grep -q "^sw-$SW_IP-.*|$SW_IP$" <<< "$(cli gestio tftp switch copies)"
comprova "switch: la copia es idéntica byte a byte y solo la lee root" bash -c "echo 'gestio tftp switch veure $SW_NOM' | nc -U /run/dvelazquez-srv/ordres.sock | tail -n +2 | base64 -d | cmp -s - /tmp/proves-sw.cfg && [ \"\$(stat -c '%U %a' /var/lib/dvelazquez/tftp/switch/$SW_NOM)\" = 'root 600' ]"
comprova "DEBUG-LOG: las contraseñas del switch salen como ***" grep -q "gestio tftp switch baixar ip=$SW_IP usuari=tecnic clau=\*\*\* enable=\*\*\* desa=1 metode=telnet" /var/log/dvelazquez/debug.log
comprova_no "DEBUG-LOG: ni la contraseña ni su codificación" grep -qF -e "$(enc "$SW_PASS")" -e 'Cl@ve 1' /var/log/dvelazquez/debug.log
comprova "DEBUG-LOG: la configuración del switch (veure) no se registra" bash -c "grep -q 'gestio tftp switch veure' /var/log/dvelazquez/debug.log && ! grep -q 'SwMarca8i' /var/log/dvelazquez/debug.log"
comprova "switch: no guarda la contraseña" bash -c "! grep -rqF 'Cl@ve' /var/lib/dvelazquez/tftp/ && grep -q '^usuari|tecnic' <<< \"\$1\"" _ "$(cli gestio tftp switch mostrar)"
comprova "switch: contraseña mala → lo dice" grep -q 'rechaza el usuario o la contraseña' <<< "$(sw "clau=$(enc malo)")"
comprova "switch: contraseña de enable mala → lo dice" grep -q 'modo privilegiado' <<< "$(sw "clau=$(enc "$SW_PASS")" enable=%78)"
echo noupload > /tmp/fake_mode
comprova "switch: dice OK pero no llega el archivo → lo dice" grep -q 'no ha llegado ningún archivo' <<< "$(sw "clau=$(enc "$SW_PASS")" "enable=$(enc "$SW_EN")")"
echo error > /tmp/fake_mode
comprova "switch: el switch da un error → se enseña" grep -q 'no ha podido enviar la configuración por TFTP: .*failed' <<< "$(sw "clau=$(enc "$SW_PASS")" "enable=$(enc "$SW_EN")")"
rm -f /tmp/fake_mode
comprova "switch: puerto cerrado → error de conexión" grep -q '^Error: no se puede conectar' <<< "$(cli gestio tftp switch baixar ip=$SW_IP usuari=a clau=%41 metode=telnet port=2323)"
comprova "switch: IP fuera de la LAN → rechazada" grep -qE 'no está en ninguna VLAN|no hay ruta' <<< "$(cli gestio tftp switch baixar ip=8.8.8.8 usuari=a clau=%41)"
comprova "switch: IP del propio router → rechazada" grep -q 'propio router' <<< "$(cli gestio tftp switch baixar ip=${SW_NET%.*}.1 usuari=a clau=%41)"
for a in "ip=10.0.1 usuari=a clau=%41" "ip=$SW_IP usuari=a*b clau=%41" "ip=$SW_IP usuari=a" "ip=$SW_IP usuari=a clau=%41%0a" "ip=$SW_IP usuari=a clau=%41 metode=ftp"; do
	comprova "switch: datos no válidos rechazados ($a)" grep -q '^Error' <<< "$(cli gestio tftp switch baixar $a)"
done
comprova "switch: veure con un nombre no válido → error" grep -q '^Error' <<< "$(cli gestio tftp switch veure ../../etc/shadow)"
comprova "switch: sin restos (TFTP temporal parado, sin regla, sin carpeta)" bash -c "! systemctl is-active --quiet dvelazquez-tftp-switch && ! iptables -S INPUT | grep -q dvelazquez-tftp-switch && [ ! -e /run/dvelazquez/tftp-switch ]"
cli gestio tftp activar >/dev/null
r=$(sw "clau=$(enc "$SW_PASS")" "enable=$(enc "$SW_EN")")
comprova "switch: con el TFTP encendido en la misma IP lo para mientras copia" bash -c "grep -q 'parado mientras dura' <<< \"\$1\" && grep -q '^OK Configuración del switch' <<< \"\$1\"" _ "$r"
comprova "switch: ... y el TFTP vuelve a quedar en marcha" systemctl is-active --quiet dvelazquez-tftp
install -m 600 "$SW_TFTP" "$DVELAZQUEZ/scripts/gestio/tftp.conf"; rm -f "$SW_TFTP"; cli gestio tftp aplicar >/dev/null
# Web
pag=$(web gestio/gestio_tftp.cgi)
comprova "web: TFTP con la sección Copia de un switch (usuario, contraseña y botón)" bash -c "grep -q 'id=\"switch\"' <<< \"\$1\" && grep -q 'type=\"password\" id=\"sw_clau\"' <<< \"\$1\" && grep -q 'Copiar y guardar la configuración' <<< \"\$1\"" _ "$pag"
comprova "web: la copia sale con Descargar" grep -q "gestio_switch_descarga.cgi?nom=$SW_NOM" <<< "$pag"
comprova "web: menú de Gestión con Copia de un switch" grep -q 'gestio_tftp.cgi#switch' <<< "$(web gestio/gestio-menu.cgi)"
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" -o /dev/null -w '%{redirect_url}' --data accio=switch_baixar --data "sw_ip=$SW_IP" --data sw_usuari=tecnic --data-urlencode "sw_clau=$SW_PASS" --data-urlencode "sw_enable=$SW_EN" --data sw_metode=telnet "$WEB/gestio/gestio_tftp.cgi")
m=${r#*m=}; m=${m%%&*}
comprova "web: el formulario copia la configuración y vuelve con OK" bash -c "printf '%b' \"\${1//%/\\\\x}\" | grep -q 'OK Configuración del switch'" _ "$m"
comprova "web: sin el mismo origen se rechaza" grep -q 'origen no válido' <<< "$(curl -s -b "$(sessio "$AUTH")" --data accio=switch_baixar --data "sw_ip=$SW_IP" "$WEB/gestio/gestio_tftp.cgi")"
curl -s -b "$(sessio "$AUTH")" -D /tmp/proves-sw.h -o /tmp/proves-sw.baixat "$WEB/gestio/gestio_switch_descarga.cgi?nom=$SW_NOM"
comprova "web: Descargar baja el archivo idéntico (attachment)" bash -c "cmp -s /tmp/proves-sw.baixat /tmp/proves-sw.cfg && grep -qi 'content-disposition: attachment; filename=\"$SW_NOM\"' /tmp/proves-sw.h"
comprova "web: descarga con un nombre no válido → error" grep -q 'copia no válida' <<< "$(web 'gestio/gestio_switch_descarga.cgi?nom=../x')"
web_post gestio/gestio_tftp.cgi "accio=switch_esborrar&nom=$SW_NOM" >/dev/null
comprova "web: Borrar quita la copia" test ! -e "/var/lib/dvelazquez/tftp/switch/$SW_NOM"
comprova "desinstalación: para el TFTP temporal de la copia" grep -q 'dvelazquez-tftp-switch' "$DVELAZQUEZ/install/uninstall_dvz"
comprova "instalador: instala python3 y el cliente SSH" grep -qE '^APPS=.*python3.*openssh-client' "$DVELAZQUEZ/install/install_variables.conf"
# Limpieza
kill "$SW_PID" 2>/dev/null; wait "$SW_PID" 2>/dev/null
pc pc1 ip addr del "$SW_IP/${SW_NET#*/}" dev eth0
rm -f /tmp/proves-sw.py /tmp/proves-sw.cfg /tmp/proves-sw.log /tmp/proves-sw.h /tmp/proves-sw.baixat /tmp/fake_mode
find /var/lib/dvelazquez/tftp/switch -name "sw-$SW_IP-*" -delete 2>/dev/null
rm -f /var/lib/dvelazquez/tftp/switch_ultim

######################################################################
seccio "8j. Inicio → Panel General y Servicios"
######################################################################
SRV=$(cli config serveis)
comprova "servicios: una línea por servicio (23), cada una activa, inactiva o con error" bash -c "[ \"\$(grep -c . <<< \"\$1\")\" -eq 23 ] && ! awk -F'|' 'NF != 8 || \$3 !~ /^(actiu|inactiu|error)\$/' <<< \"\$1\" | grep -q ." _ "$SRV"
comprova "servicios: primero los del Panel General, en el mismo orden" test "$(cut -d'|' -f1 <<< "$SRV" | head -5 | paste -sd' ')" = "wan enrutar lan firewall vpn"
comprova "servicios: después el resto (DHCP, TFTP, dvelazquez_srv, Apache, arranque, NetworkManager...)" bash -c "for i in dhcpcd auto dhcp dns dns_llistes tftp tftp_auto tftp_switch ddns alertes equips trafic vigila srv arranque apache nm tftpd; do grep -q \"^\$i|\" <<< \"\$1\" || exit 1; done" _ "$SRV"
comprova "servicios: WAN, Enrutamiento, LAN y dvelazquez_srv activos" bash -c "for i in wan enrutar lan srv apache; do grep -q \"^\$i|[^|]*|actiu|\" <<< \"\$1\" || exit 1; done" _ "$SRV"
comprova "servicios: es una consulta (C) en el DEBUG-LOG" grep -qE '\|REQ\|[0-9]+\|C\|\|config serveis' /var/log/dvelazquez/debug.log
cli firewall desactivar >/dev/null
comprova "servicios: firewall desactivado → Inactivo" grep -q '^firewall|Firewall|inactiu|' <<< "$(cli config serveis)"
cli firewall activar >/dev/null
comprova "servicios: firewall activado → Activo" grep -q '^firewall|Firewall|actiu|' <<< "$(cli config serveis)"
SRV_TFTP=$(mktemp); cp -a "$DVELAZQUEZ/scripts/gestio/tftp.conf" "$SRV_TFTP"
cli gestio tftp activar >/dev/null
comprova "servicios: TFTP activado y en marcha → Activo con su unidad" grep -q '^tftp|Servidor TFTP|actiu|.*|dvelazquez-tftp|[0-9]\+|' <<< "$(cli config serveis)"
systemctl stop dvelazquez-tftp
SRV=$(cli config serveis)
comprova "servicios: TFTP activado pero parado (caído) → Error" grep -q '^tftp|Servidor TFTP|error|' <<< "$SRV"
pag=$(web main/serveis.cgi)
comprova "web: Servicios avisa arriba del servicio con error" bash -c "grep -q 'servicio(s) con error' <<< \"\$1\" && grep -q 'href=\"#srv-tftp\"' <<< \"\$1\"" _ "$pag"
comprova "web: menú de Inicio con el punto rojo del TFTP" grep -q 'id="nav-srv-tftp"[^>]*><span class="srv-punt srv-error">' <<< "$(web main/blanc.cgi)"
install -m 600 "$SRV_TFTP" "$DVELAZQUEZ/scripts/gestio/tftp.conf"; rm -f "$SRV_TFTP"; cli gestio tftp aplicar >/dev/null
comprova "servicios: TFTP desactivado otra vez → Inactivo" grep -q '^tftp|Servidor TFTP|inactiu|' <<< "$(cli config serveis)"
pag=$(web main/serveis.cgi)
comprova "web: Servicios con una tarjeta por servicio (23) y sus grupos" bash -c "[ \"\$(grep -o 'class=\"srv-item ' <<< \"\$1\" | wc -l)\" -eq 23 ] && grep -q '<h3>Panel General</h3>' <<< \"\$1\" && grep -q '<h3>Sistema</h3>' <<< \"\$1\"" _ "$pag"
comprova "web: Servicios en el mismo orden que el Panel General" bash -c "tr -d '\n' <<< \"\$1\" | grep -qE 'id=\"srv-wan\".*id=\"srv-enrutar\".*id=\"srv-lan\".*id=\"srv-firewall\".*id=\"srv-vpn\".*id=\"srv-dhcpcd\"'" _ "$pag"
comprova "web: resumen Activos / Inactivos / Con error y Actualizar cada 15 s" bash -c "grep -q 'data-filtre=\"error\"' <<< \"\$1\" && grep -q 'id=\"srv-auto\"' <<< \"\$1\"" _ "$pag"
menu=$(web main/blanc.cgi)
comprova "web: menú de Inicio: Panel General, Servicios y un acceso por servicio" bash -c "grep -q '>Panel General</a>' <<< \"\$1\" && grep -q 'main/serveis.cgi\" target=\"body\"><span class=\"ico\">&#9776;</span>Servicios</a>' <<< \"\$1\" && [ \"\$(grep -c 'class=\"nav-item nav-srv\"' <<< \"\$1\")\" -eq 23 ] && grep -q 'serveis.cgi#srv-dhcp' <<< \"\$1\"" _ "$menu"
comprova "web: el Panel se llama Panel General" grep -q '<h2>Panel General' <<< "$(web main/estat.cgi)"

######################################################################
seccio "8k. Gestión interna → DNS dinámico (DuckDNS / dyndns2, proveedor simulado)"
######################################################################
# Proveedor simulado en el «ISP» del laboratorio (203.0.113.1:80): DuckDNS
# (/update), dyndns2 (/nic/update) y la IP pública (/ip)
cat > /tmp/proves-ddns.py <<'PYDDNS'
#!/usr/bin/env python3
"""Proveedor de DNS dinámico simulado (DuckDNS + dyndns2 + /ip) para las pruebas.
Archivos: /tmp/fddns.log (peticiones), /tmp/fddns_ip (IP que devuelve /ip; si no, la del cliente)"""
import base64, http.server, sys, urllib.parse
TOKEN = "11111111-2222-3333-4444-555555555555"
USER, PASS = "usu", 'pa"s\\w'
state = {}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, t):
        b = t.encode(); self.send_response(200); self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        g = lambda k: q.get(k, [""])[0]
        cli = self.client_address[0]
        try: ipf = open("/tmp/fddns_ip").read().strip()
        except OSError: ipf = ""
        with open("/tmp/fddns.log", "a") as f: f.write(f"{u.path} {u.query} UA={self.headers.get('User-Agent')} AUTH={self.headers.get('Authorization','')}\n")
        if u.path == "/ip":
            return self.out(ipf or cli)
        if u.path == "/update":
            if g("token") != TOKEN or g("domains") != "proves8k":
                return self.out("KO")
            ip = g("ip") or ipf or cli
            st = "NOCHANGE" if state.get("duck") == ip else "UPDATED"; state["duck"] = ip
            return self.out(f"OK\n{ip}\n\n{st}")
        if u.path == "/nic/update":
            a = self.headers.get("Authorization", "")
            if a != "Basic " + base64.b64encode(f"{USER}:{PASS}".encode()).decode():
                return self.out("badauth")
            if g("hostname") != "proves8k.example.net":
                return self.out("nohost")
            ip = g("myip") or ipf or cli
            r = "nochg" if state.get("dyn") == ip else "good"; state["dyn"] = ip
            return self.out(f"{r} {ip}")
        self.send_response(404); self.end_headers()
http.server.HTTPServer((sys.argv[1], int(sys.argv[2])), H).serve_forever()
PYDDNS
DD_CONF=$(mktemp); cp -a "$DVELAZQUEZ/scripts/gestio/ddns.conf" "$DD_CONF"
rm -f /tmp/fddns.log /tmp/fddns_ip
pc isp python3 /tmp/proves-ddns.py 203.0.113.1 80 >/dev/null 2>&1 &
DD_PID=$!
printf 'URL_DUCKDNS=http://203.0.113.1/update\nURL_IP=http://203.0.113.1/ip\nESQUEMA=http\n' > /run/dvelazquez/ddns_proves
sleep 1
enc() { printf '%s' "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
DD_TOK=11111111-2222-3333-4444-555555555555
comprova "DDNS: de fábrica desactivado, DuckDNS, sin token" bash -c "grep -q '^actiu|0' <<< \"\$1\" && grep -q '^proveidor|duckdns' <<< \"\$1\" && grep -q '^token|0' <<< \"\$1\"" _ "$(cli gestio ddns mostrar)"
comprova "DDNS: no se puede activar sin nombre ni token" grep -q '^Error: no se puede activar: falta' <<< "$(cli gestio ddns activar)"
for a in "dominis=mi.router" "dominis=MAL_nombre" "dominis=a,b,c,d,e,f" "interval=0" "interval=61" "proveidor=noip" "ip=lan" "token=$(enc no-es-un-token)" "token=$(enc 'con espacio')"; do
	comprova "DDNS: valor no válido rechazado ($a)" grep -q '^Error' <<< "$(cli gestio ddns guardar "$a")"
done
r=$(cli gestio ddns guardar dominis=proves8k.duckdns.org "token=$(enc $DD_TOK)")
comprova "DDNS: guardar nombre (se acepta con .duckdns.org) y token" bash -c "grep -q '^OK .*token cambiado' <<< \"\$1\" && grep -q '^DDNS_DOMINIS=proves8k$' '$DVELAZQUEZ/scripts/gestio/ddns.conf'" _ "$r"
comprova "DDNS: el token solo lo lee root y no está en ddns.conf" bash -c "[ \"\$(stat -c '%U %a' /etc/dvelazquez/ddns/token)\" = 'root 600' ] && ! grep -q '$DD_TOK' '$DVELAZQUEZ/scripts/gestio/ddns.conf'"
comprova "DEBUG-LOG: el token sale como ***" bash -c "grep -q 'gestio ddns guardar dominis=proves8k.duckdns.org token=\*\*\*' /var/log/dvelazquez/debug.log && ! grep -qF -e '$DD_TOK' -e '$(enc $DD_TOK)' /var/log/dvelazquez/debug.log"
r=$(cli gestio ddns actualitzar)
comprova "DDNS DuckDNS: Actualizar ahora publica la IP (la que ve el proveedor)" grep -q '^OK DuckDNS: actualizado a 203\.0\.113\.' <<< "$r"
comprova "DDNS DuckDNS: petición con el subdominio, el token, ip vacía y User-Agent propio" grep -q "^/update domains=proves8k&token=$DD_TOK&ip=&verbose=true UA=DVelazquez/" /tmp/fddns.log
comprova_no "DDNS: el token no va en los argumentos de curl (va por stdin con -K -)" grep -E 'curl [^|]*token=' "$DVELAZQUEZ/scripts/gestio/gestio_ddns"
cli gestio ddns activar >/dev/null
comprova "DDNS: activado arranca el temporizador (va con la WAN)" systemctl is-active --quiet dvelazquez-ddns.timer
E=$(cli gestio ddns estat)
comprova "DDNS: estado con la IP publicada y la próxima comprobación" bash -c "grep -q '^actiu|1' <<< \"\$1\" && grep -qE '^darrera_ok\|[0-9]+\|203\.0\.113\.' <<< \"\$1\" && grep -qE '^proper\|[0-9]+' <<< \"\$1\"" _ "$E"
sleep 5
n0=$(grep -c '^/update' /tmp/fddns.log)
comprova "DDNS: la primera comprobación del temporizador no avisa si la IP no ha cambiado" test "$n0" = 1
cli gestio ddns guardar interval=5 >/dev/null; sleep 6
n=$(grep -c '^/update' /tmp/fddns.log)
comprova "DDNS: al cambiar la configuración, la primera comprobación avisa (aunque la IP sea la misma)" test "$n" = "$((n0 + 1))"
cli gestio ddns actualitzar auto >/dev/null
comprova "DDNS: comprobación sin cambio de IP → no avisa al proveedor" test "$(grep -c '^/update' /tmp/fddns.log)" = "$n"
echo 198.51.100.200 > /tmp/fddns_ip
cli gestio ddns actualitzar auto >/dev/null
comprova "DDNS: la IP pública cambia → avisa al proveedor" test "$(grep -c '^/update' /tmp/fddns.log)" = "$((n + 1))"
rm -f /tmp/fddns_ip
comprova "servicios: DNS dinámico Activo" grep -q '^ddns|DNS dinámico|actiu|proves8k.duckdns.org' <<< "$(cli config serveis)"
cli gestio ddns guardar "token=$(enc 99999999-2222-3333-4444-555555555555)" >/dev/null
r=$(cli gestio ddns actualitzar)
comprova "DDNS DuckDNS: token incorrecto (KO) → error claro" grep -q 'DuckDNS rechaza la actualización' <<< "$r"
comprova "servicios: la última actualización falló → Error" grep -q '^ddns|DNS dinámico|error|.*falló' <<< "$(cli config serveis)"
comprova "DDNS: el registro apunta el OK y el error" bash -c "grep -q '|ok|' <<< \"\$1\" && grep -q '|error|' <<< \"\$1\"" _ "$(cli gestio ddns registre)"
r=$(cli gestio ddns guardar proveidor=dyndns2 dominis=proves8k.example.net servidor=203.0.113.1 usuari=usu "token=$(enc 'pa"s\w')")
r=$(cli gestio ddns actualitzar)
comprova "DDNS dyndns2: actualizado (contraseña con comillas y barra)" grep -q '^OK 203.0.113.1: actualizado a 203\.0\.113\.' <<< "$r"
cli gestio ddns guardar ip=wan >/dev/null
r=$(cli gestio ddns actualitzar)
comprova "DDNS dyndns2: IP de la WAN → manda myip con la IP de la WAN" bash -c "grep -q '^OK .*sin cambios' <<< \"\$1\" && tail -n 1 /tmp/fddns.log | grep -qE 'myip=203\.0\.113\.[0-9]+ '" _ "$r"
cli gestio ddns guardar "token=$(enc malo)" >/dev/null
comprova "DDNS dyndns2: badauth → usuario o contraseña incorrectos" grep -q 'usuario o contraseña incorrectos' <<< "$(cli gestio ddns actualitzar)"
cli gestio ddns guardar ip=auto proveidor=duckdns dominis=proves8k "token=$(enc $DD_TOK)" >/dev/null
# Paquete de configuración: lleva ddns.conf pero no el token
P8=/tmp/proves-ddns.tgz; cli config exportar $P8 >/dev/null
comprova "paquete: lleva ddns.conf pero no el token" bash -c "tar -xzOf $P8 ddns.conf | grep -q '^DDNS_DOMINIS=proves8k' && ! tar -xzOf $P8 | grep -q '$DD_TOK'"
TD=$(mktemp -d); tar -xzf $P8 -C "$TD"; echo 'DDNS_DOMINIS=a;reboot' >> "$TD/ddns.conf"; (cd "$TD" && tar -czf /tmp/proves-ddns-mal.tgz -- *)
comprova "paquete con ddns.conf manipulado: rechazado" grep -q 'ddns.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-ddns-mal.tgz)"
rm -rf "$TD" $P8 /tmp/proves-ddns-mal.tgz
# Web
pag=$(web gestio/gestio_ddns.cgi)
comprova "web: página DNS dinámico con estado, guía de DuckDNS, configuración y registro" bash -c "grep -q 'id=\"estat\"' <<< \"\$1\" && grep -q 'id=\"duckdns\"' <<< \"\$1\" && grep -q 'id=\"form-ddns\"' <<< \"\$1\" && grep -q 'id=\"registre\"' <<< \"\$1\" && grep -q 'proves8k.duckdns.org' <<< \"\$1\"" _ "$pag"
comprova "web: el token no sale en la página (solo «guardado»)" bash -c "! grep -q '$DD_TOK' <<< \"\$1\" && grep -q 'guardado · déjalo vacío' <<< \"\$1\"" _ "$pag"
comprova "web: menú de Gestión con DNS dinámico" grep -q 'gestio_ddns.cgi#configuracio' <<< "$(web gestio/gestio-menu.cgi)"
r=$(web_post gestio/gestio_ddns.cgi "accio=desar&proveidor=duckdns&dominis=proves8k&ip=auto&interval=7&token=")
comprova "web: Guardar sin token conserva el token y cambia el intervalo" bash -c "grep -q '^303' <<< \"\$1\" && grep -q '^DDNS_INTERVAL=7' '$DVELAZQUEZ/scripts/gestio/ddns.conf' && grep -q '$DD_TOK' /etc/dvelazquez/ddns/token" _ "$r"
comprova "web: sin el mismo origen se rechaza" grep -q 'origen no válido' <<< "$(curl -s -b "$(sessio "$AUTH")" --data accio=desactivar "$WEB/gestio/gestio_ddns.cgi")"
web_post gestio/gestio_ddns.cgi "accio=desactivar" >/dev/null
comprova "web: Desactivar para el temporizador" bash -c "! systemctl is-active --quiet dvelazquez-ddns.timer && grep -q '^DDNS_ACTIU=0' '$DVELAZQUEZ/scripts/gestio/ddns.conf'"
comprova "WAN: iniciarla arranca el DNS dinámico y pararla lo para" bash -c "grep -q 'gestio\" ddns aplicar' '$DVELAZQUEZ/scripts/wan/wan' && grep -q 'gestio\" ddns aturar' '$DVELAZQUEZ/scripts/wan/wan'"
comprova "desinstalación: para el temporizador del DNS dinámico" grep -q 'dvelazquez-ddns.timer' "$DVELAZQUEZ/install/uninstall_dvz"
comprova "instalador: conserva ddns.conf al reinstalar" grep -q 'scripts/gestio/ddns.conf' "$DVELAZQUEZ/install/install_variables.conf"
# Limpieza
kill "$DD_PID" 2>/dev/null; wait "$DD_PID" 2>/dev/null
cli gestio ddns aturar >/dev/null
install -m 644 "$DD_CONF" "$DVELAZQUEZ/scripts/gestio/ddns.conf"; rm -f "$DD_CONF"
rm -rf /etc/dvelazquez/ddns /var/lib/dvelazquez/ddns
rm -f /run/dvelazquez/ddns_proves /tmp/proves-ddns.py /tmp/fddns.log /tmp/fddns_ip

######################################################################
seccio "8l. Monitor → Equipos de la red (inventario y equipos nuevos)"
######################################################################
# Equipo «desconocido»: una macvlan de pc2 (port2, VLAN 2) con MAC propia en un
# namespace aparte (eqnou), para que pc2 no conteste por ella al ARP del router
EQ_DIR=/var/lib/dvelazquez/equips
EQ_BD="$EQ_DIR/equips.db"
EQ_ESDEV=/var/lib/dvelazquez/esdeveniments
EQ_MAC=02:dd:ee:00:00:42
EQ_IP=10.0.2.242
EQ_ETQ='PLC «Línea 1» <b>&"x"'
eq_enc() { printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
comprova "equipos: la LAN arranca el temporizador del inventario (dvelazquez-equips)" systemctl is-active --quiet dvelazquez-equips.timer
eq_timer=$(systemctl is-active dvelazquez-equips.timer)
# Se guarda el inventario y el registro de eventos que hubiera y se empieza de cero
cli monitor equips aturar >/dev/null
comprova "equipos: aturar para el temporizador" bash -c "! systemctl is-active --quiet dvelazquez-equips.timer"
comprova "diagnóstico: LAN en marcha sin recoger equipos → aviso reparable" grep -q '^avis|equips_aturat|1|' <<< "$(cli config diagnosi)"
EQ_BAK=$(mktemp -d)
[ -d "$EQ_DIR" ] && cp -a "$EQ_DIR" "$EQ_BAK/equips"
[ -f "$EQ_ESDEV" ] && cp -a "$EQ_ESDEV" "$EQ_BAK/esdeveniments"
rm -rf "$EQ_DIR"
ping_pc pc1 10.0.1.1 >/dev/null 2>&1
r=$(cli monitor equips recollir)
comprova "equipos: recogida forzada desde el CLI" grep -qE '^OK Recogida: [1-9][0-9]* equipo\(s\) en la red, [1-9][0-9]* nuevo\(s\)$' <<< "$r"
comprova "equipos: base de datos propia (no la de configuración), solo root" bash -c "[ \"\$(stat -c '%U %a' $EQ_BD)\" = 'root 600' ] && [ -z \"\$(sqlite3 $DVELAZQUEZ/scripts/bd/dvelazquez.db \"SELECT name FROM sqlite_master WHERE name='equip'\")\" ]"
M1=$(pc pc1 cat /sys/class/net/eth0/address)
IP1=$(pc pc1 ip -4 -o addr show dev eth0 | awk '{print $4}' | cut -d/ -f1 | head -n 1)
comprova "equipos: pc1 inventariado con su IP ($IP1), VLAN 1 y puerto port1" grep -qE "^$M1\|([0-9.,]*,)?${IP1//./\\.}(,[0-9.,]*)?\|br0\.1\|port1\|" <<< "$(cli monitor equips mostrar)"
comprova "equipos: primera recogida (inventario vacío) → un solo evento informativo" bash -c "[ \"\$(grep -c '|equips|' $EQ_ESDEV)\" -ge 1 ] && grep '|equips|' $EQ_ESDEV | tail -n 1 | grep -qE '^[0-9]+\|equips\|info\|Inventario de equipos iniciado: [0-9]+ equipo'"
r=$(cli monitor equips aprovar tots)
comprova "equipos: Aprobar todos → ningún equipo nuevo" bash -c "grep -q '^OK [0-9]* equipo(s) aprobado(s)' <<< \"\$1\" && grep -qx 'nous|0' <<< \"\$(echo 'monitor equips estat' | nc -U /run/dvelazquez-srv/ordres.sock)\"" _ "$r"
# Aparece un equipo desconocido en la VLAN 2 (macvlan: módulo del kernel)
modprobe macvlan 2>/dev/null
ip netns add eqnou
pc pc2 ip link add link eth0 name eqnou0 address $EQ_MAC type macvlan mode bridge
pc pc2 ip link set eqnou0 netns eqnou
ip -n eqnou link set lo up; ip -n eqnou addr add $EQ_IP/24 dev eqnou0; ip -n eqnou link set eqnou0 up
comprova "equipos: el equipo de pruebas ($EQ_MAC) llega al router por la VLAN 2" ping_pc eqnou 10.0.2.1
n_esdev=$(grep -c '|equips|avis|Equipo nuevo' "$EQ_ESDEV")
r=$(cli monitor equips recollir)
comprova "equipos: la recogida encuentra 1 equipo nuevo" grep -qE '^OK Recogida: [0-9]+ equipo\(s\) en la red, 1 nuevo\(s\)$' <<< "$r"
comprova "equipos: sale como nuevo con IP, VLAN 2, puerto port2, en línea y sin aprobar" grep -qE "^$EQ_MAC\|$EQ_IP\|br0\.2\|port2\|[^|]*\|MAC local o aleatoria\|[0-9]+\|[0-9]+\|1\|0\|$" <<< "$(cli monitor equips mostrar nous)"
comprova "equipos: estado con 1 equipo nuevo" grep -qx 'nous|1' <<< "$(cli monitor equips estat)"
comprova "equipos: evento de aviso en el registro común (origen equips, nivel avis)" bash -c "[ \"\$(grep -c '|equips|avis|Equipo nuevo' $EQ_ESDEV)\" = \"\$((\$1 + 1))\" ] && grep '|equips|avis|Equipo nuevo' $EQ_ESDEV | tail -n 1 | grep -qE '^[0-9]{10}\|equips\|avis\|Equipo nuevo en .*\(br0\.2\): $EQ_MAC .*IP $EQ_IP, puerto port2'" _ "$n_esdev"
cli monitor equips recollir >/dev/null
comprova "equipos: otra recogida no repite el aviso" test "$(grep -c '|equips|avis|Equipo nuevo' "$EQ_ESDEV")" = "$((n_esdev + 1))"
# Validación
comprova "equipos: MAC no válida rechazada" grep -qE '^Error: (MAC no válida|la orden contiene caracteres no permitidos)' <<< "$(cli "monitor equips aprovar 02:dd:ee:00:00:4z;reboot")"
comprova "equipos: aprobar una MAC que no está en el inventario rechazado" grep -q 'no está en el inventario' <<< "$(cli monitor equips aprovar 02:dd:ee:00:00:99)"
comprova "equipos: etiqueta con | rechazada" grep -q '^Error: etiqueta no válida' <<< "$(cli monitor equips etiqueta $EQ_MAC "$(eq_enc 'a|b')")"
comprova "equipos: etiqueta con salto de línea rechazada" grep -q '^Error: etiqueta no válida' <<< "$(cli monitor equips etiqueta $EQ_MAC "$(eq_enc $'a\nb')")"
comprova "equipos: etiqueta de más de 64 caracteres rechazada" grep -q '^Error: etiqueta no válida' <<< "$(cli monitor equips etiqueta $EQ_MAC "$(eq_enc "$(printf 'x%.0s' {1..65})")")"
comprova "equipos: etiqueta sin codificar (%XX) rechazada" grep -qE '^Error: (etiqueta no válida|la orden contiene caracteres no permitidos)' <<< "$(cli "monitor equips etiqueta $EQ_MAC a';DROP")"
# Web
pag=$(web monitor/monitor_equips.cgi)
comprova "web: página Equipos con resumen, equipos nuevos, filtros e inventario" bash -c "grep -q 'id=\"nous\"' <<< \"\$1\" && grep -q 'id=\"eq-filtres\"' <<< \"\$1\" && grep -q 'id=\"equips\"' <<< \"\$1\" && grep -q 'Nuevos sin aprobar' <<< \"\$1\" && grep -q 'Aprobar todos' <<< \"\$1\" && grep -q 'data-mac=\"$EQ_MAC\"' <<< \"\$1\"" _ "$pag"
comprova "web: filtro por VLAN (VLAN 1 no lista el equipo de la VLAN 2)" bash -c "! grep -q 'data-mac=\"$EQ_MAC\"' <<< \"\$1\" && grep -q 'data-mac=\"$M1\"' <<< \"\$1\"" _ "$(web 'monitor/monitor_equips.cgi?vlan=br0.1')"
comprova "web: menú MONITOR con Equipos y botón en la barra superior" bash -c "grep -q 'monitor_equips.cgi?nous=1' <<< \"\$1\" && grep -q \"onclick='monitor()'\" <<< \"\$2\"" _ "$(web monitor/monitor-menu.cgi)" "$(web main/index-admin.cgi)"
comprova "web: sin el mismo origen se rechaza (y no aprueba nada)" bash -c "curl -s -b '$(sessio "$AUTH")' --data 'accio=aprovar&mac=$EQ_MAC' '$WEB/monitor/monitor_equips.cgi' | grep -q 'origen no válido' && grep -qx 'nous|1' <<< \"\$(echo 'monitor equips estat' | nc -U /run/dvelazquez-srv/ordres.sock)\""
r=$(web_post monitor/monitor_equips.cgi "accio=etiqueta&mac=$EQ_MAC&etiqueta=$(eq_enc "$EQ_ETQ")&f_vlan=br0.2")
comprova "web: etiqueta con caracteres especiales (303, vuelve con el filtro)" grep -q '^303 .*monitor_equips.cgi?m=.*&vlan=br0\.2#equips' <<< "$r"
comprova "equipos: la etiqueta se guarda tal cual" grep -qF "$EQ_MAC|$EQ_IP|" <<< "$(cli monitor equips mostrar | grep -F "|$EQ_ETQ")"
comprova "web: la etiqueta sale escapada (HTML)" grep -qF 'PLC «Línea 1» &lt;b&gt;&amp;&quot;x&quot;' <<< "$(web monitor/monitor_equips.cgi)"
cfg0=$(cli config estat | grep '^canvis|')
r=$(web_post monitor/monitor_equips.cgi "accio=aprovar&mac=$EQ_MAC")
comprova "web: Aprobar (303) → aprobado y sin equipos nuevos" bash -c "grep -q '^303' <<< \"\$1\" && grep -qE '^$EQ_MAC\|.*\|1\|1\|' <<< \"\$(echo 'monitor equips mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\" && grep -qx 'nous|0' <<< \"\$(echo 'monitor equips estat' | nc -U /run/dvelazquez-srv/ordres.sock)\"" _ "$r"
comprova "equipos: aprobar no cuenta como cambio de configuración (no va en Guardar Config)" test "$(cli config estat | grep '^canvis|')" = "$cfg0"
comprova "equipos: el evento de aprobación queda en el registro (info)" grep -qE "\|equips\|info\|Equipo aprobado: $EQ_MAC$" "$EQ_ESDEV"
# Un equipo aprobado que aparece en otra VLAN: aviso
sqlite3 "$EQ_BD" "UPDATE equip SET vlans_vistes = 'br0.10' WHERE mac = '$EQ_MAC';"
n_vlan=$(grep -c "|equips|avis|Equipo aprobado $EQ_MAC .* visto en otra VLAN" "$EQ_ESDEV")
ping_pc eqnou 10.0.2.1 >/dev/null 2>&1; cli monitor equips recollir >/dev/null
comprova "equipos: equipo aprobado visto en otra VLAN → aviso" bash -c "[ \"\$(grep -c '|equips|avis|Equipo aprobado $EQ_MAC .* visto en otra VLAN: .*(br0\.2)' $EQ_ESDEV)\" = $((n_vlan + 1)) ]"
# En línea / desconectado
sqlite3 "$EQ_BD" "UPDATE equip SET darrer = darrer - 600 WHERE mac = '$EQ_MAC';"
comprova "equipos: sin verlo en unos minutos → desconectado" grep -qE "^$EQ_MAC\|.*\|0\|1\|" <<< "$(cli monitor equips mostrar)"
comprova "web: filtro Desconectados lo lista" grep -q "data-mac=\"$EQ_MAC\"" <<< "$(web 'monitor/monitor_equips.cgi?estat=offline')"
# Olvidar: si sigue conectado vuelve a salir como nuevo (y vuelve a avisar)
r=$(web_post monitor/monitor_equips.cgi "accio=oblidar&mac=$EQ_MAC")
comprova "web: Olvidar (303) lo borra del inventario" bash -c "grep -q '^303' <<< \"\$1\" && ! grep -q '^$EQ_MAC|' <<< \"\$(echo 'monitor equips mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\"" _ "$r"
n_mac=$(grep -c "|equips|avis|Equipo nuevo en .*$EQ_MAC" "$EQ_ESDEV")
ping_pc eqnou 10.0.2.1 >/dev/null 2>&1; cli monitor equips recollir >/dev/null
comprova "equipos: olvidado y todavía conectado → vuelve a salir como nuevo con aviso" bash -c "grep -q '^$EQ_MAC|' <<< \"\$(echo 'monitor equips mostrar nous' | nc -U /run/dvelazquez-srv/ordres.sock)\" && [ \"\$(grep -c '|equips|avis|Equipo nuevo en .*$EQ_MAC' $EQ_ESDEV)\" = $((n_mac + 1)) ]"
# DEBUG-LOG, temporizador y Servicios
comprova "DEBUG-LOG: mostrar es una consulta (C) y recollir una acción (A)" bash -c "grep -qE '\|REQ\|[0-9]+\|C\|\|monitor equips mostrar' /var/log/dvelazquez/debug.log && grep -qE '\|REQ\|[0-9]+\|A\|\|monitor equips recollir' /var/log/dvelazquez/debug.log"
t0=$(($(date +%s) + 1))
cli monitor equips aplicar >/dev/null
sleep 8
comprova "equipos: aplicar arranca el temporizador y la primera recogida llega sola" bash -c "systemctl is-active --quiet dvelazquez-equips.timer && [ \"\$(echo 'monitor equips estat' | nc -U /run/dvelazquez-srv/ordres.sock | sed -n 's/^darrera|//p')\" -ge $t0 ]"
comprova "servicios: Inventario de equipos Activo (grupo monitor)" grep -qE '^equips\|Inventario de equipos\|actiu\|.*\|dvelazquez-equips\.timer\|[0-9]*\|/dvelazquez/monitor/monitor_equips\.cgi\|monitor$' <<< "$(cli config serveis)"
comprova "web: Servicios con el grupo Monitor" grep -q '<h3>Monitor</h3>' <<< "$(web main/serveis.cgi)"
comprova "LAN: iniciarla arranca el inventario y pararla lo para" bash -c "[ \"\$(grep -c 'monitor\" equips aplicar' '$DVELAZQUEZ/scripts/lan/lan')\" = 2 ] && grep -q 'monitor\" equips aturar' '$DVELAZQUEZ/scripts/lan/lan'"
comprova "desinstalación: para el temporizador del inventario" grep -q 'dvelazquez-equips.timer' "$DVELAZQUEZ/install/uninstall_dvz"
# Limpieza: equipo de pruebas fuera (también de las tablas del router) e inventario y eventos como estaban
ip netns del eqnou 2>/dev/null
ip neigh del $EQ_IP dev br0.2 2>/dev/null
bridge fdb del $EQ_MAC dev port2 vlan 2 master 2>/dev/null
cli monitor equips aturar >/dev/null
rm -rf "$EQ_DIR"
[ -d "$EQ_BAK/equips" ] && cp -a "$EQ_BAK/equips" "$EQ_DIR"
if [ -f "$EQ_BAK/esdeveniments" ]; then cp -a "$EQ_BAK/esdeveniments" "$EQ_ESDEV"; else rm -f "$EQ_ESDEV"; fi
rm -rf "$EQ_BAK"
[ "$eq_timer" = active ] && cli monitor equips aplicar >/dev/null
seccio "8m. Monitor → Tráfico por equipo y por VLAN"
######################################################################
# Estado de antes (se deja igual al acabar): enrutamiento, datos guardados y si estaba desactivado
TR_DIR=/var/lib/dvelazquez/trafic
TR_BAK=$(mktemp -d); TR_WEB=$(mktemp -d)
TR_ENR=$(cli enrutar estat | head -n 1)
cli monitor trafic aturar >/dev/null
[ -d "$TR_DIR" ] && cp -a "$TR_DIR/." "$TR_BAK/"
[ "$TR_ENR" = ACTIVAT ] || cli enrutar iniciar >/dev/null 2>&1
fw_abans=$(cli firewall estat | grep '^taula|')
r=$(cli monitor trafic activar)
comprova "tráfico: activar → contando (temporizador cada 60 s)" bash -c "grep -q '^OK Tráfico por equipo y por VLAN: contando' <<< \"\$1\" && systemctl is-active --quiet dvelazquez-trafic.timer" _ "$r"
t=$(nft list table inet dvelazquez_trafic 2>/dev/null)
comprova "tráfico: tabla propia inet dvelazquez_trafic en forward (prioridad 50) con sus 4 conjuntos" bash -c "for i in 'set if_entra' 'set if_surt' 'set ip_puja' 'set ip_baixa' 'iifname \"br\*\" update @ip_puja'; do grep -q -- \"\$i\" <<< \"\$1\" || exit 1; done; grep -qE 'hook forward priority (50|filter \+ 50|security);' <<< \"\$1\"" _ "$t"
comprova "tráfico: el firewall sigue como estaba (no se toca inet dvelazquez)" test "$(cli firewall estat | grep '^taula|')" = "$fw_abans"
comprova "tráfico: Firewall → tablas la marca como de DVelázquez" grep -qE '^inet\|dvelazquez_trafic\|1\|[0-9]+\|dvelazquez$' <<< "$(cli firewall taules)"
cli firewall aplicar >/dev/null
comprova "tráfico: recargar el firewall no borra la tabla de tráfico" nft list table inet dvelazquez_trafic
comprova "tráfico: con la tabla cargada la NAT sigue funcionando (pc1 → Internet)" ping_pc pc1 203.0.113.1

# pc1: su IP y la interfaz (VLAN) por la que la ve el router
IP1=$(pc pc1 ip -4 -o addr show dev eth0 | awk '{print $4}' | cut -d/ -f1 | head -n 1)
IF1=$(ip -4 route get "$IP1" 2>/dev/null | grep -o 'dev [^ ]*' | cut -d' ' -f2)
TR_RUTA=$(pc pc1 ip -4 route show default | head -n 1)
if ! ping_pc pc1 203.0.113.1 >/dev/null 2>&1; then
	GW1=$(ip -4 -o addr show dev "$IF1" | awk '{print $4}' | cut -d/ -f1 | head -n 1)
	pc pc1 ip route replace default via "$GW1"
fi
comprova "tráfico: pc1 ($IP1) está en una VLAN del router ($IF1)" bash -c "[[ '$IF1' == br* ]]"

# Suma de una serie desde el minuto en que empieza la prueba: tr_suma <clau> <columna 3=subida 4=bajada>
TR_T0=$(( $(date +%s) / 60 * 60 ))
tr_suma() { cli monitor trafic serie "$1" 1h | awk -F'|' -v t0="$TR_T0" -v c="$2" 'NF == 4 && $1 ~ /^[0-9]+$/ && $1 >= t0 { s += $c } END { print s + 0 }'; }
entre() { [ "$1" -ge "$2" ] && [ "$1" -le "$3" ]; }

cli monitor trafic recollir >/dev/null
p0=$(tr_suma "$IP1" 3); b0=$(tr_suma "$IP1" 4); v0=$(tr_suma "$IF1" 3); tp0=$(tr_suma total 3); tb0=$(tr_suma total 4)
# 20 pings de 1000 bytes: 20 × 1028 bytes (IP) de subida y otros tantos de bajada
pc pc1 ping -q -c 20 -s 1000 -i 0.2 -W 1 203.0.113.1 >/dev/null 2>&1
r=$(cli monitor trafic recollir)
comprova "tráfico: recoger ahora (CLI)" grep -q '^OK Recogido' <<< "$r"
p1=$(tr_suma "$IP1" 3); b1=$(tr_suma "$IP1" 4)
comprova "tráfico: 20 pings de 1000 B → subida de pc1 = 20560 B ($((p1 - p0)))" entre $((p1 - p0)) 20560 24000
comprova "tráfico: 20 pings de 1000 B → bajada de pc1 = 20560 B ($((b1 - b0)))" entre $((b1 - b0)) 20560 24000
comprova "tráfico: la VLAN de pc1 ($IF1) también lo cuenta" bash -c "[ $(( $(tr_suma "$IF1" 3) - v0 )) -ge 20560 ]"
comprova "tráfico: Internet (WAN) lo cuenta en los dos sentidos" bash -c "[ $(( $(tr_suma total 3) - tp0 )) -ge 20560 ] && [ $(( $(tr_suma total 4) - tb0 )) -ge 20560 ]"

# Descarga de 2 MB desde el «Internet» del laboratorio
mkdir -p "$TR_WEB/www"; head -c 2000000 /dev/urandom > "$TR_WEB/www/f.bin"
pc isp python3 -m http.server 8089 --bind 203.0.113.1 --directory "$TR_WEB/www" >/dev/null 2>&1 &
TR_PID=$!
sleep 1
cli monitor trafic ara >/dev/null; sleep 2
n=$(pc pc1 curl -s -o /dev/null -w '%{size_download}' --max-time 20 http://203.0.113.1:8089/f.bin)
A=$(cli monitor trafic ara)
comprova "tráfico: pc1 descarga 2 MB del Internet del laboratorio" test "$n" = 2000000
bps=$(grep "^ip|$IP1|" <<< "$A" | cut -d'|' -f5); dt=$(grep '^dt|' <<< "$A" | cut -d'|' -f2)
comprova "tráfico: ahora → pc1 en su VLAN, bajando ~2 MB en el intervalo (${bps:-0} bit/s en ${dt:-0} s)" bash -c "grep -q '^ip|$IP1|$IF1|' <<< \"\$1\" && awk -v b='${bps:-0}' -v t='${dt:-0}' 'BEGIN { exit !(b * t / 8 >= 1900000 && b * t / 8 <= 2600000) }'" _ "$A"
comprova "tráfico: ahora → Internet y cada VLAN con su velocidad" bash -c "grep -qE '^tot\|[0-9]+\|[1-9][0-9]*$' <<< \"\$1\" && grep -q '^if|$IF1|' <<< \"\$1\"" _ "$A"
cli monitor trafic recollir >/dev/null
b2=$(tr_suma "$IP1" 4)
comprova "tráfico: la descarga suma ~2 MB a la bajada de pc1 ($((b2 - b1)))" entre $((b2 - b1)) 2000000 2400000

# Contadores que vuelven a cero: la tabla se vuelve a crear sin que se entere la recogida
cp /run/dvelazquez/trafic/estat.json "$TR_WEB/estat.json"
nft delete table inet dvelazquez_trafic
cli monitor trafic aplicar >/dev/null
install -m 600 "$TR_WEB/estat.json" /run/dvelazquez/trafic/estat.json
pc pc1 ping -q -c 20 -s 1000 -i 0.2 -W 1 203.0.113.1 >/dev/null 2>&1
cli monitor trafic recollir >/dev/null
b3=$(tr_suma "$IP1" 4)
comprova "tráfico: tabla nueva (contadores a cero) → cuenta solo lo nuevo, sin picos ($((b3 - b2)))" entre $((b3 - b2)) 20560 24000
# Un contador más pequeño que en la lectura anterior (el elemento se ha vuelto a crear)
nft flush set inet dvelazquez_trafic ip_baixa
pc pc1 ping -q -c 10 -s 1000 -i 0.2 -W 1 203.0.113.1 >/dev/null 2>&1
cli monitor trafic recollir >/dev/null
b4=$(tr_suma "$IP1" 4)
comprova "tráfico: contador de un equipo que vuelve a empezar → cuenta desde cero ($((b4 - b3)))" entre $((b4 - b3)) 10280 13000
comprova_no "tráfico: ningún punto negativo" bash -c "echo 'monitor trafic serie $IP1 1h' | nc -U /run/dvelazquez-srv/ordres.sock | awk -F'|' 'NF == 4 && (\$3 < 0 || \$4 < 0)' | grep -q ."

# Consultas
comprova "tráfico: top → pc1 entre los que más usan, con su VLAN" grep -q "^$IP1|$IF1|[0-9]*|[0-9]*|" <<< "$(cli monitor trafic top 5 1h)"
D=$(cli monitor trafic dades 24h 10)
comprova "tráfico: datos de la gráfica de 24 h (puntos de 5 min, Internet, VLAN y equipos)" bash -c "grep -qx 'pas|300' <<< \"\$1\" && grep -q '^s|tot|' <<< \"\$1\" && grep -q '^s|if:$IF1|' <<< \"\$1\" && grep -q '^s|ip:$IP1|' <<< \"\$1\" && grep -q '^top|$IP1|' <<< \"\$1\" && grep -q '^c|' <<< \"\$1\"" _ "$D"
comprova "tráfico: 7 días en puntos de 30 min" grep -qx 'pas|1800' <<< "$(cli monitor trafic serie total 7d)"
comprova "tráfico: la serie se puede pedir por VID (1 = br0.1)" grep -qx 'pas|300' <<< "$(cli monitor trafic serie 1 24h)"
for a in "serie x;y 24h" "serie total 2d" "serie 999.1.1.1 1h" "top 0 24h" "top 5 1y" "dades 24h 99"; do
	comprova "tráfico: valor no válido rechazado ($a)" grep -q '^Error' <<< "$(cli monitor trafic $a)"
done
E=$(cli monitor trafic estat)
comprova "tráfico: estado (activo, tabla, enrutar, equipos vistos, tamaño)" bash -c "for k in 'actiu|1' 'taula|1' 'enrutar|1' 'configurat|1'; do grep -qx \"\$k\" <<< \"\$1\" || exit 1; done; grep -qE '^equips_24h\|[1-9]' <<< \"\$1\" && grep -qE '^mida\|[1-9]' <<< \"\$1\"" _ "$E"
comprova "tráfico: base de datos solo para root" test "$(stat -c '%U %a' $TR_DIR/trafic.db)" = "root 600"
comprova "DEBUG-LOG: las consultas del tráfico son C y sus datos no se registran" bash -c "grep -qE '\|REQ\|[0-9]+\|C\|\|monitor trafic dades 24h 10$' /var/log/dvelazquez/debug.log && grep -q '|RES|[0-9]*|C||\[respuesta no registrada: datos de las gráficas' /var/log/dvelazquez/debug.log"
comprova "servicios: Tráfico Activo (grupo Monitor)" grep -qE '^trafic\|Tráfico por equipo y VLAN \(monitor\)\|actiu\|.*\|dvelazquez-trafic.timer\|[0-9]*\|[^|]*\|monitor$' <<< "$(cli config serveis)"

# Web
pag=$(web monitor/monitor_trafic.cgi)
comprova "web: página Tráfico con Ahora, Internet, VLANs, equipos y estado" bash -c "for i in 'id=\"tr-app\"' 'id=\"ara\"' 'id=\"tr-wan-graf\"' 'id=\"tr-vlans-baixa\"' 'id=\"tr-vlans-puja\"' 'id=\"equips\"' 'id=\"estat\"' 'Ver los datos en una tabla'; do grep -q -- \"\$i\" <<< \"\$1\" || exit 1; done" _ "$pag"
comprova "web: nombres de las VLANs para las gráficas ($IF1)" bash -c "sed -n '/id=\"tr-ifs\"/,/<\/script>/p' <<< \"\$1\" | grep -q '^$IF1|'" _ "$pag"
comprova "web: datos de 24 h por GET" grep -q '^s|tot|' <<< "$(web 'monitor/monitor_trafic_dades.cgi?p=24h')"
comprova "web: velocidad ahora por GET" grep -qE '^tot\|' <<< "$(web 'monitor/monitor_trafic_dades.cgi?ara=1')"
comprova "web: datos con un periodo no válido → 400" test "$(web_codi 'monitor/monitor_trafic_dades.cgi?p=2d;id')" = 400
comprova "web: sin sesión no se pueden leer los datos" bash -c "! command curl -sk 'https://127.0.0.1/dvelazquez/monitor/monitor_trafic_dades.cgi?p=24h' | grep -q '^s|tot|'"
comprova "web: menú Monitor con Tráfico" bash -c "grep -q 'monitor_trafic.cgi#ara' <<< \"\$1\" && grep -q 'monitor_trafic.cgi#equips' <<< \"\$1\"" _ "$(web monitor/monitor-menu.cgi)"
comprova "barra superior: pestaña MONITOR" grep -q ">MONITOR</button>" <<< "$(web main/index-admin.cgi)"
comprova "web: sin el mismo origen se rechaza (y sigue contando)" bash -c "curl -s -b '$(sessio "$AUTH")' --data accio=desactivar '$WEB/monitor/monitor_trafic.cgi' | grep -q 'origen no válido' && systemctl is-active --quiet dvelazquez-trafic.timer"
r=$(web_post monitor/monitor_trafic.cgi "accio=desactivar")
comprova "web: Desactivar → para el temporizador y quita la tabla (303)" bash -c "grep -q '^303' <<< \"\$1\" && ! systemctl is-active --quiet dvelazquez-trafic.timer && ! nft list table inet dvelazquez_trafic && test -e $TR_DIR/desactivat" _ "$r"
comprova "servicios: Tráfico desactivado → Inactivo" grep -q '^trafic|[^|]*|inactiu|Desactivado' <<< "$(cli config serveis)"
comprova "tráfico: desactivado, los datos se conservan" bash -c "[ $(tr_suma "$IP1" 4) -ge $b4 ]"
r=$(web_post monitor/monitor_trafic.cgi "accio=activar")
comprova "web: Activar → vuelve a contar (303)" bash -c "grep -q '^303' <<< \"\$1\" && systemctl is-active --quiet dvelazquez-trafic.timer && nft list table inet dvelazquez_trafic && test ! -e $TR_DIR/desactivat" _ "$r"
# Va con el enrutamiento
cli enrutar aturar >/dev/null 2>&1
comprova "tráfico: enrutar aturar para la recogida y borra la tabla" bash -c "! systemctl is-active --quiet dvelazquez-trafic.timer && ! nft list table inet dvelazquez_trafic"
comprova "servicios: con el enrutamiento parado → Inactivo (arranca con él)" grep -q '^trafic|[^|]*|inactiu|Arranca al iniciar el enrutamiento' <<< "$(cli config serveis)"
cli enrutar iniciar >/dev/null 2>&1
comprova "tráfico: enrutar iniciar la vuelve a arrancar" bash -c "systemctl is-active --quiet dvelazquez-trafic.timer && nft list table inet dvelazquez_trafic"
comprova "tráfico: y la NAT sigue con una sola regla" bash -c "[ \$(iptables -t nat -S POSTROUTING | grep -c MASQUERADE) = 1 ]"
r=$(web_post monitor/monitor_trafic.cgi "accio=buidar")
comprova "web: Borrar los datos guardados (303) → series vacías" bash -c "grep -q '^303' <<< \"\$1\" && grep -qx 'suma|0|0' <<< \"\$(echo 'monitor trafic serie $IP1 24h' | nc -U /run/dvelazquez-srv/ordres.sock)\"" _ "$r"
comprova "desinstalación: para la recogida de tráfico y borra su tabla" bash -c "grep -q 'dvelazquez-trafic.timer' '$DVELAZQUEZ/install/uninstall_dvz' && grep -q 'delete table inet dvelazquez_trafic' '$DVELAZQUEZ/install/uninstall_dvz'"

# Limpieza: servidor de pruebas, ruta de pc1, datos y estado de antes
kill "$TR_PID" 2>/dev/null; wait "$TR_PID" 2>/dev/null
if [ -n "$TR_RUTA" ]; then pc pc1 ip route replace $TR_RUTA 2>/dev/null; else pc pc1 ip route del default 2>/dev/null; fi
cli monitor trafic aturar >/dev/null
rm -rf "$TR_DIR"; mkdir -p "$TR_DIR"; cp -a "$TR_BAK/." "$TR_DIR/"; chmod 750 "$TR_DIR"
rm -rf "$TR_BAK" "$TR_WEB"
if [ "$TR_ENR" = ACTIVAT ]; then cli monitor trafic aplicar >/dev/null; else cli enrutar aturar >/dev/null 2>&1; fi
seccio "8n. Monitor → Vigilancia (latencia y caídas)"
######################################################################
# Objetivos del laboratorio: una IP extra del «ISP» (203.0.113.77, por wan0) que
# se quita y se vuelve a poner para provocar caídas, una IP libre de la VLAN 1
# (10.0.1.253, nunca responde) y la puerta de enlace de la WAN (203.0.113.1).
# Las rondas se fuerzan con «monitor vigila comprovar» en lugar de esperar.
VG_DIR=/var/lib/dvelazquez/vigila
VG_EV=/var/lib/dvelazquez/esdeveniments
VG_COPIA=$(mktemp -d)
cp -a "$DVELAZQUEZ/scripts/monitor/vigila.conf" "$VG_COPIA/vigila.conf"
[ -d "$VG_DIR" ] && cp -a "$VG_DIR" "$VG_COPIA/dades"
[ -f "$VG_EV" ] && cp -a "$VG_EV" "$VG_COPIA/esdeveniments"
cli monitor vigila aturar >/dev/null
rm -rf "$VG_DIR"
# Se empieza desde la configuración de fábrica (la del usuario se restaura al final)
install -m 644 "$DVELAZQUEZ/scripts/config/fabrica/vigila.conf" "$DVELAZQUEZ/scripts/monitor/vigila.conf"
[ "$(cli wan estat | head -n 1)" = ACTIVAT ] || { cli wan iniciar >/dev/null 2>&1; espera_wan; }
enc() { printf '%s' "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
# Campo de un objetivo en «estat»: objectiu|id|tipus|nom|ip|ip_ef|estat|des_de|rtt|perdua|t|motiu
vg_camp() { cli monitor vigila estat | awk -F'|' -v id="$1" -v c="$2" '$1 == "objectiu" && $2 == id {print $c}'; }
vg_estat() { vg_camp "$1" 7; }
vg_ronda() { cli monitor vigila comprovar >/dev/null; }
vg_ev_nous() { tail -n +"$((VG_N_EV + 1))" "$VG_EV" 2>/dev/null; }

M=$(cli monitor vigila mostrar)
comprova "vigilancia: de fábrica desactivada, cada 30 s, puerta de enlace + 1.1.1.1 + 8.8.8.8" bash -c "grep -qx 'actiu|0' <<< \"\$1\" && grep -qx 'interval|30' <<< \"\$1\" && grep -qx 'objectiu|1|pe|Puerta de enlace de la WAN|auto' <<< \"\$1\" && grep -qx 'objectiu|2|internet|Cloudflare DNS|1.1.1.1' <<< \"\$1\" && grep -qx 'objectiu|3|internet|Google DNS|8.8.8.8' <<< \"\$1\"" _ "$M"
cli monitor vigila estat >/dev/null
comprova "vigilancia: mostrar y estat son consultas (C) en el DEBUG-LOG" bash -c "grep -qE '\|REQ\|[0-9]+\|C\|\|monitor vigila mostrar' /var/log/dvelazquez/debug.log && grep -qE '\|REQ\|[0-9]+\|C\|\|monitor vigila estat' /var/log/dvelazquez/debug.log"
# Validación
for a in interval=5 interval=601 paquets=0 baixa=11 perdua=0 perdua=101 rtt=abc actiu=1 foo=1 'rtt=1;reboot'; do
	comprova "vigilancia: configuración no válida rechazada ($a)" grep -q '^Error' <<< "$(cli monitor vigila guardar "$a")"
done
for a in "$(enc PLC) 10.0.2.300" "$(enc PLC) 127.0.0.1" "$(enc PLC) 224.0.0.1" "$(enc PLC) 1.1.1.1" "$(enc 'a|b') 10.0.2.9" "$(enc '   ') 10.0.2.9" "PLC<b> 10.0.2.9" "$(enc PLC) 10.0.2.9 raro" "$(enc PLC) pe" "$(enc 'un nombre larguísimo que pasa de los cuarenta caracteres') 10.0.2.9"; do
	comprova "vigilancia: objetivo no válido rechazado ($a)" grep -q '^Error' <<< "$(cli monitor vigila afegir $a)"
done
comprova "vigilancia: no se puede borrar un objetivo que no existe" grep -q '^Error' <<< "$(cli monitor vigila esborrar 99)"
comprova "vigilancia: la configuración no cambia con los valores rechazados" cmp -s "$DVELAZQUEZ/scripts/config/fabrica/vigila.conf" "$DVELAZQUEZ/scripts/monitor/vigila.conf"

# Objetivos de la prueba (fuera los de Internet: el laboratorio no tiene Internet real)
cli monitor vigila esborrar 2 >/dev/null; cli monitor vigila esborrar 3 >/dev/null
comprova "vigilancia: guardar baixa=2 puja=2 paquets=3" grep -q '^OK' <<< "$(cli monitor vigila guardar baixa=2 puja=2 paquets=3)"
pc isp ip addr add 203.0.113.77/24 dev isp0 2>/dev/null
r=$(cli monitor vigila afegir "$(enc 'ISP prueba')" 203.0.113.77)
VG_OK=$(sed -n 's/^OK Objetivo añadido (\([0-9]*\)).*/\1/p' <<< "$r")
comprova "vigilancia: añadir un equipo (ISP prueba, 203.0.113.77)" test -n "$VG_OK"
r=$(cli monitor vigila afegir "$(enc 'Cámara ñ (prueba)')" 10.0.1.253)
VG_KO=$(sed -n 's/^OK Objetivo añadido (\([0-9]*\)).*/\1/p' <<< "$r")
comprova "vigilancia: añadir un equipo con acentos y espacios en el nombre" bash -c "[ -n '$VG_KO' ] && grep -q '^objectiu|$VG_KO|equip|Cámara ñ (prueba)|10.0.1.253$' <<< \"\$1\" && grep -q '^VIGILA_OBJECTIU=$VG_KO,equip,C%C3%A1mara%20%C3%B1%20%28prueba%29,10.0.1.253$' '$DVELAZQUEZ/scripts/monitor/vigila.conf'" _ "$(cli monitor vigila mostrar)"
comprova "vigilancia: la misma IP dos veces se rechaza" grep -q '^Error: la IP 203.0.113.77 ya está' <<< "$(cli monitor vigila afegir Otro 203.0.113.77)"

VG_N_EV=$(cat "$VG_EV" 2>/dev/null | wc -l)
r=$(cli monitor vigila comprovar)
comprova "ronda 1: OK con el resumen" grep -q '^OK Comprobación hecha: 3 objetivo(s): 2 activo(s), 0 caído(s)' <<< "$r"
comprova "ronda 1: la puerta de enlace de la WAN (203.0.113.1) responde" test "$(vg_camp 1 6)|$(vg_estat 1)" = "203.0.113.1|amunt"
comprova "ronda 1: ISP prueba activo con latencia (ms) y pérdida 0 %" bash -c "[ \"\$1\" = amunt ] && [[ \"\$2\" =~ ^[0-9]+\.[0-9]{2}$ ]] && [ \"\$3\" = 0 ]" _ "$(vg_estat "$VG_OK")" "$(vg_camp "$VG_OK" 9)" "$(vg_camp "$VG_OK" 10)"
comprova "histéresis: el equipo que no responde no cae con 1 ronda (comprobando)" test "$(vg_estat "$VG_KO")|$(vg_camp "$VG_KO" 10)" = "desconegut|100"
vg_ronda
comprova "histéresis: cae a la 2.ª ronda sin respuesta (baixa=2)" test "$(vg_estat "$VG_KO")" = baixa
comprova "eventos: la caída se apunta como error (origen vigila)" grep -qE '^[0-9]+\|vigila\|error\|Caído: Cámara ñ \(prueba\) \(10\.0\.1\.253\): ' <<< "$(vg_ev_nous)"
# Caída y vuelta de un equipo que respondía
pc isp ip addr del 203.0.113.77/24 dev isp0
vg_ronda
comprova "histéresis: 1 ronda sin respuesta no basta para darlo por caído" test "$(vg_estat "$VG_OK")" = amunt
vg_ronda
comprova "histéresis: con 2 rondas sin respuesta, caído" test "$(vg_estat "$VG_OK")" = baixa
comprova "Servicios… resumen: 2 caídos con su nombre" grep -q '^caiguts|.*ISP prueba (203.0.113.77)' <<< "$(cli monitor vigila resum)"
pc isp ip addr add 203.0.113.77/24 dev isp0
vg_ronda
comprova "histéresis: 1 ronda buena no basta para darlo por recuperado (puja=2)" test "$(vg_estat "$VG_OK")" = baixa
vg_ronda
comprova "histéresis: con 2 rondas buenas, activo otra vez" test "$(vg_estat "$VG_OK")" = amunt
comprova "eventos: caída (error) y recuperación (info) con lo que ha durado" grep -qE '\|vigila\|info\|Recuperado: ISP prueba \(203\.0\.113\.77\) tras [0-9]+ (s|min)' <<< "$(vg_ev_nous)"
comprova "eventos: formato epoch|origen|nivel|texto" bash -c "! grep -vqE '^[0-9]{10}\|[a-z]+\|(info|avis|error)\|.+' <<< \"\$1\"" _ "$(vg_ev_nous)"
# Degradado: el «ISP» descarta uno de cada dos pings a 203.0.113.77
pc isp nft add table ip vgprova
pc isp nft add chain ip vgprova entrada '{ type filter hook input priority 0; }'
pc isp nft add rule ip vgprova entrada ip daddr 203.0.113.77 icmp type echo-request numgen inc mod 2 == 0 drop
vg_ronda; vg_ronda
comprova "degradado: perdiendo paquetes (≥ 20 %) 2 rondas → degradado, con la pérdida" bash -c "[ \"\$1\" = degradat ] && [ \"\$2\" -ge 20 ] && [ \"\$2\" -lt 100 ]" _ "$(vg_estat "$VG_OK")" "$(vg_camp "$VG_OK" 10)"
comprova "eventos: el degradado se apunta como avis" grep -qE '\|vigila\|avis\|Degradado: ISP prueba \(203\.0\.113\.77\): pérdida [0-9]+ %' <<< "$(vg_ev_nous)"
pc isp nft delete table ip vgprova
vg_ronda; vg_ronda
comprova "degradado: sin pérdida 2 rondas → activo (info «Normal otra vez»)" bash -c "[ \"\$1\" = amunt ] && grep -q '|vigila|info|Normal otra vez: ISP prueba' <<< \"\$2\"" _ "$(vg_estat "$VG_OK")" "$(vg_ev_nous)"
# Series e historial
S=$(cli monitor vigila serie "$VG_OK" 24h)
comprova "serie 24 h: id|t|rtt|rtt_max|pérdida cada 5 min, con la caída (100 %)" bash -c "grep -qE '^$VG_OK\|[0-9]+\|[0-9.]*\|[0-9.]*\|[0-9]+$' <<< \"\$1\" && ! grep -vqE '^$VG_OK\|' <<< \"\$1\" && awk -F'|' '\$5 > 0 {f = 1} END {exit !f}' <<< \"\$1\"" _ "$S"
comprova "serie del que no responde: sin latencia y 100 % de pérdida" grep -qE "^$VG_KO\|[0-9]+\|\|\|100$" <<< "$(cli monitor vigila serie "$VG_KO" 24h)"
comprova "serie 7 días (resumen por horas)" grep -qE "^$VG_OK\|[0-9]+\|[0-9.]+\|" <<< "$(cli monitor vigila serie tots 7d)"
comprova "serie: objetivo o rango no válido" bash -c "grep -q '^Error' <<< \"\$1\" && grep -q '^Error' <<< \"\$2\"" _ "$(cli monitor vigila serie '1;x' 24h)" "$(cli monitor vigila serie 1 30d)"
H=$(cli monitor vigila historial)
comprova "historial: la caída de ISP prueba con inicio, fin y duración; la del otro, abierta" bash -c "grep -qE '^[0-9]+\|[0-9]+\|$VG_OK\|ISP prueba\|203\.0\.113\.77\|baixa\|[0-9]+$' <<< \"\$1\" && grep -qE '^[0-9]+\|\|$VG_KO\|Cámara ñ \(prueba\)\|10\.0\.1\.253\|baixa\|[0-9]+$' <<< \"\$1\" && grep -qE '\|$VG_OK\|ISP prueba\|203\.0\.113\.77\|degradat\|' <<< \"\$1\"" _ "$H"
comprova "base de datos solo de root en /var/lib/dvelazquez/vigila" test "$(stat -c '%U %a' $VG_DIR/vigila.db)" = "root 600"
# Internet: con un objetivo de Internet que responde
r=$(cli monitor vigila afegir "$(enc 'ISP como Internet')" 203.0.113.1 internet)
VG_IN=$(sed -n 's/^OK Objetivo añadido (\([0-9]*\)).*/\1/p' <<< "$r")
vg_ronda
comprova "¿hay Internet?: sí si responde algún objetivo de Internet" grep -qx 'internet|1' <<< "$(cli monitor vigila estat)"
# Activar: temporizador
comprova "activar arranca el temporizador dvelazquez-vigila" bash -c "grep -q '^OK Vigilancia activada' <<< \"\$1\" && systemctl is-active --quiet dvelazquez-vigila.timer" _ "$(cli monitor vigila activar)"
d0=$(cli monitor vigila estat | sed -n 's/^darrera|//p')
sleep 6
comprova "el temporizador hace las rondas solo" test "$(cli monitor vigila estat | sed -n 's/^darrera|//p')" -gt "$d0"
comprova "servicios: Vigilancia con error diciendo qué objetivo está caído" grep -q '^vigila|Vigilancia|error|Caído: Cámara ñ (prueba) (10.0.1.253)' <<< "$(cli config serveis)"
comprova "panel general: ¿Hay Internet? Sí" grep -q '¿Hay Internet?</span><a href="/dvelazquez/monitor/monitor_vigila.cgi"><span class="badge badge-ok">' <<< "$(web main/estat.cgi)"
# WAN detenida: lo que sale por la WAN en pausa, la LAN se sigue vigilando
cli wan aturar >/dev/null 2>&1
vg_ronda
comprova "WAN detenida: la puerta de enlace, Internet y el equipo de detrás de la WAN en pausa" test "$(vg_estat 1)|$(vg_estat "$VG_IN")|$(vg_estat "$VG_OK")" = "pausa|pausa|pausa"
comprova "WAN detenida: el equipo de la LAN se sigue vigilando" test "$(vg_estat "$VG_KO")" = baixa
comprova "WAN detenida: ¿hay Internet? en pausa" grep -qx 'internet|pausa' <<< "$(cli monitor vigila estat)"
cli wan iniciar >/dev/null 2>&1; espera_wan
vg_ronda
comprova "WAN iniciada otra vez: vuelve a vigilar lo de la WAN" test "$(vg_estat 1)|$(vg_estat "$VG_OK")" = "amunt|amunt"
# Web
pag=$(web monitor/monitor_vigila.cgi)
comprova "web: página Vigilancia con estado, una tarjeta por objetivo, añadir, historial y configuración" bash -c "grep -q 'id=\"estat\"' <<< \"\$1\" && [ \"\$(grep -c 'class=\"card vg-tile ' <<< \"\$1\")\" -eq 4 ] && grep -q 'id=\"afegir\"' <<< \"\$1\" && grep -q 'id=\"historial\"' <<< \"\$1\" && grep -q 'id=\"configuracio\"' <<< \"\$1\" && grep -q 'Cámara ñ (prueba)' <<< \"\$1\"" _ "$pag"
comprova "web: estado con icono y texto (Caído) y gráfica por objetivo" bash -c "grep -q 'badge-err\"><span aria-hidden=\"true\">&#10005;</span> Caído' <<< \"\$1\" && grep -q 'class=\"vg-graf\" data-id=\"$VG_OK\"' <<< \"\$1\" && grep -q 'Ver como tabla' <<< \"\$1\"" _ "$pag"
comprova "web: series para las gráficas (texto, id|t|rtt|max|pérdida)" bash -c "grep -q '^ara|[0-9]*' <<< \"\$1\" && grep -qE '^$VG_OK\|[0-9]+\|' <<< \"\$1\"" _ "$(web 'monitor/monitor_vigila.cgi?serie=tots&rang=7d')"
comprova "web: menú MONITOR en la barra superior" grep -q "onclick='monitor()'" <<< "$(web main/index-admin.cgi)"
comprova "web: menú de Monitor con Vigilancia" grep -q 'monitor_vigila.cgi#historial' <<< "$(web monitor/monitor-menu.cgi)"
r=$(web_post monitor/monitor_vigila.cgi "accio=afegir&tipus=equip&nom=Web+%C3%B1+%3Cb%3E&ip=10.0.1.252")
comprova "web: añadir un objetivo (nombre con < > codificado) y redirigir" bash -c "grep -q '^303' <<< \"\$1\" && grep -q '|equip|Web ñ <b>|10.0.1.252$' <<< \"\$2\"" _ "$r" "$(cli monitor vigila mostrar)"
comprova "web: el nombre sale escapado" grep -q 'Web ñ &lt;b&gt;' <<< "$(web monitor/monitor_vigila.cgi)"
VG_WEB=$(cli monitor vigila mostrar | awk -F'|' '$4 == "Web ñ <b>" {print $2}')
r=$(web_post monitor/monitor_vigila.cgi "accio=afegir&tipus=equip&nom=X&ip=10.0.1.999")
comprova "web: IP no válida rechazada (vuelve con el error)" bash -c "grep -q '^303 .*&e=%45%72%72%6f%72' <<< \"\$1\" && ! grep -q '10.0.1.999' '$DVELAZQUEZ/scripts/monitor/vigila.conf'" _ "$r"
comprova "web: sin el mismo origen se rechaza" bash -c "grep -q 'origen no válido' <<< \"\$1\" && grep -q '|Web ñ <b>|' <<< \"\$2\"" _ "$(curl -s -b "$(sessio "$AUTH")" --data "accio=esborrar&id=$VG_WEB" "$WEB/monitor/monitor_vigila.cgi")" "$(cli monitor vigila mostrar)"
r=$(web_post monitor/monitor_vigila.cgi "accio=esborrar&id=$VG_WEB")
comprova "web: quitar un objetivo" bash -c "grep -q '^303' <<< \"\$1\" && ! grep -q '|Web ñ <b>|' <<< \"\$2\"" _ "$r" "$(cli monitor vigila mostrar)"
r=$(web_post monitor/monitor_vigila.cgi "accio=desar&interval=20&paquets=3&baixa=2&puja=2&perdua=25&rtt=200")
comprova "web: guardar la configuración (y aplicarla: el temporizador sigue)" bash -c "grep -q '^303' <<< \"\$1\" && grep -qx 'VIGILA_INTERVAL=20' '$DVELAZQUEZ/scripts/monitor/vigila.conf' && grep -qx 'VIGILA_RTT=200' '$DVELAZQUEZ/scripts/monitor/vigila.conf' && systemctl is-active --quiet dvelazquez-vigila.timer" _ "$r"
cli monitor vigila esborrar "$VG_KO" >/dev/null
comprova "servicios: sin caídos → Vigilancia activa" grep -q '^vigila|Vigilancia|actiu|' <<< "$(cli config serveis)"
# Paquete de configuración: lleva vigila.conf y se valida al importar
P8=/tmp/proves-vigila.tgz; cli config exportar $P8 >/dev/null
comprova "paquete: lleva vigila.conf" bash -c "tar -xzOf $P8 vigila.conf | grep -q '^VIGILA_OBJECTIU=$VG_OK,equip,ISP%20prueba,203.0.113.77$'"
comprova "paquete con vigila.conf correcto: válido" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar $P8)"
for l in 'VIGILA_OBJECTIU=90,equip,a;reboot,10.0.2.3' 'VIGILA_OBJECTIU=90,equip,PLC,10.0.2.300' 'VIGILA_OBJECTIU=90,equip,PLC%7C,10.0.2.3' 'VIGILA_INTERVAL=$(id)' 'VIGILA_OTRA=1'; do
	TD=$(mktemp -d); tar -xzf $P8 -C "$TD"; echo "$l" >> "$TD/vigila.conf"; (cd "$TD" && tar -czf /tmp/proves-vigila-mal.tgz -- *)
	comprova "paquete con vigila.conf manipulado ($l): rechazado" grep -q 'vigila.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-vigila-mal.tgz)"
	rm -rf "$TD"
done
rm -f $P8 /tmp/proves-vigila-mal.tgz
# Desactivar
comprova "desactivar para el temporizador" bash -c "grep -q '^OK Vigilancia desactivada' <<< \"\$1\" && ! systemctl is-active --quiet dvelazquez-vigila.timer && grep -qx 'VIGILA_ACTIU=0' '$DVELAZQUEZ/scripts/monitor/vigila.conf'" _ "$(cli monitor vigila desactivar)"
comprova "servicios: Vigilancia desactivada → Inactivo" grep -q '^vigila|Vigilancia|inactiu|' <<< "$(cli config serveis)"
comprova "Guardar Config: vigila.conf entra en la configuración guardada" grep -q 'monitor/vigila.conf' "$DVELAZQUEZ/scripts/config/config"
comprova "arranque: config arrencar aplica la vigilancia" grep -q 'monitor" vigila aplicar' "$DVELAZQUEZ/scripts/config/config"
comprova "desinstalación: para el temporizador de la vigilancia" grep -q 'dvelazquez-vigila.timer' "$DVELAZQUEZ/install/uninstall_dvz"
comprova "instalador: conserva vigila.conf al reinstalar" grep -q 'scripts/monitor/vigila.conf' "$DVELAZQUEZ/install/install_variables.conf"
# Limpieza: configuración, datos, eventos y la IP del «ISP» como estaban
cli monitor vigila aturar >/dev/null
pc isp ip addr del 203.0.113.77/24 dev isp0 2>/dev/null
pc isp nft delete table ip vgprova 2>/dev/null
install -m 644 "$VG_COPIA/vigila.conf" "$DVELAZQUEZ/scripts/monitor/vigila.conf"
rm -rf "$VG_DIR"
[ -d "$VG_COPIA/dades" ] && cp -a "$VG_COPIA/dades" "$VG_DIR"
if [ -f "$VG_COPIA/esdeveniments" ]; then cp -a "$VG_COPIA/esdeveniments" "$VG_EV"; else rm -f "$VG_EV"; fi
cli monitor vigila aplicar >/dev/null
rm -rf "$VG_COPIA"
seccio "8o. DNS local y bloqueo de publicidad"
######################################################################
# Sin Internet: un DNS de Internet simulado en el «ISP» (203.0.113.1:5300; el 53
# es del dnsmasq del laboratorio) y las listas servidas por HTTP desde el «ISP»
# (archivo de pruebas /run/dvelazquez/dns_proves). Las consultas y el DHCPDISCOVER
# se hacen con python3 desde los PCs (no hay dig)
cat > /tmp/proves-dns.py <<'PYDNS'
#!/usr/bin/env python3
"""Ayudante de las pruebas del DNS local (sin dig ni clientes DHCP):
  q <servidor> <nombre> [puerto]     consulta A: «NOERROR 1.2.3.4», «NXDOMAIN -» o «SIN_RESPUESTA»
  upstream <ip> <puerto> <registro>  DNS de Internet simulado: todo A es 93.184.215.7
  dhcp <interfaz>                    DHCPDISCOVER (MAC inventada): «dns=... domini=...»"""
import random, socket, struct, sys, time

def salta_nom(d, i):
    while True:
        l = d[i]
        if l == 0:
            return i + 1
        if l & 0xC0 == 0xC0:
            return i + 2
        i += l + 1

def consulta(servidor, nom, port=53):
    tid = random.randint(0, 65535)
    p = struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    for e in nom.rstrip(".").split("."):
        p += bytes([len(e)]) + e.encode()
    p += b"\0" + struct.pack(">HH", 1, 1)
    for _ in range(2):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1.5)
        try:
            s.sendto(p, (servidor, port))
            while True:
                d = s.recv(4096)
                if len(d) >= 12 and struct.unpack(">H", d[:2])[0] == tid:
                    break
        except OSError:
            s.close()
            continue
        rcode = d[3] & 15
        an = struct.unpack(">H", d[6:8])[0]
        i = salta_nom(d, 12) + 4
        ips = []
        for _ in range(an):
            i = salta_nom(d, i)
            t, _c, _ttl, n = struct.unpack(">HHIH", d[i:i + 10])
            i += 10
            if t == 1 and n == 4:
                ips.append(socket.inet_ntoa(d[i:i + 4]))
            i += n
        noms = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN", 5: "REFUSED"}
        print(noms.get(rcode, "RCODE%d" % rcode), ",".join(ips) or "-")
        return
    print("SIN_RESPUESTA")

def upstream(ip, port, registre):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((ip, int(port)))
    while True:
        d, a = s.recvfrom(4096)
        try:
            i, parts = 12, []
            while d[i]:
                parts.append(d[i + 1:i + 1 + d[i]].decode("ascii", "replace"))
                i += d[i] + 1
            qtype = struct.unpack(">H", d[i + 1:i + 3])[0]
            fi = i + 5
        except (IndexError, struct.error):
            continue
        with open(registre, "a") as f:
            f.write(".".join(parts).lower() + "\n")
        resp = b""
        an = 0
        if qtype == 1:
            resp = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + socket.inet_aton("93.184.215.7")
            an = 1
        s.sendto(d[:2] + struct.pack(">HHHHH", 0x8180, 1, an, 0, 0) + d[12:fi] + resp, a)

def dhcp(iface):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.SOL_SOCKET, 25, iface.encode() + b"\0")   # SO_BINDTODEVICE
    s.bind(("", 68))
    mac = bytes([2, 0, 0, 0x8a, random.randint(0, 255), random.randint(0, 255)])
    xid = random.randint(0, 0xFFFFFFFF)
    p = struct.pack(">BBBBIHH", 1, 1, 6, 0, xid, 0, 0x8000) + b"\0" * 16 + mac + b"\0" * 10 + b"\0" * 192
    p += b"\x63\x82\x53\x63" + bytes([53, 1, 1, 55, 4, 1, 3, 6, 15, 255])
    # Hasta 20 s: el servidor DHCP puede estar reiniciándose tras un cambio
    fi = time.time() + 20
    while time.time() < fi:
        s.sendto(p, ("255.255.255.255", 67))
        s.settimeout(2)
        try:
            while True:
                d = s.recv(4096)
                if len(d) > 240 and d[0] == 2 and struct.unpack(">I", d[4:8])[0] == xid:
                    break
        except OSError:
            continue
        i, dns, dom = 240, "-", "-"
        while i < len(d) and d[i] != 255:
            if d[i] == 0:
                i += 1
                continue
            o, n = d[i], d[i + 1]
            v = d[i + 2:i + 2 + n]
            if o == 6:
                dns = ",".join(socket.inet_ntoa(v[j:j + 4]) for j in range(0, n, 4))
            elif o == 15:
                dom = v.decode("ascii", "replace").rstrip("\0")
            i += 2 + n
        print("dns=%s domini=%s" % (dns, dom))
        return
    print("SIN_RESPUESTA")

if sys.argv[1] == "q":
    consulta(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 53)
elif sys.argv[1] == "upstream":
    upstream(sys.argv[2], sys.argv[3], sys.argv[4])
elif sys.argv[1] == "dhcp":
    dhcp(sys.argv[2])
PYDNS
D_DB="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
D_CONF=$(mktemp); cp -a "$DVELAZQUEZ/scripts/gestio/dns.conf" "$D_CONF"
D_COPIA=$(mktemp -d)
[ -d /var/lib/dvelazquez/dns ] && mv /var/lib/dvelazquez/dns "$D_COPIA/dades"
D_DHCP=$(sqlite3 "$D_DB" ".mode insert dhcp" "SELECT * FROM dhcp;"; sqlite3 "$D_DB" ".mode insert dhcp_reserva" "SELECT * FROM dhcp_reserva;")
D_PC5_IPS=$(pc pc5 ip -4 -o addr show dev eth0 | awk '{print $4}')
D_PC5_GW=$(pc pc5 ip -4 route show default | awk '{print $3; exit}')
# Las listas de pruebas: una buena, una con líneas maliciosas y una sin ningún dominio
D_WWW=$(mktemp -d); chmod 755 "$D_WWW"
cat > "$D_WWW/llista1.txt" <<'L'
# Lista de pruebas (formato hosts y otros)
0.0.0.0 ads.proves8o.test
127.0.0.1 tracker.proves8o.test
0.0.0.0 permes.proves8o.test
||adblock.proves8o.test^
*.wild.proves8o.test
L
cat > "$D_WWW/mala.txt" <<'L'
0.0.0.0 mal1.proves8o.test
0.0.0.0 bo.proves8o.test # comentario al final
evil.proves8o.test/#
server=/injectat.proves8o.test/6.6.6.6
address=/injectat2.proves8o.test/6.6.6.6
conf-file=/etc/shadow
0.0.0.0 espai .proves8o.test
injectat3.proves8o.test#
6.6.6.6 injectat4.proves8o.test
-injectat5.proves8o.test
mal2.proves8o.test
l
L
printf 'server=/a.proves8o.test/6.6.6.6\n<script>\n../../etc/passwd\n' > "$D_WWW/buida.txt"
chmod 644 "$D_WWW"/*.txt
rm -f /tmp/proves-dns-up.log
pc isp python3 /tmp/proves-dns.py upstream 203.0.113.1 5300 /tmp/proves-dns-up.log >/dev/null 2>&1 &
D_UP=$!
pc isp python3 -m http.server 8053 --bind 203.0.113.1 --directory "$D_WWW" >/dev/null 2>&1 &
D_HTTP=$!
printf 'URL_OISD_SMALL=http://203.0.113.1:8053/llista1.txt\nURL_URLHAUS=http://203.0.113.1:8053/mala.txt\n' > /run/dvelazquez/dns_proves
chmod 644 /run/dvelazquez/dns_proves
sleep 1
q() { pc "$1" python3 /tmp/proves-dns.py q "$2" "$3"; }
enc() { printf '%s' "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
# VLAN de pc1 (la de su puerta de enlace) y la de pc5 (la sin etiquetar de port5)
D_GW1=$(pc pc1 ip -4 route show default | awk '{print $3; exit}'); D_GW1=${D_GW1:-10.0.1.1}
D_IF1=$(cli gestio dns vlans | awk -F'|' -v g="$D_GW1" '$2 == g {print $1; exit}')
D_P1=${D_GW1%.*}
IFS='|' read -r _ _ _ _ D_VID5 _ D_BR5 _ <<< "$(cli lan configurar bridge mostrar ports | grep '^port5|')"
D_IF5="${D_BR5:-br0}.$D_VID5"
D_GW5=$(cli gestio dns vlans | awk -F'|' -v i="$D_IF5" '$1 == i {print $2; exit}')
D_P5=${D_GW5%.*}
D_WAN=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | cut -d/ -f1 | head -n 1)

# Configuración y validación (de fábrica: desactivado, OISD small, bloqueo con 0.0.0.0)
install -m 644 "$DVELAZQUEZ/scripts/config/fabrica/dns.conf" "$DVELAZQUEZ/scripts/gestio/dns.conf"
comprova "DNS local: de fábrica desactivado, con bloqueo (0.0.0.0) y OISD small" bash -c "grep -qx 'actiu|0' <<< \"\$1\" && grep -qx 'bloqueig|1' <<< \"\$1\" && grep -qx 'resposta|nul' <<< \"\$1\" && grep -qx 'llistes|oisd-small' <<< \"\$1\" && grep -qx 'domini|lan' <<< \"\$1\"" _ "$(cli gestio dns mostrar)"
comprova "DNS local: VLANs de pc1 ($D_IF1, $D_GW1) y de pc5 ($D_IF5, $D_GW5) encontradas" test -n "$D_IF1" -a -n "$D_GW5"
for a in "servidors=1.1.1.1;reboot" "servidors=0.0.0.0" "servidors=1.1.1.1#99999" "domini=a/b" "domini=local" "bloqueig=2" "resposta=redirigir" "llistes=desconeguda" "vlans=$D_IF1:tot" "vlans=$D_IF1:no,$D_IF1:dns" "registre=si" "clau=1"; do
	comprova "DNS local: valor no válido rechazado ($a)" grep -q '^Error' <<< "$(cli gestio dns guardar "$a")"
done
comprova "DNS local: lista propia http:// rechazada (solo HTTPS)" grep -q '^Error' <<< "$(cli gestio dns url afegir "$(enc http://203.0.113.1:8053/llista1.txt)")"
comprova "DNS local: lista propia con ?consulta rechazada" grep -q '^Error' <<< "$(cli gestio dns url afegir "$(enc 'https://ejemplo.org/l.txt?a=1')")"
for d in "a/b.com" "-mal.com" "con espacio.com" "x.123" "solo"; do
	comprova "DNS local: dominio propio no válido rechazado ($d)" grep -q '^Error' <<< "$(cli gestio dns permetre "$(enc "$d")")"
done
comprova "DNS local: no se puede bloquear un nombre del dominio local" grep -q '^Error: .*dominio local' <<< "$(cli gestio dns bloquejar router.lan)"
comprova_no "DNS local: nada de lo rechazado ha llegado a dns.conf" bash -c "grep -v '^#' '$DVELAZQUEZ/scripts/gestio/dns.conf' | grep -qE ';|reboot|:tot|desconeguda|http:|espacio|99999|redirigir'"

# Activar con el DNS de Internet simulado y las listas de pruebas
# (la VLAN de pc1 es de confianza: los nombres que dan sus equipos por DHCP se publican)
r=$(cli gestio dns guardar "servidors=203.0.113.1#5300" domini=lan bloqueig=1 resposta=nul registre=1 llistes=oisd-small,urlhaus vlans= "fiables=${D_IF1##*.}")
comprova "DNS local: guardar la configuración" grep -q '^OK Configuración del DNS local guardada' <<< "$r"
r=$(cli gestio dns activar)
comprova "DNS local: activar" grep -q '^OK DNS local activado' <<< "$r"
comprova "DNS local: unidad dvelazquez-dns en marcha" systemctl is-active --quiet dvelazquez-dns
D_PID=$(systemctl show -p MainPID --value dvelazquez-dns)
D_ESCOLTA=$(ss -Hlnup 'sport = :53' | grep "pid=$D_PID," | awk '{print $4}' | sed 's/%[^:]*//; s/:53$//' | sort -u)
comprova "DNS local: escucha en la IP del router de cada VLAN ($D_GW1)" grep -qx "$D_GW1" <<< "$D_ESCOLTA"
comprova_no "DNS local: nunca en 0.0.0.0, en todas las interfaces ni en la WAN ($D_WAN)" grep -qE "^(0\.0\.0\.0|\*|\[::\]|$D_WAN)$" <<< "$D_ESCOLTA"
comprova "DNS local: systemd-resolved (127.0.0.53) no se toca" bash -c "! systemctl is-active --quiet systemd-resolved || ss -Hlnu 'sport = :53' | grep -q '127.0.0.53'"
comprova "DNS local: cortafuegos propio (tabla inet dvelazquez_dns) cargado" nft list table inet dvelazquez_dns
comprova "DNS local: temporizador diario de las listas" systemctl is-active --quiet dvelazquez-dns-llistes.timer
r=$(cli gestio dns llistes actualitzar)
comprova "DNS local: descarga las 2 listas (curl, archivo de pruebas)" grep -q '^OK 2 lista(s) actualizada(s)' <<< "$r"
L=$(cli gestio dns llistes)
comprova "DNS local: OISD small (lista de pruebas) con sus 5 dominios (hosts, ||dominio^, *.dominio)" grep -qE '^oisd-small\|[^|]*\|[^|]*\|1\|coneguda\|[0-9]+\|ok\|[0-9]+\|5\|0\|' <<< "$L"
comprova "DNS local: la lista maliciosa: solo 3 dominios válidos y 10 líneas descartadas" grep -qE '^urlhaus\|[^|]*\|[^|]*\|1\|coneguda\|[0-9]+\|ok\|[0-9]+\|3\|10\|' <<< "$L"
D_BLOQ=/var/lib/dvelazquez/dns/bloqueig.conf
comprova "DNS local: la configuración compilada solo tiene líneas address=/dominio/# (nada de la lista maliciosa)" bash -c "test -s $D_BLOQ && ! grep -qvE '^address=/[a-z0-9_.-]+/#\$' $D_BLOQ && ! grep -qE 'injectat|6\.6\.6\.6|conf-file|shadow|evil' $D_BLOQ"
comprova "DNS local: la lista compilada solo la lee root" test "$(stat -c '%U %a' $D_BLOQ)" = "root 600"

# Consultas desde pc1 (VLAN $D_IF1)
comprova "pc1: router.lan → $D_GW1 (la IP del router en su VLAN)" test "$(q pc1 "$D_GW1" router.lan)" = "NOERROR $D_GW1"
comprova "pc1: un dominio de Internet se reenvía al DNS de Internet (simulado: 93.184.215.7)" test "$(q pc1 "$D_GW1" www.proves8o.test)" = "NOERROR 93.184.215.7"
comprova "el DNS de Internet ha recibido la consulta reenviada" grep -qx 'www.proves8o.test' /tmp/proves-dns-up.log
comprova "pc1: dominio de la lista bloqueado → 0.0.0.0" test "$(q pc1 "$D_GW1" ads.proves8o.test)" = "NOERROR 0.0.0.0"
comprova "pc1: sus subdominios también (x.ads...)" test "$(q pc1 "$D_GW1" x.ads.proves8o.test)" = "NOERROR 0.0.0.0"
comprova "pc1: *.wild y ||adblock^ bloqueados" bash -c "test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 a.wild.proves8o.test)\" = 'NOERROR 0.0.0.0' && test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 adblock.proves8o.test)\" = 'NOERROR 0.0.0.0'"
comprova "pc1: dominios válidos de la lista maliciosa bloqueados (mal1, mal2, bo)" bash -c "for d in mal1 mal2 bo; do test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 \$d.proves8o.test)\" = 'NOERROR 0.0.0.0' || exit 1; done"
comprova "pc1: la línea server=/injectat.../6.6.6.6 no ha llegado a dnsmasq (se reenvía normal)" test "$(q pc1 "$D_GW1" injectat.proves8o.test)" = "NOERROR 93.184.215.7"
comprova_no "lo bloqueado no se pregunta a Internet" grep -qE '^(x\.)?ads\.proves8o\.test$' /tmp/proves-dns-up.log
r=$(cli gestio dns guardar resposta=nxdomain)
comprova "respuesta «no existe»: ads.proves8o.test → NXDOMAIN" test "$(q pc1 "$D_GW1" ads.proves8o.test)" = "NXDOMAIN -"
cli gestio dns guardar resposta=nul >/dev/null
comprova "respuesta 0.0.0.0 otra vez" test "$(q pc1 "$D_GW1" ads.proves8o.test)" = "NOERROR 0.0.0.0"
# Permitidos y bloqueados propios
comprova "permitir un dominio de la lista (permes.proves8o.test)" grep -q '^OK permes.proves8o.test permitido' <<< "$(cli gestio dns permetre permes.proves8o.test)"
comprova "pc1: el permitido gana a la lista" test "$(q pc1 "$D_GW1" permes.proves8o.test)" = "NOERROR 93.184.215.7"
cli gestio dns permetre cdn.tracker.proves8o.test >/dev/null
comprova "pc1: permitir un subdominio deja pasar solo ese (cdn.tracker sí, tracker no)" bash -c "test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 cdn.tracker.proves8o.test)\" = 'NOERROR 93.184.215.7' && test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 tracker.proves8o.test)\" = 'NOERROR 0.0.0.0'"
comprova "bloquear un dominio propio" grep -q '^OK propi.proves8o.test bloqueado' <<< "$(cli gestio dns bloquejar PROPI.proves8o.test)"
comprova "pc1: el bloqueado propio → 0.0.0.0" test "$(q pc1 "$D_GW1" propi.proves8o.test)" = "NOERROR 0.0.0.0"
cli gestio dns treure propi.proves8o.test >/dev/null
comprova "pc1: quitado de los bloqueados → se resuelve" test "$(q pc1 "$D_GW1" propi.proves8o.test)" = "NOERROR 93.184.215.7"
comprova "dns.conf: permitidos guardados uno por línea" bash -c "grep -qx 'DNS_PERMES=permes.proves8o.test' '$DVELAZQUEZ/scripts/gestio/dns.conf' && grep -qx 'DNS_PERMES=cdn.tracker.proves8o.test' '$DVELAZQUEZ/scripts/gestio/dns.conf'"

# Una descarga que falla conserva la lista anterior
printf 'URL_OISD_SMALL=http://203.0.113.1:8053/llista1.txt\nURL_URLHAUS=http://203.0.113.1:8053/no-existeix.txt\n' > /run/dvelazquez/dns_proves
r=$(cli gestio dns llistes actualitzar)
comprova "lista que falla (404): error que dice que se conserva la anterior" bash -c "grep -q '^Error: 1 lista(s) actualizada(s), 1 con error (se conserva la anterior)' <<< \"\$1\" && grep -q 'urlhaus: el servidor contesta con error' <<< \"\$1\"" _ "$r"
comprova "pc1: lo de la lista que falla sigue bloqueado (mal1)" test "$(q pc1 "$D_GW1" mal1.proves8o.test)" = "NOERROR 0.0.0.0"
comprova "llistes: urlhaus con error y sus 3 dominios de antes" grep -qE '^urlhaus\|[^|]*\|[^|]*\|1\|coneguda\|[0-9]+\|error\|[0-9]+\|3\|' <<< "$(cli gestio dns llistes)"
printf 'URL_OISD_SMALL=http://203.0.113.1:8053/llista1.txt\nURL_URLHAUS=http://203.0.113.1:8053/buida.txt\n' > /run/dvelazquez/dns_proves
r=$(cli gestio dns llistes actualitzar)
comprova "lista sin ningún dominio válido: error y se conserva la anterior" bash -c "grep -q 'urlhaus: la lista no tiene ningún dominio válido' <<< \"\$1\" && test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 mal1.proves8o.test)\" = 'NOERROR 0.0.0.0'" _ "$r"
comprova "servicios: la última descarga falló → Error en las listas" grep -q '^dns_llistes|DNS local: listas de bloqueo|error|' <<< "$(cli config serveis)"
printf 'URL_OISD_SMALL=http://203.0.113.1:8053/llista1.txt\nURL_URLHAUS=http://203.0.113.1:8053/mala.txt\n' > /run/dvelazquez/dns_proves
cli gestio dns llistes actualitzar >/dev/null
comprova "servicios: DNS local Activo y listas Activo" bash -c "grep -q '^dns|DNS local (dnsmasq)|actiu|' <<< \"\$1\" && grep -q '^dns_llistes|DNS local: listas de bloqueo|actiu|' <<< \"\$1\"" _ "$(cli config serveis)"

# Nombres locales: reservas DHCP y concesiones (dhcp-script)
r=$(cli lan dhcp reservar 02:00:00:8a:00:01 "$D_P1.77" plc1)
comprova "reserva DHCP plc1 ($D_P1.77) → nombre local plc1.lan" grep -qx "$D_P1.77|plc1.lan" <<< "$(cli gestio dns noms)"
comprova "pc1: plc1.lan → $D_P1.77" test "$(q pc1 "$D_GW1" plc1.lan)" = "NOERROR $D_P1.77"
comprova "pc1: un nombre local que no existe no se pregunta a Internet (NXDOMAIN)" bash -c "test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 noexisteix.lan)\" = 'NXDOMAIN -' && ! grep -q 'noexisteix' /tmp/proves-dns-up.log"
"$DVELAZQUEZ/scripts/gestio/dns_dhcp" add 02:00:00:8a:00:02 "$D_P1.78" sensor-7
comprova "concesión DHCP nueva (dhcp-script add) → sensor-7.lan" test "$(q pc1 "$D_GW1" sensor-7.lan)" = "NOERROR $D_P1.78"
"$DVELAZQUEZ/scripts/gestio/dns_dhcp" add 02:00:00:8a:00:03 "$D_P1.79" 'x;reboot'
"$DVELAZQUEZ/scripts/gestio/dns_dhcp" add 02:00:00:8a:00:04 "$D_P1.80" 'plc1'
comprova "nombre de equipo con caracteres raros no entra; la reserva gana al nombre que dice el equipo" bash -c "! grep -qE 'reboot|$D_P1\.79|$D_P1\.80' <<< \"\$1\" && grep -qx '$D_P1.77|plc1.lan' <<< \"\$1\"" _ "$(cli gestio dns noms)"
"$DVELAZQUEZ/scripts/gestio/dns_dhcp" del 02:00:00:8a:00:02 "$D_P1.78" sensor-7
comprova "concesión liberada (dhcp-script del) → sensor-7.lan desaparece" test "$(q pc1 "$D_GW1" sensor-7.lan)" = "NXDOMAIN -"
comprova "el servidor DHCP avisa al DNS local (dhcp-script)" grep -qx "dhcp-script=$DVELAZQUEZ/scripts/gestio/dns_dhcp" /run/dvelazquez/dhcp.conf

# DHCP: las VLANs que usan el DNS local reciben la IP del router como DNS
D_DNS5=$(cli lan dhcp mostrar | awk -F'|' -v i="$D_IF5" '$1 == i {print $6}')
cli lan dhcp mostrar | grep -q "^$D_IF5|1|" || cli lan dhcp guardar "$D_VID5" 1 "$D_P5.200" "$D_P5.210" 1 "${D_DNS5:-1.1.1.1}" >/dev/null
D_DNS5=$(cli lan dhcp mostrar | awk -F'|' -v i="$D_IF5" '$1 == i {print $6}')
comprova "DHCP: dhcp.conf da la IP del router como DNS en $D_IF5" grep -qx "dhcp-option=tag:${D_IF5//./_},option:dns-server,$D_GW5" /run/dvelazquez/dhcp.conf
# Las opciones de la concesión las apunta un script de dhcpcd (un socket UDP
# normal no recibe la respuesta en una interfaz sin IP: dhcpcd usa sockets de bajo nivel)
printf '#!/bin/sh\ncase "$reason" in BOUND|REBOOT|RENEW) echo "dns=$new_domain_name_servers domini=$new_domain_name" > /tmp/proves-dhcp-opcions ;; esac\n' > /tmp/proves-dhcp-hook.sh
chmod 755 /tmp/proves-dhcp-hook.sh; rm -f /tmp/proves-dhcp-opcions /var/lib/dhcpcd/eth0*.lease*
pc pc5 ip -4 addr flush dev eth0
timeout 25 ip netns exec pc5 sh -c 'mount -t tmpfs tmpfs /run/dhcpcd && exec dhcpcd -1 -4 -t 12 -c /tmp/proves-dhcp-hook.sh -L eth0' >/dev/null 2>&1
D_IP5=$(pc pc5 ip -4 -br addr show dev eth0 | awk '{print $3}')
comprova "DHCP: pc5 (port5, $D_IF5) recibe en la concesión DNS=$D_GW5 y dominio lan" test "$(cat /tmp/proves-dhcp-opcions 2>/dev/null)" = "dns=$D_GW5 domini=lan"
rm -f /tmp/proves-dhcp-hook.sh /tmp/proves-dhcp-opcions
comprova "pc5 recibe IP por DHCP ($D_IP5) y le contesta su router ($D_GW5)" test "$(q pc5 "$D_GW5" router.lan)" = "NOERROR $D_GW5"
if [ "$D_IF5" != "$D_IF1" ]; then
	comprova "pc1 no puede usar la IP del router de otra VLAN ($D_GW5): sin respuesta" test "$(q pc1 "$D_GW5" router.lan)" = "SIN_RESPUESTA"
fi
# Por VLAN: sin bloqueo (otra instancia) y sin el DNS del router
r=$(cli gestio dns guardar "vlans=$D_IF5:dns")
comprova "VLAN $D_IF5 sin bloqueo: unidad dvelazquez-dns-sensefiltre en marcha" systemctl is-active --quiet dvelazquez-dns-sensefiltre
comprova "pc5 ($D_IF5, sin bloqueo): ads.proves8o.test se resuelve" test "$(q pc5 "$D_GW5" ads.proves8o.test)" = "NOERROR 93.184.215.7"
comprova "pc5 (sin bloqueo): los nombres locales siguen (plc1.lan)" test "$(q pc5 "$D_GW5" plc1.lan)" = "NOERROR $D_P1.77"
[ "$D_IF5" != "$D_IF1" ] && comprova "pc1 (con bloqueo) sigue bloqueado" test "$(q pc1 "$D_GW1" ads.proves8o.test)" = "NOERROR 0.0.0.0"
r=$(cli gestio dns guardar "vlans=$D_IF5:no")
comprova "VLAN $D_IF5 sin el DNS del router: el DHCP vuelve a dar sus DNS ($D_DNS5)" test "$(pc pc5 python3 /tmp/proves-dns.py dhcp eth0)" = "dns=$D_DNS5 domini=-"
comprova "VLAN $D_IF5 sin el DNS del router: no contesta en $D_GW5" test "$(q pc5 "$D_GW5" router.lan)" = "SIN_RESPUESTA"
comprova "sin VLANs sin bloqueo: la otra instancia se para" bash -c "! systemctl is-active --quiet dvelazquez-dns-sensefiltre"
cli gestio dns guardar vlans= >/dev/null

# Desde la WAN: nunca (ni a la IP de la WAN ni a la de una VLAN)
pc isp ip route replace "$D_P1.0/24" via "$D_WAN"
n0=$(nft list chain inet dvelazquez_dns consulta | grep 'desde otra interfaz' | grep -o 'packets [0-9]*' | awk '{print $2}')
comprova "desde la WAN: la IP del router en una VLAN ($D_GW1) no contesta" test "$(q isp "$D_GW1" router.lan)" = "SIN_RESPUESTA"
n1=$(nft list chain inet dvelazquez_dns consulta | grep 'desde otra interfaz' | grep -o 'packets [0-9]*' | awk '{print $2}')
comprova "desde la WAN: lo descarta el cortafuegos del DNS local ($n0 → $n1 paquetes)" test "${n1:-0}" -gt "${n0:-0}"
comprova "desde la WAN: la IP de la WAN ($D_WAN) no contesta" test "$(q isp "$D_WAN" router.lan)" = "SIN_RESPUESTA"
pc isp ip route del "$D_P1.0/24" 2>/dev/null

# Estadísticas
sleep 1
E=$(cli gestio dns estadistiques)
comprova "estadísticas: consultas, bloqueadas y el dominio más bloqueado" bash -c "grep -qE '^consultes\|[1-9]' <<< \"\$1\" && grep -qE '^bloquejades\|[1-9]' <<< \"\$1\" && grep -qE '^top\|ads\.proves8o\.test\|[1-9]' <<< \"\$1\" && grep -qE '^client\|[0-9.]+\|[1-9]' <<< \"\$1\"" _ "$E"
comprova "estadísticas: el registro de consultas solo lo lee root" bash -c "test \"\$(stat -c '%U %a' /var/log/dvelazquez/dns)\" = 'root 750' && test -z \"\$(find /var/log/dvelazquez/dns -type f -perm /o+r)\""
comprova "estadísticas: es una consulta (C) en el DEBUG-LOG" grep -qE '\|REQ\|[0-9]+\|C\|\|gestio dns estadistiques' /var/log/dvelazquez/debug.log
comprova "DEBUG-LOG: actualizar las listas es una acción (A)" grep -qE '\|REQ\|[0-9]+\|A\|\|gestio dns llistes actualitzar' /var/log/dvelazquez/debug.log
cli gestio dns registre esborrar >/dev/null
comprova "vaciar las estadísticas" grep -qE '^consultes\|0' <<< "$(cli gestio dns estadistiques)"

# Paquete de configuración
P8=/tmp/proves-dns.tgz; cli config exportar $P8 >/dev/null
comprova "paquete: lleva dns.conf con los permitidos" bash -c "tar -xzOf $P8 dns.conf | grep -qx 'DNS_PERMES=permes.proves8o.test'"
for l in 'DNS_SERVIDORS=1.1.1.1;reboot' 'DNS_PERMES=a.com/#' 'DNS_URL=http://ejemplo.org/l.txt' 'DNS_DOMINI=$(id)' 'DNS_BLOQUEJAT=a b.com' 'DNS_EXTRA=1' 'conf-file=/etc/shadow'; do
	TD=$(mktemp -d); tar -xzf $P8 -C "$TD"; printf '%s\n' "$l" >> "$TD/dns.conf"; (cd "$TD" && tar -czf /tmp/proves-dns-mal.tgz -- *)
	comprova "paquete con dns.conf manipulado rechazado ($l)" grep -q '^Error: dns.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-dns-mal.tgz)"
	rm -rf "$TD"
done
rm -f $P8 /tmp/proves-dns-mal.tgz

# Web
pag=$(web gestio/gestio_dns.cgi)
comprova "web: página DNS local con estado, configuración, VLANs, listas, propios y estadísticas" bash -c "for i in estat form-dns vlans llistes propis estadistiques noms; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done" _ "$pag"
comprova "web: listas con su última descarga y dominios; permitidos y nombres locales" bash -c "grep -q '203.0.113.1:8053/llista1.txt' <<< \"\$1\" && grep -q 'permes.proves8o.test' <<< \"\$1\" && grep -q 'plc1.lan' <<< \"\$1\"" _ "$pag"
comprova "web: menú de Gestión con DNS local" grep -q 'gestio_dns.cgi#llistes' <<< "$(web gestio/gestio-menu.cgi)"
comprova "web: la página DHCP avisa de que la VLAN recibe el DNS del router" grep -q 'Con el DNS local activado, esta VLAN recibe como DNS el router' <<< "$(web lan/lan_dhcp.cgi)"
r=$(web_post gestio/gestio_dns.cgi "accio=bloquejar&domini=web.proves8o.test")
comprova "web: bloquear un dominio (303) y queda bloqueado" bash -c "grep -q '^303' <<< \"\$1\" && test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 web.proves8o.test)\" = 'NOERROR 0.0.0.0'" _ "$r"
r=$(web_post gestio/gestio_dns.cgi "accio=permetre&domini=%3Cscript%3Ealert(1)%3C%2Fscript%3E")
comprova "web: un dominio con <script> se rechaza (303 con error) y no llega a dns.conf" bash -c "grep -q '^303 .*e=%45%72%72%6f%72' <<< \"\$1\" && ! grep -q 'script' '$DVELAZQUEZ/scripts/gestio/dns.conf'" _ "$r"
comprova_no "web: el mensaje de la URL se pinta escapado" grep -q '<script>alert' <<< "$(web 'gestio/gestio_dns.cgi?e=%3Cscript%3Ealert%281%29%3C%2Fscript%3E')"
comprova "web: sin el mismo origen se rechaza" bash -c "grep -q 'origen no válido' <<< \"\$(curl -s -b \"\$1\" --data 'accio=bloquejar&domini=csrf.proves8o.test' '$WEB/gestio/gestio_dns.cgi')\" && ! grep -q 'csrf.proves8o.test' '$DVELAZQUEZ/scripts/gestio/dns.conf'" _ "$(sessio "$AUTH")"

# LAN: arranca y para el DNS local
cli lan reiniciar >/dev/null 2>&1
espera_ping pc1 10.0.1.1
for _ in 1 2 3 4 5; do [ "$(ip netns exec pc1 python3 /tmp/proves-dns.py q 10.0.1.1 ads.proves8o.test 2>/dev/null)" = 'NOERROR 0.0.0.0' ] && break; sleep 1; done
comprova "lan reiniciar: el DNS local vuelve a arrancar y contesta" bash -c "systemctl is-active --quiet dvelazquez-dns && test \"\$(ip netns exec pc1 python3 /tmp/proves-dns.py q $D_GW1 ads.proves8o.test)\" = 'NOERROR 0.0.0.0'"
comprova "desinstalación: para el DNS local y borra su tabla" bash -c "grep -q 'dvelazquez-dns-llistes.timer' '$DVELAZQUEZ/install/uninstall_dvz' && grep -q 'inet dvelazquez_dns' '$DVELAZQUEZ/install/uninstall_dvz'"
comprova "instalador: conserva dns.conf al reinstalar" grep -q 'scripts/gestio/dns.conf' "$DVELAZQUEZ/install/install_variables.conf"

# Desactivar
r=$(cli gestio dns desactivar)
comprova "desactivar: para las unidades, el cortafuegos y los temporizadores" bash -c "! systemctl is-active --quiet dvelazquez-dns && ! systemctl is-active --quiet dvelazquez-dns-llistes.timer && ! nft list table inet dvelazquez_dns >/dev/null 2>&1"
comprova "desactivar: el DHCP vuelve a dar los DNS de la VLAN y sin dhcp-script" bash -c "grep -qx 'dhcp-option=tag:${D_IF5//./_},option:dns-server,$D_DNS5' /run/dvelazquez/dhcp.conf && ! grep -q '^dhcp-script' /run/dvelazquez/dhcp.conf"

# Limpieza: todo como estaba
kill "$D_UP" "$D_HTTP" 2>/dev/null; wait "$D_UP" "$D_HTTP" 2>/dev/null
pkill -f '/tmp/proves-dns.py upstream' 2>/dev/null
cli gestio dns aturar >/dev/null
install -m 644 "$D_CONF" "$DVELAZQUEZ/scripts/gestio/dns.conf"; rm -f "$D_CONF"
rm -rf /var/lib/dvelazquez/dns /var/log/dvelazquez/dns
[ -d "$D_COPIA/dades" ] && mv "$D_COPIA/dades" /var/lib/dvelazquez/dns
rm -rf "$D_COPIA" "$D_WWW"
rm -f /run/dvelazquez/dns_proves /tmp/proves-dns.py /tmp/proves-dns-up.log
sqlite3 "$D_DB" "DELETE FROM dhcp; DELETE FROM dhcp_reserva;"
[ -n "$D_DHCP" ] && sqlite3 "$D_DB" <<< "$D_DHCP"
cli lan dhcp aplicar >/dev/null
cli gestio dns aplicar >/dev/null
pc pc5 ip -4 addr flush dev eth0
for a in $D_PC5_IPS; do pc pc5 ip addr add "$a" dev eth0; done
[ -n "$D_PC5_GW" ] && pc pc5 ip route replace default via "$D_PC5_GW" 2>/dev/null

######################################################################
seccio "8p. Gestión interna → Alertas por Telegram (API simulada)"
######################################################################
# API de Telegram simulada en el «ISP» del laboratorio (203.0.113.1:8081):
# getMe, getUpdates y sendMessage (apunta cada mensaje en ftg.log), y /update + /ip
# para el DNS dinámico. El temporizador se para después de cada cambio y las
# rondas se fuerzan con «gestio alertes processar» (sin esperas).
AL_CONF="$DVELAZQUEZ/scripts/gestio/alertes.conf"
AL_DIR=/var/lib/dvelazquez/alertes
AL_SEC=/etc/dvelazquez/alertes
AL_EV=/var/lib/dvelazquez/esdeveniments
AL_COPIA=$(mktemp -d)
cp -a "$AL_CONF" "$AL_COPIA/alertes.conf"
cp -a "$DVELAZQUEZ/scripts/gestio/ddns.conf" "$AL_COPIA/ddns.conf"
[ -d "$AL_DIR" ] && cp -a "$AL_DIR" "$AL_COPIA/dades"
[ -d "$AL_SEC" ] && cp -a "$AL_SEC" "$AL_COPIA/secret"
[ -f "$AL_EV" ] && cp -a "$AL_EV" "$AL_COPIA/esdeveniments"
cli gestio alertes aturar >/dev/null
rm -rf "$AL_DIR" "$AL_SEC"
install -m 644 "$DVELAZQUEZ/scripts/config/fabrica/alertes.conf" "$AL_CONF"
FTG=/tmp/proves-ftg
rm -rf "$FTG"; mkdir -p "$FTG"
cat > "$FTG/ftg.py" <<'PYFTG'
#!/usr/bin/env python3
"""API de Telegram simulada para las pruebas (getMe, getUpdates, sendMessage) y
DNS dinámico (/update, /ip). Archivos (carpeta $FTG_DIR, por defecto /tmp):
  ftg.log      una línea por mensaje: sendMessage|chat_id|disable_notification|texto (saltos = ⏎)
  ftg_429      si existe: el siguiente sendMessage contesta 429 retry_after=2 (y se borra)
  ftg_lento    si existe: sendMessage tarda 3 s
  ftg_ddns_ok  si existe: /update contesta OK (si no, KO)"""
import http.server, json, os, sys, time, urllib.parse
D = os.environ.get("FTG_DIR", "/tmp")
TOKEN = "123456789:AAFprovesDVelazquez_8p-abcdefghijklm"
CHATS = {"555000111", "-100777000"}
def f(n): return os.path.join(D, n)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, obj, ctype="application/json"):
        b = (json.dumps(obj) if ctype == "application/json" else obj).encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def handle_all(self):
        u = urllib.parse.urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
        q = urllib.parse.parse_qs(body or u.query, keep_blank_values=True)
        g = lambda k: q.get(k, [""])[0]
        if u.path == "/ip":
            return self.out(200, "198.51.100.9", "text/plain")
        if u.path == "/update":
            if os.path.exists(f("ftg_ddns_ok")):
                return self.out(200, "OK\n198.51.100.9\n\nUPDATED", "text/plain")
            return self.out(200, "KO", "text/plain")
        p = u.path.split("/")
        if len(p) != 3 or not p[1].startswith("bot"):
            return self.out(404, {"ok": False, "error_code": 404, "description": "Not Found"})
        if p[1][3:] != TOKEN:
            return self.out(401, {"ok": False, "error_code": 401, "description": "Unauthorized"})
        m = p[2]
        if m == "getMe":
            return self.out(200, {"ok": True, "result": {"id": 123456789, "is_bot": True, "first_name": "Router <prueba>", "username": "proves8p_bot"}})
        if m == "getUpdates":
            return self.out(200, {"ok": True, "result": [
                {"update_id": 1, "message": {"message_id": 1, "chat": {"id": 555000111, "type": "private", "first_name": "Ana", "last_name": "Núñez", "username": "ana"}, "text": "/start"}},
                {"update_id": 2, "message": {"message_id": 2, "chat": {"id": -100777000, "type": "supergroup", "title": "Grupo <SCADA> & co"}, "text": "/start"}},
                {"update_id": 3, "message": {"message_id": 3, "chat": {"id": 555000111, "type": "private", "first_name": "Ana"}, "text": "hola"}}]})
        if m == "sendMessage":
            if os.path.exists(f("ftg_lento")): time.sleep(3)
            chat = g("chat_id")
            if os.path.exists(f("ftg_429")):
                os.remove(f("ftg_429"))
                return self.out(429, {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 2", "parameters": {"retry_after": 2}})
            if chat not in CHATS:
                return self.out(400, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"})
            with open(f("ftg.log"), "a", encoding="utf-8") as fh:
                fh.write("sendMessage|%s|%s|%s|%s\n" % (chat, g("disable_notification") or "false", g("parse_mode"), g("text").replace("\n", "⏎")))
            return self.out(200, {"ok": True, "result": {"message_id": 10, "chat": {"id": int(chat)}, "text": g("text")}})
        return self.out(404, {"ok": False, "error_code": 404, "description": "Not Found: method not found"})
    do_GET = handle_all
    do_POST = handle_all
open(f("ftg.pid"), "w").write(str(os.getpid()))
http.server.HTTPServer((sys.argv[1], int(sys.argv[2])), H).serve_forever()
PYFTG
al_ftg() { pc isp env FTG_DIR="$FTG" python3 "$FTG/ftg.py" 203.0.113.1 8081 >/dev/null 2>&1 & sleep 1; }
al_ftg_para() { [ -f "$FTG/ftg.pid" ] && kill "$(cat "$FTG/ftg.pid")" 2>/dev/null; rm -f "$FTG/ftg.pid"; sleep 0.5; }
al_enc() { printf '%s' "$1" | od -An -tx1 -v | tr -d ' \n' | sed 's/../%&/g'; }
al_ev() { cli gestio alertes esdeveniment "$1" "$2" "$(al_enc "$3")" >/dev/null; }
al_ronda() { cli gestio alertes processar >/dev/null; }
al_log() { cat "$FTG/ftg.log" 2>/dev/null; }
al_n() { grep -cF -- "$1" "$FTG/ftg.log" 2>/dev/null || true; }
al_guarda() { local r; r=$(cli gestio alertes guardar "$@"); cli gestio alertes aturar >/dev/null; echo "$r"; }
al_estat() { cli gestio alertes estat | sed -n "s/^$1|//p"; }
# Lista de servicios simulada (formato de «config serveis»): el TFTP en el estado $1
al_srv() { printf 'wan|Internet (WAN)|actiu|Conectado|||/x|panell\ntftp|Servidor TFTP|%s|%s|dvelazquez-tftp||/x|gestio\n' "$1" "$2" > /run/dvelazquez/alertes_serveis_proves; }
AL_TOK=123456789:AAFprovesDVelazquez_8p-abcdefghijklm
AL_TOK_MAL=123456789:AAFotroTokenIncorrecto_8p-abcdefghijk
printf 'URL_API=http://203.0.113.1:8081\nSERVEIS=/run/dvelazquez/alertes_serveis_proves\n' > /run/dvelazquez/alertes_proves
chmod 644 /run/dvelazquez/alertes_proves
al_srv error "Caído antes de activar"
[ "$(cli wan estat | head -n 1)" = ACTIVAT ] || { cli wan iniciar >/dev/null 2>&1; espera_wan; }
al_ftg

# De fábrica y validación
M=$(cli gestio alertes mostrar)
comprova "alertas: de fábrica desactivadas, sin token ni destinatarios" bash -c "grep -qx 'actiu|0' <<< \"\$1\" && grep -qx 'token|0' <<< \"\$1\" && ! grep -q '^desti|' <<< \"\$1\"" _ "$M"
comprova "alertas: tipos de aviso con su valor de fábrica (equipo nuevo sí, módulos no)" bash -c "grep -q '^ev|equip_nou|1|avis||' <<< \"\$1\" && grep -q '^ev|modul_iniciat|0|info||' <<< \"\$1\" && [ \"\$(grep -c '^ev|' <<< \"\$1\")\" -eq 19 ]" _ "$M"
comprova "alertas: no se pueden activar sin token ni destinatarios" grep -q '^Error: no se puede activar' <<< "$(cli gestio alertes activar)"
for a in repeticio=1441 interval=9 interval=301 limit_hora=0 agrupa=601 cua_max=5 silenci_inici=24:00 silenci_fi=7:00 silenci_dies=8 silenci_dies= silenci_mode=mudo resum_hora=8 format_emoji=2 actiu=1 clave=1 ev_equip_nou=2,avis, ev_equip_nou=1,alto, ev_equip_nou=1,avis,1441 ev_noexiste=1,info, "nom=$(al_enc 'a|b')" "nom=$(al_enc 'un nombre de router de más de cuarenta caracteres')" "token=$(al_enc no-es-un-token)"; do
	comprova "alertas: valor no válido rechazado ($a)" grep -q '^Error' <<< "$(cli gestio alertes guardar "$a")"
done
for a in "token $(al_enc '123:corto')" "token $(al_enc "$AL_TOK x")" "destinatari afegir 12a $(al_enc Ana)" "destinatari afegir --5 $(al_enc Ana)" "destinatari afegir 123456789012345678901 $(al_enc Ana)" "destinatari afegir 555 $(al_enc 'a|b')" "destinatari afegir 555 $(al_enc 'una etiqueta demasiado larga de más de cuarenta')" "esdeveniment X info abc" "esdeveniment prova alto abc"; do
	comprova "alertas: orden no válida rechazada ($a)" grep -q '^Error' <<< "$(cli gestio alertes $a)"
done
comprova "alertas: los errores no cambian alertes.conf" cmp -s "$AL_CONF" "$DVELAZQUEZ/scripts/config/fabrica/alertes.conf"

# Token: aparte, solo root, nunca en el registro ni en la lista de procesos
comprova "alertas: guardar el token del bot" grep -q '^OK Token del bot guardado' <<< "$(cli gestio alertes token "$(al_enc "$AL_TOK")")"
comprova "alertas: el token solo lo lee root (carpeta 700, archivo 600) y no está en alertes.conf" bash -c "[ \"\$(stat -c '%U %a' $AL_SEC)\" = 'root 700' ] && [ \"\$(stat -c '%U %a' $AL_SEC/token)\" = 'root 600' ] && ! grep -qF '$AL_TOK' '$AL_CONF'"
comprova "DEBUG-LOG: la orden del token sale como «gestio alertes token ***»" grep -q 'gestio alertes token \*\*\*' /var/log/dvelazquez/debug.log
comprova "alertas: Comprobar el bot (getMe) dice su @usuario" grep -q '^OK Bot correcto: @proves8p_bot (Router <prueba>)' <<< "$(cli gestio alertes comprovar)"
B=$(cli gestio alertes buscar)
comprova "alertas: Buscar mi chat_id (getUpdates) lista los chats sin repetir" bash -c "grep -q '^chat|555000111|private|Ana Núñez|ana' <<< \"\$1\" && grep -q '^chat|-100777000|supergroup|Grupo <SCADA> & co|' <<< \"\$1\" && grep -q '^OK 2 chat(s)' <<< \"\$1\"" _ "$B"
comprova "DEBUG-LOG: Buscar es una consulta (C)" grep -qE '\|REQ\|[0-9]+\|C\|\|gestio alertes buscar' /var/log/dvelazquez/debug.log
comprova "alertas: añadir destinatario con etiqueta UTF-8" grep -q '^OK Destinatario añadido: Móvil de Ana ñ (555000111)' <<< "$(cli gestio alertes destinatari afegir 555000111 "$(al_enc 'Móvil de Ana ñ')")"
cli gestio alertes destinatari afegir -100777000 "$(al_enc 'Grupo SCADA')" >/dev/null
comprova "alertas: el mismo chat dos veces no" grep -q '^Error: el chat 555000111 ya está' <<< "$(cli gestio alertes destinatari afegir 555000111 "$(al_enc Otra)")"
r=$(cli gestio alertes provar)
comprova "alertas: mensaje de prueba a los 2 destinatarios (HTML)" bash -c "grep -q '^OK Mensaje de prueba enviado a 2' <<< \"\$1\" && [ \"\$(grep -c '^sendMessage|\(555000111\|-100777000\)|false|HTML|.*Mensaje de prueba' $FTG/ftg.log)\" -eq 2 ]" _ "$r"
touch "$FTG/ftg_lento"
cli gestio alertes provar >/dev/null & AL_BG=$!
printf '%s\n' "$AL_TOK" > "$FTG/tok"
sleep 1.5
comprova "alertas: el token no sale en la lista de procesos mientras se envía (curl -K -)" bash -c "pgrep -x curl >/dev/null && ! ps -eo args | grep -qFf $FTG/tok"
wait "$AL_BG"; rm -f "$FTG/ftg_lento"

# Activar (temporizador parado: las rondas se fuerzan a mano)
al_guarda repeticio=0 agrupa=0 "nom=$(al_enc 'Router <8p> & co')" >/dev/null
comprova "alertas: activar arranca el temporizador" bash -c "grep -q '^OK Alertas por Telegram activadas' <<< \"\$(echo 'gestio alertes activar' | nc -U /run/dvelazquez-srv/ordres.sock)\" && systemctl is-active --quiet dvelazquez-alertes.timer"
cli gestio alertes aturar >/dev/null
comprova "servicios: activadas pero sin temporizador → Error" grep -q '^alertes|Alertas por Telegram|error|.*temporizador' <<< "$(cli config serveis)"
: > "$FTG/ftg.log"
al_ev equips avis "Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:01 (Fabricante prueba), IP 10.0.2.50, puerto port2"
al_ronda
comprova "alertas: equipo nuevo → mensaje a los 2 chats, con título, texto y nombre del router" bash -c "[ \"\$(grep -c '^sendMessage|[^|]*|false|HTML|.*<b>Equipo nuevo en la red</b>⏎Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:01' $FTG/ftg.log)\" -eq 2 ] && grep -q 'Router &lt;8p&gt; &amp; co · ' $FTG/ftg.log"
comprova "alertas: servicios: la primera foto no avisa (el TFTP ya estaba en Error)" test "$(al_n 'Servidor TFTP')" = 0
al_ev vigila error "Caído: PLC <1> & co (10.0.1.250): sin respuesta"
al_ev vigila info "Recuperado: PLC <1> & co (10.0.1.250) tras 2 min"
al_ronda
comprova "alertas: vigilancia caído → crítico y con el texto escapado (HTML)" grep -q '^sendMessage|555000111|false|HTML|🚨 <b>Vigilancia: objetivo caído</b>⏎Caído: PLC &lt;1&gt; &amp; co (10.0.1.250)' "$FTG/ftg.log"
comprova "alertas: los avisos de nivel info van sin sonido" grep -q '^sendMessage|555000111|true|HTML|.*<b>Vigilancia: objetivo recuperado' "$FTG/ftg.log"
# Avisos desactivados: módulos (los ganchos los apuntan igualmente en el registro)
al_guarda ev_modul_aturat=1,info, >/dev/null
AL_FW=$(cli config serveis | grep -c '^firewall|Firewall|actiu|')
if [ "$AL_FW" = 1 ]; then cli firewall desactivar >/dev/null; cli firewall activar >/dev/null; else cli firewall activar >/dev/null; cli firewall desactivar >/dev/null; fi
comprova "ganchos: el firewall apunta módulo detenido e iniciado en el registro común" bash -c "grep -q '|moduls|info|Módulo FIREWALL detenido$' $AL_EV && grep -q '|moduls|info|Módulo FIREWALL iniciado$' $AL_EV"
al_ronda
comprova "alertas: «módulo detenido» activado se envía y «módulo iniciado» (desactivado) no" bash -c "grep -q 'Módulo FIREWALL detenido' $FTG/ftg.log && ! grep -q 'Módulo FIREWALL iniciado' $FTG/ftg.log"
al_guarda ev_modul_aturat=0,info, >/dev/null

# Sin repetir (tipo + equipo) y minutos por tipo
al_guarda repeticio=10 >/dev/null
al_ev equips avis "Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:02 (X), IP 10.0.2.51, puerto port2"; al_ronda
al_ev equips avis "Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:02 (X), IP 10.0.2.51, puerto port2"; al_ronda
al_ev equips avis "Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:03 (X), IP 10.0.2.52, puerto port2"; al_ronda
comprova "alertas: sin repetir: el mismo equipo no se repite y otro equipo sí" bash -c "[ \"\$(grep -c 'aa:bb:cc:00:08:02' $FTG/ftg.log)\" -eq 2 ] && [ \"\$(grep -c 'aa:bb:cc:00:08:03' $FTG/ftg.log)\" -eq 2 ]"
al_guarda ev_equip_nou=1,avis,0 >/dev/null
al_ev equips avis "Equipo nuevo en Oficina (br0.2): aa:bb:cc:00:08:02 (X), IP 10.0.2.51, puerto port2"; al_ronda
comprova "alertas: minutos del tipo (0 = repetir siempre) ganan al general" test "$(al_n 'aa:bb:cc:00:08:02')" = 4
al_guarda repeticio=0 ev_equip_nou=1,avis, >/dev/null

# Juntar avisos
al_guarda agrupa=8 >/dev/null
al_ev vigila avis "Degradado: J8p-A (10.0.1.241): pérdida 40 %"
al_ev vigila avis "Degradado: J8p-B (10.0.1.242): pérdida 60 %"
al_ronda
comprova "alertas: juntar: los avisos esperan el rato de agrupar" bash -c "[ \"\$1\" = 2 ] && ! grep -q 'J8p' $FTG/ftg.log" _ "$(al_estat pendents)"
sleep 9; al_ronda
comprova "alertas: juntar: pasado el rato, un solo mensaje «2 avisos» con los dos" bash -c "grep '^sendMessage|555000111|' $FTG/ftg.log | grep -q '<b>2 avisos</b>⏎• [0-9:]* .*<b>Vigilancia: objetivo degradado</b>: Degradado: J8p-A.*J8p-B' && [ \"\$(grep -c 'J8p-A' $FTG/ftg.log)\" -eq 2 ]"
al_guarda agrupa=0 >/dev/null

# Máximo por hora: lo que pasa del límite sale en un resumen cuando hay hueco
AL_H=$(al_estat enviats_hora)
al_guarda "limit_hora=$((AL_H + 1))" >/dev/null
for m in 11 12 13; do al_ev equips avis "Equipo nuevo en Taller (br0.3): aa:bb:cc:00:08:$m (X), IP 10.0.3.$m, puerto port3"; done
al_ronda
comprova "alertas: límite por hora: sale uno y el resto espera" bash -c "grep -q 'aa:bb:cc:00:08:11' $FTG/ftg.log && ! grep -q 'aa:bb:cc:00:08:12' $FTG/ftg.log && [ \"\$(echo 'gestio alertes estat' | nc -U /run/dvelazquez-srv/ordres.sock | sed -n 's/^excedits|//p')\" = 2 ]"
al_guarda limit_hora=200 >/dev/null; al_ronda
comprova "alertas: límite por hora: con hueco, un resumen con los que esperaban" bash -c "grep 'Resumen: 2 aviso(s) por encima del límite' $FTG/ftg.log | grep 'aa:bb:cc:00:08:12' | grep -q 'aa:bb:cc:00:08:13'"

# Horas de silencio (una ventana que incluye ahora), los tres modos
AL_INI=$(date -d '-1 min' +%H:%M); AL_FI=$(date -d '+3 min' +%H:%M)
al_guarda silenci_actiu=1 "silenci_inici=$AL_INI" "silenci_fi=$AL_FI" silenci_dies=1234567 silenci_mode=silenci >/dev/null
comprova "alertas: horas de silencio: el estado dice que es ahora" test "$(al_estat silenci)" = 1
al_ev vigila avis "Degradado: S8p (10.0.1.243): pérdida 50 %"; al_ronda
comprova "alertas: silencio «sin sonido»: se envía con disable_notification" bash -c "grep 'Degradado: S8p' $FTG/ftg.log | grep -q '^sendMessage|555000111|true|'"
al_guarda silenci_mode=guardar >/dev/null
al_ev vigila error "Caído: G8p (10.0.1.244): sin respuesta"; al_ronda
comprova "alertas: silencio «guardar»: no se envía, queda retenido" bash -c "! grep -q 'G8p' $FTG/ftg.log && [ \"\$(echo 'gestio alertes estat' | nc -U /run/dvelazquez-srv/ordres.sock | sed -n 's/^retinguts|//p')\" = 1 ]"
al_guarda silenci_actiu=0 >/dev/null; al_ronda
comprova "alertas: silencio «guardar»: al acabar sale lo retenido" bash -c "grep -q 'Aviso de las horas de silencio</b>⏎• .*Caído: G8p' $FTG/ftg.log"
al_guarda silenci_actiu=1 silenci_mode=critics >/dev/null
al_ev vigila error "Caído: C8p (10.0.1.245): sin respuesta"
al_ev vigila avis "Degradado: D8p (10.0.1.246): pérdida 30 %"
al_ronda
comprova "alertas: silencio «solo críticos»: el crítico sale con sonido y el aviso espera" bash -c "grep 'Caído: C8p' $FTG/ftg.log | grep -q '^sendMessage|555000111|false|' && ! grep -q 'D8p' $FTG/ftg.log"
al_guarda silenci_actiu=0 >/dev/null; al_ronda
comprova "alertas: silencio «solo críticos»: al acabar sale el aviso" grep -q 'Degradado: D8p' "$FTG/ftg.log"

# Servicios: cambios de estado (la lista simulada)
al_srv actiu "En marcha"; al_ronda
comprova "alertas: servicio que sale de Error → «normal otra vez»" grep -q 'Servicio «Servidor TFTP» normal otra vez (activo)' "$FTG/ftg.log"
al_srv error "Ha fallado: prueba 8p"; al_ronda
comprova "alertas: servicio que pasa a Error → aviso con el motivo" grep -q '<b>Servicio en Error</b>⏎Servicio «Servidor TFTP» en Error: Ha fallado: prueba 8p' "$FTG/ftg.log"

# Ganchos: DNS dinámico (falla y vuelve), paquete de configuración rechazado
printf 'URL_DUCKDNS=http://203.0.113.1:8081/update\nURL_IP=http://203.0.113.1:8081/ip\nESQUEMA=http\n' > /run/dvelazquez/ddns_proves
rm -rf /var/lib/dvelazquez/ddns
cli gestio ddns guardar dominis=proves8p "token=$(al_enc 11111111-2222-3333-4444-555555555555)" >/dev/null
cli gestio ddns actualitzar >/dev/null; cli gestio ddns actualitzar >/dev/null
comprova "ganchos: DNS dinámico que empieza a fallar → un evento (no uno por intento)" test "$(grep -c '|ddns|error|DNS dinámico: falla la actualización (proves8p.duckdns.org)' "$AL_EV")" = 1
touch "$FTG/ftg_ddns_ok"; cli gestio ddns actualitzar >/dev/null
comprova "ganchos: DNS dinámico que vuelve a funcionar → evento info" grep -q '|ddns|info|DNS dinámico: la actualización vuelve a funcionar' "$AL_EV"
P8=/tmp/proves-alertes.tgz; cli config exportar $P8 >/dev/null
comprova "paquete: lleva alertes.conf con los destinatarios, pero no el token" bash -c "tar -xzOf $P8 alertes.conf | grep -q '^ALERTES_DESTI=555000111,' && ! tar -xzOf $P8 | grep -qF -e '$AL_TOK' -e 'AAFprovesDVelazquez'"
comprova "paquete: import comprovar acepta el alertes.conf exportado" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar $P8)"
for l in 'ALERTES_NOM=$(reboot)' 'ALERTES_DESTI=abc,Ana' 'ALERTES_INTERVAL=5' 'ALERTES_EV_EQUIP_NOU=1,avis;x' 'ALERTES_TOKEN=1'; do
	TD=$(mktemp -d); tar -xzf $P8 -C "$TD"; echo "$l" >> "$TD/alertes.conf"; (cd "$TD" && tar -czf /tmp/proves-alertes-mal.tgz -- *)
	comprova "paquete con alertes.conf manipulado: rechazado ($l)" grep -q 'alertes.conf no válido' <<< "$(cli config importar comprovar /tmp/proves-alertes-mal.tgz)"
	rm -rf "$TD"
done
comprova "ganchos: el paquete rechazado queda en el registro común" grep -q '|config|avis|Paquete de configuración rechazado (comprovar, proves-alertes-mal.tgz): alertes.conf no válido' "$AL_EV"
al_ronda
comprova "alertas: DNS dinámico falla / se recupera y paquete rechazado → enviados" bash -c "grep -q '<b>DNS dinámico: falla la actualización</b>' $FTG/ftg.log && grep -q '<b>DNS dinámico: se recupera</b>' $FTG/ftg.log && grep -q '<b>Paquete de configuración rechazado</b>' $FTG/ftg.log"
comprova "ganchos: DNS local (listas), TFTP, arranque y módulos apuntan eventos" bash -c "grep -q 'fnc_esdeveniment dns avis' '$DVELAZQUEZ/scripts/gestio/gestio_dns' && grep -q 'fnc_esdeveniment tftp avis' '$DVELAZQUEZ/scripts/gestio/gestio_tftp' && grep -q 'fnc_esdeveniment arranque info' '$DVELAZQUEZ/scripts/config/config' && grep -q 'fnc_esdeveniment_modul wan iniciar' '$DVELAZQUEZ/scripts/wan/wan'"

# Sin conexión: cola, descarte por antigüedad y envío junto al volver
al_ftg_para
al_ev equips avis "Equipo nuevo en Taller (br0.3): aa:bb:cc:00:08:20 (X), IP 10.0.3.20, puerto port3"; al_ronda
awk -F'|' -v OFS='|' '{ $2 = $2 - 90000; print }' "$AL_DIR/cua" > "$AL_DIR/cua.tmp" && cat "$AL_DIR/cua.tmp" > "$AL_DIR/cua"; rm -f "$AL_DIR/cua.tmp"
al_ev equips avis "Equipo nuevo en Taller (br0.3): aa:bb:cc:00:08:21 (X), IP 10.0.3.21, puerto port3"; al_ronda
al_ev equips avis "Equipo nuevo en Taller (br0.3): aa:bb:cc:00:08:22 (X), IP 10.0.3.22, puerto port3"; al_ronda
E=$(cli gestio alertes estat)
comprova "alertas: sin conexión con Telegram → los mensajes esperan en la cola" bash -c "grep -qx 'cua|2' <<< \"\$1\" && grep -qE '^sense_connexio\|[0-9]+$' <<< \"\$1\"" _ "$E"
comprova "alertas: sin conexión: el historial dice que queda en la cola" grep -q '|error|.*queda en la cola' <<< "$(cli gestio alertes historial)"
comprova "alertas: sin conexión: los mensajes más viejos que el máximo se descartan" grep -q '|descartat|más de 24 h en la cola' <<< "$(cli gestio alertes historial)"
al_ftg; al_ronda
comprova "alertas: al volver la conexión salen juntos, con su hora y cuánto duró el corte" bash -c "grep '^sendMessage|555000111|' $FTG/ftg.log | grep '<b>2 avisos guardados sin conexión</b>' | grep 'Sin conexión con Telegram' | grep 'aa:bb:cc:00:08:21' | grep -q 'aa:bb:cc:00:08:22' && ! grep -q 'aa:bb:cc:00:08:20' $FTG/ftg.log"
E=$(cli gestio alertes estat)
comprova "alertas: cola vacía y sin «sin conexión» después" bash -c "grep -qx 'cua|0' <<< \"\$1\" && grep -qx 'sense_connexio|' <<< \"\$1\"" _ "$E"

# 429 (Telegram pide esperar), 401 (token mal), 400 (chat que no existe)
touch "$FTG/ftg_429"
al_ev equips avis "Equipo nuevo en Taller (br0.3): aa:bb:cc:00:08:31 (X), IP 10.0.3.31, puerto port3"; al_ronda
comprova "alertas: 429 retry_after: no se envía y se apunta hasta cuándo esperar" bash -c "! grep -q 'aa:bb:cc:00:08:31' $FTG/ftg.log && [ \"\$1\" -ge \"\$(date -d '-3 sec' +%s)\" ] && grep -q '|error|429 Too Many Requests.*(se reintenta en 2 s)' <<< \"\$(echo 'gestio alertes historial' | nc -U /run/dvelazquez-srv/ordres.sock)\"" _ "$(al_estat espera)"
sleep 3; al_ronda
comprova "alertas: 429: pasada la espera se envía" grep -q 'aa:bb:cc:00:08:31' "$FTG/ftg.log"
cli gestio alertes token "$(al_enc "$AL_TOK_MAL")" >/dev/null
comprova "alertas: token incorrecto → 401 Unauthorized con la pista" grep -q 'Error: .*401 Unauthorized' <<< "$(cli gestio alertes provar)"
comprova "alertas: estado con el error y Servicios en Error" bash -c "echo 'gestio alertes estat' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^error|Telegram rechaza los mensajes: ' && echo 'config serveis' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '^alertes|Alertas por Telegram|error|Telegram rechaza'"
cli gestio alertes token "$(al_enc "$AL_TOK")" >/dev/null
cli gestio alertes destinatari afegir 999000999 "$(al_enc Nadie)" >/dev/null
comprova "alertas: chat que no existe → 400 chat not found" grep -q 'Error: Nadie (999000999): .*chat not found' <<< "$(cli gestio alertes provar)"
cli gestio alertes destinatari esborrar 999000999 >/dev/null
cli gestio alertes provar >/dev/null
comprova "alertas: con el token bueno el error desaparece" test -z "$(al_estat error)"
cli gestio alertes diari >/dev/null; al_ronda
comprova "alertas: resumen diario (enviar uno ahora)" grep -q '<b>Resumen diario</b>' "$FTG/ftg.log"
H=$(cli gestio alertes historial)
comprova "alertas: historial con envíos OK, errores y descartes (como mucho 50)" bash -c "grep -q '|ok|' <<< \"\$1\" && grep -q '|error|' <<< \"\$1\" && grep -q '|descartat|' <<< \"\$1\" && [ \"\$(grep -c . <<< \"\$1\")\" -le 50 ]" _ "$H"
cli gestio alertes aplicar >/dev/null
comprova "servicios: alertas en marcha → Activo con los destinatarios" grep -q '^alertes|Alertas por Telegram|actiu|2 destinatario(s) · cada 30 s' <<< "$(cli config serveis)"

# Web
pag=$(web gestio/gestio_alertes.cgi)
comprova "web: página Alertas con Estado, Bot y destinatarios, Qué avisa, Cuándo e Historial" bash -c "for i in estat bot avisos quan historial; do grep -q \"id=\\\"\$i\\\"\" <<< \"\$1\" || exit 1; done; grep -q 'Móvil de Ana ñ' <<< \"\$1\" && grep -q 'Router &lt;8p&gt; &amp; co' <<< \"\$1\"" _ "$pag"
comprova "web: el token no sale en la página (solo «guardado»)" bash -c "! grep -qF -e '$AL_TOK' -e 'AAFprovesDVelazquez' <<< \"\$1\" && grep -q 'guardado · déjalo vacío' <<< \"\$1\"" _ "$pag"
comprova "web: explica pulsar Iniciar antes de buscar el chat_id" conte "$pag" 'pulsa <b>Iniciar</b>'
comprova "web: sin JavaScript en línea (on...=)" bash -c "! grep -qiE ' on[a-z]+=' <<< \"\$1\"" _ "$pag"
comprova "web: Comprobar el bot (el nombre escapado)" conte "$(web 'gestio/gestio_alertes.cgi?comprovar=1')" 'Bot correcto: @proves8p_bot (Router &lt;prueba&gt;)'
pag=$(web 'gestio/gestio_alertes.cgi?buscar=1')
comprova "web: Buscar mi chat_id: tabla con los chats (escapados) y «ya está»" bash -c "grep -q 'Grupo &lt;SCADA&gt; &amp; co' <<< \"\$1\" && grep -q 'ya está' <<< \"\$1\"" _ "$pag"
r=$(web_post gestio/gestio_alertes.cgi "accio=afegir&chat_id=-100555&etiqueta=$(al_enc 'Taller <B> & ñ')")
comprova "web: añadir destinatario (303) y la etiqueta escapada en la página" bash -c "grep -q '^303 .*gestio_alertes.cgi?m=.*#bot' <<< \"\$1\" && grep -q '^ALERTES_DESTI=-100555,' '$AL_CONF' && grep -q 'Taller &lt;B&gt; &amp; ñ' <<< \"\$(curl -s -b \"\$2\" '$WEB/gestio/gestio_alertes.cgi')\"" _ "$r" "$(sessio "$AUTH")"
web_post gestio/gestio_alertes.cgi "accio=treure&chat_id=-100555" >/dev/null
comprova "web: quitar destinatario" bash -c "! grep -q '^ALERTES_DESTI=-100555,' '$AL_CONF'"
AL_POST="accio=avisos&repeticio=5&nom=&format_hora=1&format_nom=1"
while IFS='|' read -r k t _ niv _; do [ "$k" = ev ] && [ "$t" != equip_nou ] && AL_POST+="&n_$t=$niv&m_$t="; done <<< "$(cli gestio alertes mostrar)"
r=$(web_post gestio/gestio_alertes.cgi "$AL_POST&e_equip_nou=1&n_equip_nou=critic&m_equip_nou=30")
comprova "web: Qué avisa: guarda tipos, nivel, minutos y formato (lo no marcado, apagado)" bash -c "grep -q '^303' <<< \"\$1\" && grep -qx 'ALERTES_EV_EQUIP_NOU=1,critic,30' '$AL_CONF' && grep -qx 'ALERTES_EV_VIGILA_CAIGUT=0,critic,' '$AL_CONF' && grep -qx 'ALERTES_REPETICIO=5' '$AL_CONF' && grep -qx 'ALERTES_FORMAT_EMOJI=0' '$AL_CONF' && grep -qx 'ALERTES_NOM=' '$AL_CONF'" _ "$r"
r=$(web_post gestio/gestio_alertes.cgi "accio=quan&interval=45&agrupa=0&limit_hora=200&silenci_inici=22:30&silenci_fi=06:15&d1=1&d7=1&silenci_mode=critics&resum_hora=08:00&cua_actiu=1&cua_hores=12&cua_max=100")
comprova "web: Cuándo: guarda intervalo, silencio (días), cola y casillas sin marcar" bash -c "grep -q '^303' <<< \"\$1\" && grep -qx 'ALERTES_INTERVAL=45' '$AL_CONF' && grep -qx 'ALERTES_SILENCI_DIES=17' '$AL_CONF' && grep -qx 'ALERTES_SILENCI_INICI=22:30' '$AL_CONF' && grep -qx 'ALERTES_SILENCI_ACTIU=0' '$AL_CONF' && grep -qx 'ALERTES_INFO_SILENCI=0' '$AL_CONF' && grep -qx 'ALERTES_CUA_HORES=12' '$AL_CONF'" _ "$r"
r=$(web_post gestio/gestio_alertes.cgi "accio=quan&interval=5&agrupa=0&limit_hora=200&silenci_inici=22:30&silenci_fi=06:15&silenci_mode=critics&resum_hora=08:00&cua_hores=12&cua_max=100")
comprova "web: Cuándo con un valor fuera de rango → error y no cambia nada" bash -c "grep -qE '^303 .*&e=%' <<< \"\$1\" && grep -qx 'ALERTES_INTERVAL=45' '$AL_CONF'" _ "$r"
r=$(web_post gestio/gestio_alertes.cgi "accio=token&token=$(al_enc "$AL_TOK")")
comprova "web: guardar el token desde la página" bash -c "grep -q '^303' <<< \"\$1\" && grep -qF '$AL_TOK' $AL_SEC/token" _ "$r"
comprova "web: sin el mismo origen se rechaza" bash -c "grep -q 'origen no válido' <<< \"\$(curl -s -b \"\$1\" --data accio=desactivar '$WEB/gestio/gestio_alertes.cgi')\" && grep -qx 'ALERTES_ACTIU=1' '$AL_CONF'" _ "$(sessio "$AUTH")"
comprova "web: menú de Gestión con Alertas y sus apartados" bash -c "grep -q 'gestio_alertes.cgi\" target=\"body\"><span class=\"ico\">&#128276;</span>Alertas</a>' <<< \"\$1\" && grep -q 'gestio_alertes.cgi#historial' <<< \"\$1\"" _ "$(web gestio/gestio-menu.cgi)"
comprova "DEBUG-LOG: el token nunca se apunta (ni en claro ni codificado)" bash -c "! grep -qF -e '$AL_TOK' -e '$(al_enc "$AL_TOK")' -e '$AL_TOK_MAL' -e '$(al_enc "$AL_TOK_MAL")' -e 'AAFprovesDVelazquez' /var/log/dvelazquez/debug.log"
web_post gestio/gestio_alertes.cgi "accio=desactivar" >/dev/null
comprova "web: Desactivar para el temporizador" bash -c "! systemctl is-active --quiet dvelazquez-alertes.timer && grep -qx 'ALERTES_ACTIU=0' '$AL_CONF'"
comprova "arranque, importar y fábrica arrancan las alertas; fábrica borra token, cola e historial" bash -c "grep -q 'gestio\" alertes aplicar' '$DVELAZQUEZ/scripts/config/config' && grep -q 'gestio\" alertes aplicar' '$DVELAZQUEZ/scripts/config/config_fabrica' && grep -q 'rm -rf /etc/dvelazquez/alertes /var/lib/dvelazquez/alertes' '$DVELAZQUEZ/scripts/config/config_fabrica'"
comprova "desinstalación: para el temporizador de las alertas" grep -q 'dvelazquez-alertes.timer' "$DVELAZQUEZ/install/uninstall_dvz"
comprova "instalador: conserva alertes.conf al reinstalar" grep -q 'scripts/gestio/alertes.conf' "$DVELAZQUEZ/install/install_variables.conf"

# Limpieza: todo como estaba
al_ftg_para
cli gestio alertes aturar >/dev/null
install -m 644 "$AL_COPIA/alertes.conf" "$AL_CONF"
install -m 644 "$AL_COPIA/ddns.conf" "$DVELAZQUEZ/scripts/gestio/ddns.conf"
rm -rf "$AL_DIR" "$AL_SEC" /etc/dvelazquez/ddns /var/lib/dvelazquez/ddns
[ -d "$AL_COPIA/dades" ] && cp -a "$AL_COPIA/dades" "$AL_DIR"
[ -d "$AL_COPIA/secret" ] && cp -a "$AL_COPIA/secret" "$AL_SEC"
if [ -f "$AL_COPIA/esdeveniments" ]; then cp -a "$AL_COPIA/esdeveniments" "$AL_EV"; else rm -f "$AL_EV"; fi
rm -f /run/dvelazquez/alertes_proves /run/dvelazquez/alertes_serveis_proves /run/dvelazquez/ddns_proves "$P8" /tmp/proves-alertes-mal.tgz
rm -rf "$FTG" "$AL_COPIA"
cli gestio ddns aplicar >/dev/null
cli gestio alertes aplicar >/dev/null
comprova "limpieza: alertes.conf como antes y sin restos de la prueba" bash -c "! grep -q 'proves8p\|555000111' '$AL_CONF' && [ ! -e /run/dvelazquez/alertes_proves ] && [ ! -e $FTG ]"

# Interfaces reservadas: la conexión de WSL con Windows nunca es un puerto del router
RS=$(mktemp -d); mkdir -p "$RS/eth0/device" "$RS/enx001122334455/device" "$RS/wlan0/device" "$RS/wlan0/wireless" "$RS/veth7"
comprova "puertos: una interfaz reservada no sale ni detectada ni en la lista fija" bash -c "source '$DVELAZQUEZ/scripts/utils/variables.conf'; source '$DVELAZQUEZ/scripts/utils/utils'; SYS_NET='$RS'; INTERFICIES_FISIQUES=''; INTERFICIES_RESERVADES='eth0'; [ \"\$(fnc_interfaces_fisiques | paste -sd' ')\" = 'enx001122334455' ] && INTERFICIES_FISIQUES='wan0 eth0 port1' && [ \"\$(fnc_interfaces_fisiques | paste -sd' ')\" = 'wan0 port1' ]"
rm -rf "$RS"
if grep -qi microsoft /proc/sys/kernel/osrelease; then
	comprova "WSL: el instalador reserva su conexión con Windows (eth0)" grep -qE '^INTERFICIES_RESERVADES="([^"]* )?eth0( [^"]*)?"' "$DVELAZQUEZ/scripts/utils/variables.conf"
fi

######################################################################
seccio "8z. Seguridad (auditoría 0.25.0): pruebas de concepto que ya no funcionan"
######################################################################
SOCK=/run/dvelazquez-srv/ordres.sock
# pc1 en la VLAN Admin con su IP de siempre (las pruebas anteriores la pueden haber cambiado)
for m in wan lan enrutar; do [ "$(cli $m estat | head -1)" = ACTIVAT ] || cli $m iniciar >/dev/null 2>&1; done
# La VLAN sin etiquetar de port1 (las secciones anteriores la pueden haber cambiado) y su puerta de enlace
IFS='|' read -r _ _ _ _ Z_VID _ Z_BR _ <<< "$(cli lan configurar bridge mostrar ports | grep '^port1|')"
Z_GW=$(cli gestio dns vlans | awk -F'|' -v i="${Z_BR:-br0}.${Z_VID:-1}" '$1 == i {print $2; exit}'); Z_GW=${Z_GW:-10.0.1.1}
pc pc1 ip -4 addr flush dev eth0; pc pc1 ip addr add "${Z_GW%.*}.10/24" dev eth0; pc pc1 ip route replace default via "$Z_GW"
for _ in 1 2 3 4 5; do [ "$(pc pc1 curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$Z_GW/dvelazquez/)" = 302 ] && break; sleep 2; done
PC1_IP=$(pc pc1 ip -4 -o addr show dev eth0 | awk '{print $4}' | head -1); PC1_IP=${PC1_IP%/*}
# Servicio de órdenes: socket Unix root:www-data 0660, ningún puerto TCP
comprova "seguridad: dvelazquez_srv no escucha en ningún puerto TCP (ni 1234)" bash -c "! ss -Hltnp | grep -q socat"
comprova "seguridad: el socket es root:www-data 660" test "$(stat -c '%U:%G %a' $SOCK)" = "root:www-data 660"
comprova_no "seguridad: un usuario cualquiera (nobody) no puede dar órdenes" runuser -u nobody -- bash -c "echo prompt | timeout 3 nc -U $SOCK | grep -q DVELAZQUEZ"
comprova "seguridad: www-data (la web) sí puede" runuser -u www-data -- bash -c "echo prompt | timeout 3 nc -U $SOCK | grep -q DVELAZQUEZ"
comprova_no "seguridad: desde la LAN (pc1) no se llega al servicio de órdenes" pc pc1 bash -c "echo prompt | timeout 3 nc -w 2 $Z_GW 1234 | grep -q ."
# Inyección de órdenes (antes: RCE como root con el nombre de la interfaz WAN)
WANCONF="$DVELAZQUEZ/scripts/wan/wan.conf"; cp -a "$WANCONF" /tmp/proves-wan.conf
rm -f /tmp/proves-pwn*
r=$(printf 'wan configurar guardar dhcp x$(id>/tmp/proves-pwn1)\n' | nc -U $SOCK)
comprova "inyección: \$( ) en la orden se rechaza (caracteres no permitidos)" bash -c "grep -q '^Error: la orden contiene caracteres no permitidos' <<< \"\$1\" && test ! -e /tmp/proves-pwn1" _ "$r"
r=$(cli wan configurar guardar dhcp noexiste0)
comprova "inyección: la WAN solo puede ser un puerto físico" bash -c "grep -q 'no es un puerto físico' <<< \"\$1\" && cmp -s '$WANCONF' /tmp/proves-wan.conf" _ "$r"
printf 'WAN_MODE=dhcp\nWAN_INT=x$(touch /tmp/proves-pwn2)\n' > "$WANCONF"
cli wan configurar mostrar parametres >/dev/null; cli enrutar estat >/dev/null; cli config serveis >/dev/null
comprova "inyección: wan.conf manipulado ya no se ejecuta (se lee sin source)" test ! -e /tmp/proves-pwn2
cp -a /tmp/proves-wan.conf "$WANCONF"
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode mode=dhcp --data-urlencode 'int=wan0;id>/tmp/proves-pwn3' "$WEB/wan/wan-configurar.cgi")
comprova "inyección (web): int=wan0;id>... rechazado y sin ejecutar" bash -c "grep -q 'Puerto WAN no válido' <<< \"\$1\" && test ! -e /tmp/proves-pwn3 && cmp -s '$WANCONF' /tmp/proves-wan.conf" _ "$r"
r=$(printf 'lan configurar vlan ports 10 /root/.s*\n' | nc -U $SOCK)
comprova "comodines: /root/.s* no se expande como root" bash -c "! grep -q '/root/.ssh' <<< \"\$1\"" _ "$r"
r=$(cli "lan configurar bridge esborrar x'--")
comprova "SQL: comilla en el nombre de interfaz rechazada" grep -q '^Error' <<< "$r"
r=$(cli "gestio vpn client afegir nom=a;touch/tmp/proves-vpn")
comprova "CLI: ; rechazado antes de llegar a la VPN" bash -c "grep -q '^Error' <<< \"\$1\" && test ! -e /tmp/proves-vpn" _ "$r"
# Escudo WAN
WAN_S=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | head -1); WAN_S=${WAN_S%/*}
comprova "escudo WAN: tabla inet dvelazquez_wan cargada" nft list table inet dvelazquez_wan
cli wan escut web 0 >/dev/null
comprova "escudo WAN: desde Internet NO se llega a la web (de fábrica)" test "$(pc isp curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$WAN_S/dvelazquez/)" = 000
comprova_no "escudo WAN: desde Internet tampoco al puerto 80" pc isp nc -z -w 2 "$WAN_S" 80
comprova "escudo WAN: desde la LAN (pc1) sí se llega a la web" bash -c "[ -z '$PC1_IP' ] || test \"\$(ip netns exec pc1 curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$Z_GW/dvelazquez/)\" = 302"
comprova "escudo WAN: el ping desde Internet sigue funcionando (limitado)" pc isp ping -c 1 -W 2 "$WAN_S"
comprova "escudo WAN: antispoofing en nftables (fib o las redes de la LAN) y sin redirecciones ICMP en la WAN" bash -c "t=\$(nft list table inet dvelazquez_wan); { grep -q 'fib saddr . iif oif missing' <<< \"\$t\" || grep -q 'ip saddr 10.0.1.0/24 counter packets [0-9]* bytes [0-9]* drop' <<< \"\$t\"; } && test \"\$(sysctl -n net.ipv4.conf.wan0.accept_redirects)\" = 0"
cli wan escut web 1 >/dev/null
comprova "escudo WAN: con WAN_WEB=1 la web se abre desde Internet" test "$(pc isp curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$WAN_S/dvelazquez/)" = 302
cli wan escut web 0 >/dev/null
comprova "escudo WAN: WAN_WEB se conserva al guardar la WAN" bash -c "cli() { echo \"\$*\" | nc -U $SOCK; }; cli wan escut web 1 >/dev/null; cli wan configurar guardar dhcp wan0 >/dev/null; grep -qx 'WAN_WEB=1' '$WANCONF'; r=\$?; cli wan escut web 0 >/dev/null; exit \$r"
# Apache
h=$(curl -s -D - -o /dev/null "$WEB/login/login.cgi")
comprova "Apache: Content-Security-Policy" grep -qi '^content-security-policy: default-src .self.' <<< "$h"
comprova "Apache: sin versión en la cabecera Server" grep -qix 'server: apache' <<< "$(tr -d '\r' <<< "$h" | grep -i '^server:')"
comprova "Apache: TRACE no permitido" bash -c "c=\$(curl -s -o /dev/null -w '%{http_code}' -X TRACE '$WEB/login/login.cgi'); [ \"\$c\" = 405 ] || [ \"\$c\" = 403 ]"
comprova "login: sin nombre del equipo ni versión antes de entrar" bash -c "! grep -q 'DVelázquez v[0-9]' <<< \"\$1\" && ! grep -q \"\$(hostname) · Router\" <<< \"\$1\"" _ "$(curl -s "$WEB/login/login.cgi")"
comprova "login CSRF: el formulario desde otro origen se rechaza" test "$(curl -s -o /dev/null -w '%{http_code}' -H 'Origin: https://evil.test' --data 'httpd_username=admin&httpd_password=admin' "$WEB/entrar")" = 403
comprova "login: httpd_location no redirige fuera" bash -c "! curl -s -o /dev/null -w '%{redirect_url}' --data 'httpd_username=admin&httpd_password=admin&httpd_location=https://evil.test/' '$WEB/entrar' | grep -q evil"
comprova "copias antiguas y plantillas no se sirven" bash -c "for u in lan/bak/lan.cgi scr_crear_nova_funcio; do c=\$(curl -s -o /dev/null -w '%{http_code}' -b '$(sessio "$AUTH")' '$WEB/'\$u); [ \"\$c\" = 403 ] || [ \"\$c\" = 404 ] || exit 1; done"
# CSRF por GET (enlace desde fuera, sin Referer)
estat_lan=$(cli lan estat | head -1)
r=$(curl -s -b "$(sessio "$AUTH")" "$WEB/lan/lan.cgi?comand=aturar")
comprova "CSRF GET: lan.cgi?comand=aturar sin origen no detiene la LAN" bash -c "grep -q 'Acción rechazada' <<< \"\$1\" && [ \"\$(echo 'lan estat' | nc -U $SOCK | head -1)\" = '$estat_lan' ]" _ "$r"
# Usuario normal: sin secretos ni DEBUG-LOG
printf '%s\n' 'Prova5678x' | htpasswd -i -B "$DVELAZQUEZ/auth/dvelazquez.htpasswd" provaseg >/dev/null 2>&1
comprova "usuario normal: no abre el DEBUG-LOG" test "$(web_codi debug/debug.cgi provaseg:Prova5678x)" != 200
comprova "usuario normal: no descarga la configuración de un cliente VPN" test "$(web_codi 'gestio/gestio_vpn_descarga.cgi?client=x' provaseg:Prova5678x)" != 200
htpasswd -D "$DVELAZQUEZ/auth/dvelazquez.htpasswd" provaseg >/dev/null 2>&1
# Reautenticación
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode accio=aplicar --data-urlencode confirmacio=1 --data-urlencode contrasenya=mala "$WEB/usuaris/usuaris-fabrica.cgi")
comprova "fábrica: sin la contraseña de admin no se aplica" grep -q 'contraseña de admin no es correcta' <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode accio=desinstalar --data-urlencode "confirmacio=Si estoy seguro de que deseo borrarlo" --data-urlencode contrasenya=mala "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "desinstalar: sin la contraseña de admin no se desinstala" bash -c "grep -q 'contraseña de admin no es correcta' <<< \"\$1\" && test -d $DVELAZQUEZ" _ "$r"
# Exportar / importar
mkdir -p /tmp/proves-nobody && chown nobody /tmp/proves-nobody
comprova "exportar: no escribe en una carpeta de otro usuario" grep -q '^Error: el destino debe estar en una carpeta de root' <<< "$(cli config exportar /tmp/proves-nobody/x.tgz)"
ln -sf /etc/proves-no-tocar /tmp/proves-enllac.tgz
cli config exportar /tmp/proves-enllac.tgz >/dev/null
comprova "exportar: no sigue un enlace simbólico" test ! -e /etc/proves-no-tocar
rm -rf /tmp/proves-nobody /tmp/proves-enllac.tgz
PAQ_S=/tmp/proves-seg.tgz
cli config exportar $PAQ_S >/dev/null
comprova "exportar: el paquete lleva firma y solo lo lee root" bash -c "tar -tzf $PAQ_S | grep -qx firma && [ \"\$(stat -c %a $PAQ_S)\" = 600 ]"
comprova "importar: el paquete firmado por este router no avisa" bash -c "r=\$(echo 'config importar comprovar $PAQ_S' | nc -U $SOCK); grep -q '^OK' <<< \"\$r\" && ! grep -q '^Aviso' <<< \"\$r\""
TS=$(mktemp -d); tar -xzf $PAQ_S -C "$TS"; echo "# cambio" >> "$TS/dns.conf"; (cd "$TS" && tar -czf /tmp/proves-seg-mod.tgz -- *)
comprova "importar: un paquete modificado avisa de que no es de este router" grep -q '^Aviso: el paquete no lo ha exportado este router' <<< "$(cli config importar comprovar /tmp/proves-seg-mod.tgz)"
comprova "importar (automático TFTP): sin firma válida no se aplica" grep -q '^Error: el paquete no está firmado' <<< "$(cli config importar auto /tmp/proves-seg-mod.tgz)"
rm -f "$TS/firma"; sqlite3 "$TS/dvelazquez.db" "ALTER TABLE dhcp_reserva ADD COLUMN x INTEGER CHECK (x IS NULL OR x > 0);"
(cd "$TS" && rm -f /tmp/proves-seg-mod.tgz && tar -czf /tmp/proves-seg-mod.tgz -- *)
comprova "importar: base de datos con expresiones en el esquema (CHECK) rechazada" grep -q 'esquema que no es de DVelázquez' <<< "$(cli config importar comprovar /tmp/proves-seg-mod.tgz)"
rm -rf "$TS" /tmp/proves-seg-mod.tgz $PAQ_S
# DNS dinámico: el token guardado no se puede mandar a otro servidor
DD_CONF="$DVELAZQUEZ/scripts/gestio/ddns.conf"; cp -a "$DD_CONF" /tmp/proves-ddns.conf; rm -rf /tmp/proves-ddns.secret; [ -d /etc/dvelazquez/ddns ] && cp -a /etc/dvelazquez/ddns /tmp/proves-ddns.secret
cli gestio ddns guardar proveidor=duckdns dominis=segtest token=11111111-2222-3333-4444-555555555555 >/dev/null
comprova "DDNS: cambiar a otro servidor sin volver a escribir el token se rechaza" grep -q 'hay que volver a escribir el token' <<< "$(cli gestio ddns guardar proveidor=dyndns2 servidor=evil.example usuari=x dominis=a.example.com)"
cp -a /tmp/proves-ddns.conf "$DD_CONF"; rm -rf /etc/dvelazquez/ddns; [ -d /tmp/proves-ddns.secret ] && mv /tmp/proves-ddns.secret /etc/dvelazquez/ddns; rm -f /tmp/proves-ddns.conf
cli gestio ddns aplicar >/dev/null 2>&1
# Listas propias del DNS: nada de IPs ni de la red local
comprova "DNS: lista propia con IP rechazada (SSRF)" grep -q '^Error' <<< "$(cli gestio dns url afegir https://10.0.1.1/lista.txt)"
comprova "DNS: lista propia en otro puerto rechazada (SSRF)" grep -q '^Error' <<< "$(cli gestio dns url afegir https://example.com:8443/lista.txt)"
# VPN: redes remotas solo privadas
comprova "VPN: red remota de Internet rechazada (1.1.1.1/32)" grep -q 'remotes: redes no válidas' <<< "$(cli gestio vpn client afegir nom=segrem remotes=1.1.1.1/32)"
comprova "VPN: red remota privada aceptada (192.168.77.0/24)" grep -q '^OK' <<< "$(cli gestio vpn client afegir nom=segrem remotes=192.168.77.0/24)"
cli gestio vpn client esborrar segrem >/dev/null 2>&1
# DEBUG-LOG: borrar el token aunque la orden venga con espacios de más
printf 'gestio  alertes  token  123456789%%3AAAFsecretoSecretoSecreto_abcdefghij\n' | nc -U $SOCK >/dev/null
comprova "DEBUG-LOG: el token no se registra aunque la orden lleve espacios dobles" bash -c "! grep -q secretoSecreto /var/log/dvelazquez/debug.log"
# Fuerza bruta: fail2ban
if command -v fail2ban-client >/dev/null && [ -n "$PC1_IP" ]; then
	for i in 1 2 3 4 5 6; do pc pc1 curl -sk -o /dev/null --max-time 3 --data 'httpd_username=admin&httpd_password=mala' https://$Z_GW/dvelazquez/entrar; done
	sleep 3
	comprova "fuerza bruta: tras 5 fallos fail2ban bloquea la IP" bash -c "fail2ban-client status dvelazquez-web | grep -q '$PC1_IP' && test \"\$(ip netns exec pc1 curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$Z_GW/dvelazquez/)\" = 000"
	fail2ban-client set dvelazquez-web unbanip "$PC1_IP" >/dev/null 2>&1
	comprova "fuerza bruta: desbloqueada, vuelve a llegar" test "$(pc pc1 curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$Z_GW/dvelazquez/)" = 302
fi
rm -f /tmp/proves-pwn* /tmp/proves-wan.conf

######################################################################
seccio "8s. Web: XSS, validación y acciones por POST"
######################################################################
SOCK=/run/dvelazquez-srv/ordres.sock
SOCK_NO=/run/proves8s-no-existeix.sock
for m in wan lan enrutar; do [ "$(cli $m estat | head -1)" = ACTIVAT ] || cli $m iniciar >/dev/null 2>&1; done
# Usuario normal (no admin) para las pruebas de permisos
S_USR=provas8s; S_PWD=Prova8sx99
printf '%s\n' "$S_PWD" | htpasswd -i -B "$DVELAZQUEZ/auth/dvelazquez.htpasswd" "$S_USR" >/dev/null 2>&1
# Ejecuta un CGI directamente como www-data, con el entorno que le da Apache
#   s_cgi <cgi> <REMOTE_USER> <cuerpo POST (vacío = GET)> [VARIABLE=valor...]
s_cgi() {
	local cgi="$1" u="$2" cos="$3" met=GET
	shift 3
	[ -n "$cos" ] && met=POST
	printf '%s' "$cos" | runuser -u www-data -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin \
		REQUEST_METHOD=$met CONTENT_LENGTH=${#cos} QUERY_STRING= HTTP_HOST=127.0.0.1 \
		HTTP_ORIGIN=https://127.0.0.1 REMOTE_USER="$u" "$@" \
		bash -c 'cd "$1" && exec ./"$2"' _ "$DVELAZQUEZ/cgi-bin/${cgi%/*}" "${cgi##*/}"
}
# fnc_url de web_comu (en un subshell: no cambia nada de las pruebas)
s_url() { ( source "$DVELAZQUEZ/scripts/utils/web_comu"; fnc_url "$1" ); }

# XSS reflejado: el bridge del formulario se valida (br0 ... br99) y se escapa
r=$(web_post_html lan/lan_nova_vlan.cgi "accio=desar&nom=Xss8s&vid=3950&ip_xarxa=10.39.50.0%2F24&ip_gateway=10.39.50.1%2F24&bridge=nou&bridge_nou=br1%22%3E%3Cscript%3Ealert(8)%3C%2Fscript%3E")
comprova "XSS: bridge con <script> en Crear VLAN rechazado" conte "$r" 'bridge no válido'
comprova_no "XSS: el <script> del bridge no se refleja en la página" conte "$r" '<script>alert(8)'
comprova_no "XSS: ni dentro de un atributo (data-bridge)" conte "$r" 'data-bridge="br1"'
comprova "XSS: la VLAN 3950 no se crea" bash -c "! echo 'lan configurar vlan mostrar' | nc -U $SOCK | grep -q '|3950|'"
r=$(web_post_html lan/lan_bridge.cgi "accio=iface_desar&iface=&nom=Xss8s&bridge=nou&bridge_nou=br1%22%3E%3Cimg%20src%3Dx%3E&vid=3950&ip=10.39.50.1&cidr=24")
comprova "XSS (LAN → Bridge): bridge con HTML rechazado" conte "$r" 'bridge no válido'
comprova_no "XSS (LAN → Bridge): el HTML no se refleja" conte "$r" '<img src=x>'
r=$(curl -s -b "$(sessio "$AUTH")" -H 'Origin: https://evil.test' --data 'accio=desar&nom=ZzEco8s&vid=3950&ip_xarxa=10.39.50.0%2F24&ip_gateway=10.39.50.1%2F24&bridge=br1%22%3E%3Cscript%3E' "$WEB/lan/lan_nova_vlan.cgi")
comprova "origen no válido: Crear VLAN rechazado" conte "$r" 'origen no válido'
comprova_no "origen no válido: no se vuelve a mostrar nada de lo enviado" conte "$r" 'ZzEco8s'
# Validación en la web: un valor con espacios no se convierte en varios argumentos
comprova "validación: STP «0 1» rechazado por la web (no llega como dos argumentos)" conte "$(web_post_html lan/lan_bridge.cgi 'accio=desar&stp=0%201&ageing=300')" 'STP debe ser 0'
comprova "validación: MAC con espacios rechazada (DHCP)" conte "$(web_post_html lan/lan_dhcp.cgi 'accio=alliberar&mac=00:11:22:33:44:55%20x')" 'MAC no válida'
comprova "validación: puerta de enlace no válida en Modificar VLAN" conte "$(web_post_html lan/lan_modificar_vlan.cgi 'accio=desar&vid=1&nom=Admin&ip_xarxa=10.0.1.0%2F24&ip_gateway=10.0.1.1%2F24%20x')" 'puerta de enlace no válida'
# CR/LF: nunca añade cabeceras a la respuesta (redirección)
h=$(curl -s -D - -o /dev/null -b "$(sessio "$AUTH")" -H "$ORIGIN" --data 'accio=iface_esborrar&iface=br0.3950%0D%0ASet-Cookie:%20proves8s=1' "$WEB/lan/lan_bridge.cgi")
comprova_no "CR/LF en iface (LAN → Bridge): no aparece ninguna cabecera nueva" grep -qi '^Set-Cookie: *proves8s' <<< "$h"
h=$(curl -s -D - -o /dev/null -b "$(sessio "$AUTH")" -H "$ORIGIN" --data 'accio=desar&iface=br0.1%0D%0ASet-Cookie:%20proves8s=1&actiu=0&inici=10.0.1.100&fi=10.0.1.150&hores=12&dns=1.1.1.1' "$WEB/lan/lan_dhcp.cgi")
comprova_no "CR/LF en iface (DHCP): no aparece ninguna cabecera nueva" grep -qi '^Set-Cookie: *proves8s' <<< "$h"
r=$( ( source "$DVELAZQUEZ/scripts/utils/web_comu"; fnc_web_redirigeix $'a.cgi?iface=br0.30\r\nSet-Cookie: proves8s=1' ) )
comprova "fnc_web_redirigeix: quita CR/LF de la Location (una sola cabecera)" bash -c "grep -qx 'Location: a.cgi?iface=br0.30Set-Cookie: proves8s=1' <<< \"\$1\" && ! grep -q '^Set-Cookie' <<< \"\$1\"" _ "$r"
# fnc_url con od -v: 16 bytes iguales o más ya no se resumen con '*'
A40=$(printf 'a%.0s' $(seq 40))
comprova "fnc_url: 40 caracteres iguales se codifican enteros (sin '*')" test "$(s_url "$A40")" = "$(printf '%%61%.0s' $(seq 40))"
D40="$A40.proves8s.test"
r=$(web_post gestio/gestio_dns.cgi "accio=permetre&domini=$D40")
comprova "fnc_url: un dominio con 40 letras iguales llega entero al servicio (DNS local)" bash -c "grep -q '^303 .*m=%4f%4b' <<< \"\$1\" && grep -q '^OK' <<< \"\$(echo 'gestio dns treure $D40' | nc -U $SOCK)\"" _ "$r"
# Servicio de órdenes que no responde: error, nunca «guardado» ni «Hecho.»
r=$(s_cgi wan/wan-configurar.cgi admin 'int=wan0&mode=dhcp' DVELAZQUEZ_SOCKET=$SOCK_NO)
comprova "sin servicio: guardar la WAN dice que el servicio no responde" conte "$r" 'El servicio de órdenes no responde'
comprova_no "sin servicio: guardar la WAN no dice «Configuración guardada»" conte "$r" 'Configuración guardada'
r=$(s_cgi lan/lan_bridge.cgi admin 'accio=desar&stp=0&ageing=300' DVELAZQUEZ_SOCKET=$SOCK_NO)
comprova "sin servicio: LAN → Bridge muestra el error" conte "$r" 'El servicio de órdenes no responde'
comprova_no "sin servicio: LAN → Bridge no redirige como si se hubiera guardado" conte "$r" 'Status: 303'
r=$(s_cgi wan/wan.cgi admin '' DVELAZQUEZ_SOCKET=$SOCK_NO)
comprova "sin servicio: el estado (fnc_web_resposta) muestra el error y no «Hecho.»" bash -c "grep -q 'El servicio de órdenes no responde' <<< \"\$1\" && ! grep -q 'Hecho.' <<< \"\$1\"" _ "$(grep -o 'msg-[a-z]*">[^<]*' <<< "$r")"
comprova "con servicio: el mismo CGI funciona (lo anterior era por el socket)" conte "$(s_cgi wan/wan.cgi admin '')" 'badge-ok'
# DEBUG-LOG: el propio CGI comprueba que sea admin
comprova "DEBUG-LOG: debug.cgi da 403 a un usuario normal (comprobación del CGI)" conte "$(s_cgi debug/debug.cgi "$S_USR" '')" 'Status: 403'
comprova "DEBUG-LOG: debug-dades.cgi da 403 a un usuario normal (comprobación del CGI)" conte "$(s_cgi debug/debug-dades.cgi "$S_USR" '' 'QUERY_STRING=format=text&n=10')" 'Status: 403'
comprova "DEBUG-LOG: por Apache, un usuario normal tampoco entra" test "$(web_codi debug/debug.cgi "$S_USR:$S_PWD")" != 200
comprova "DEBUG-LOG: admin sí entra" test "$(web_codi debug/debug.cgi)" = 200
# Acciones: solo por POST del mismo origen, y después 303 (F5 no las repite)
cli enrutar iniciar >/dev/null 2>&1
r=$(curl -s -b "$(sessio "$AUTH")" -e "$WEB/enrutar/enrutar-menu.cgi" "$WEB/enrutar/enrutar.cgi?comand=aturar")
comprova "GET ?comand=aturar (aunque venga de la web) no detiene nada" test "$(cli enrutar estat | head -1)" = ACTIVAT
comprova "GET ?comand=aturar: avisa de que no se ha hecho nada" conte "$r" 'No se ha hecho nada'
r=$(curl -s -b "$(sessio "$AUTH")" "$WEB/enrutar/enrutar.cgi?comand=estat")
comprova_no "GET ?comand=estat sin Referer: ya no dice «Acción rechazada»" conte "$r" 'Acción rechazada'
comprova "GET ?comand=estat sin Referer: muestra el estado" conte "$r" 'badge-ok'
r=$(curl -s -b "$(sessio "$AUTH")" -H 'Origin: https://evil.test' --data comand=aturar "$WEB/enrutar/enrutar.cgi")
comprova "POST comand=aturar de otro origen: rechazado" conte "$r" 'origen no válido'
comprova "POST comand=aturar de otro origen: no detiene nada" test "$(cli enrutar estat | head -1)" = ACTIVAT
r=$(web_post enrutar/enrutar.cgi "comand=aturar")
comprova "POST comand=aturar del mismo origen: 303 a ?fet=aturar" grep -q '^303 .*enrutar.cgi?fet=aturar&m=' <<< "$r"
comprova "POST comand=aturar del mismo origen: detiene el enrutamiento" test "$(cli enrutar estat | head -1)" = DESACTIVAT
comprova "tras la redirección: página con el resultado de la acción" conte "$(web 'enrutar/enrutar.cgi?fet=aturar')" 'Enrutar · Detener'
comprova "POST comand=borrar: acción desconocida" conte "$(web_post_html enrutar/enrutar.cgi 'comand=borrar')" 'Acción desconocida'
r=$(web_post enrutar/enrutar.cgi "comand=iniciar")
comprova "POST comand=iniciar: vuelve a arrancar (303)" bash -c "grep -q '^303 .*fet=iniciar' <<< \"\$1\" && [ \"\$(echo 'enrutar estat' | nc -U $SOCK | head -1)\" = ACTIVAT ]" _ "$r"
menus_8s=""
# Solo las líneas del menú (la página lleva los estilos: no se pasa entera a bash -c)
for m in wan enrutar lan; do menus_8s+=$(web "$m/$m-menu.cgi" | grep -E "nav-|<form|comand"); done
comprova "menús WAN y Enrutar: Iniciar / Detener son botones POST" bash -c "grep -q 'action=\"/dvelazquez/wan/wan.cgi\"' <<< \"\$1\" && grep -q 'action=\"/dvelazquez/enrutar/enrutar.cgi\"' <<< \"\$1\" && grep -q '<form class=\"nav-form\" method=\"post\"' <<< \"\$1\"" _ "$menus_8s"
comprova_no "menús: ningún enlace ?comand=iniciar|aturar|reiniciar" grep -qE 'comand=(iniciar|aturar|reiniciar)' <<< "$menus_8s"
# VPN: una cuenta normal no puede crear clientes ni cambiar la clave de uno que ya existe
cli gestio vpn client esborrar seg8s >/dev/null 2>&1; cli gestio vpn client esborrar seg8s2 >/dev/null 2>&1
cli gestio vpn client afegir nom=seg8s >/dev/null 2>&1
clau_abans=$(cli gestio vpn clients | awk -F'|' '$1 == "seg8s" {print $3}')
K8=$(command -v wg >/dev/null && wg genkey | wg pubkey); K8=${K8:-$(printf 'B%.0s' $(seq 42))A=}
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$(sessio "$S_USR:$S_PWD")" -H "$ORIGIN" --data-urlencode accio=client_clau --data-urlencode nom=seg8s --data-urlencode "clau_publica=$K8" "$WEB/gestio/gestio_vpn.cgi")
comprova "VPN: una cuenta normal no puede cambiar la clave de un cliente existente" bash -c "grep -q '^303 .*e=%45%72%72%6f%72' <<< \"\$1\" && [ -n '$clau_abans' ] && [ \"\$(echo 'gestio vpn clients' | nc -U $SOCK | awk -F'|' '\$1 == \"seg8s\" {print \$3}')\" = '$clau_abans' ]" _ "$r"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$(sessio "$S_USR:$S_PWD")" -H "$ORIGIN" --data-urlencode accio=client_claus --data-urlencode nom=seg8s "$WEB/gestio/gestio_vpn.cgi")
comprova "VPN: una cuenta normal no puede generar claves nuevas a un cliente" bash -c "grep -q '^303 .*e=%45%72%72%6f%72' <<< \"\$1\" && [ \"\$(echo 'gestio vpn clients' | nc -U $SOCK | awk -F'|' '\$1 == \"seg8s\" {print \$3}')\" = '$clau_abans' ]" _ "$r"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$(sessio "$S_USR:$S_PWD")" -H "$ORIGIN" --data-urlencode accio=client_nou --data-urlencode nom=seg8s2 --data-urlencode ip_mode=auto --data-urlencode origen=client --data-urlencode "clau_publica=$K8" --data-urlencode actiu=1 "$WEB/gestio/gestio_vpn.cgi")
comprova "VPN: una cuenta normal no puede crear clientes (con su propia clave)" bash -c "grep -q '^303 .*e=%45%72%72%6f%72' <<< \"\$1\" && ! echo 'gestio vpn clients' | nc -U $SOCK | grep -q '^seg8s2|'" _ "$r"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode accio=client_clau --data-urlencode nom=seg8s --data-urlencode "clau_publica=$K8" "$WEB/gestio/gestio_vpn.cgi")
comprova "VPN: admin sí puede cambiar la clave del cliente" bash -c "grep -q '^303 .*client=seg8s' <<< \"\$1\" && [ \"\$(echo 'gestio vpn clients' | nc -U $SOCK | awk -F'|' '\$1 == \"seg8s\" {print \$3}')\" = '$K8' ]" _ "$r"
cli gestio vpn client esborrar seg8s >/dev/null 2>&1; cli gestio vpn client esborrar seg8s2 >/dev/null 2>&1
htpasswd -D "$DVELAZQUEZ/auth/dvelazquez.htpasswd" "$S_USR" >/dev/null 2>&1
######################################################################
seccio "8t. Servicios: DDNS, nombres DNS, VPN, alertas, equipos e instalador"
######################################################################
# Se guarda todo lo que se toca y se deja como estaba al final
for m in wan lan enrutar; do [ "$(cli $m estat | head -1)" = ACTIVAT ] || cli $m iniciar >/dev/null 2>&1; done
T_BAK=$(mktemp -d)
T_DB="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
T_ESDEV=/var/lib/dvelazquez/esdeveniments
for f in ddns.conf dns.conf vpn.conf; do cp -a "$DVELAZQUEZ/scripts/gestio/$f" "$T_BAK/$f"; done
[ -d /etc/dvelazquez/ddns ] && cp -a /etc/dvelazquez/ddns "$T_BAK/ddns-secret"
[ -d /var/lib/dvelazquez/ddns ] && cp -a /var/lib/dvelazquez/ddns "$T_BAK/ddns-dades"
[ -f "$T_ESDEV" ] && cp -a "$T_ESDEV" "$T_BAK/esdeveniments"
T_DHCP=$(sqlite3 "$T_DB" ".mode insert dhcp" "SELECT * FROM dhcp;"; sqlite3 "$T_DB" ".mode insert dhcp_reserva" "SELECT * FROM dhcp_reserva;")
t_enc() { printf '%s' "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'; }
t_ev_n() { grep -c -- "$1" "$T_ESDEV" 2>/dev/null || true; }

# DNS dinámico: el token queda ligado a proveedor|servidor|usuario
cli gestio ddns desactivar >/dev/null 2>&1
rm -rf /etc/dvelazquez/ddns /var/lib/dvelazquez/ddns
r=$(cli gestio ddns guardar proveidor=duckdns dominis=proves8t "token=$(t_enc 11111111-2222-3333-4444-555555555555)")
comprova "DDNS: al guardar el token se guarda su destino (duckdns, solo root)" bash -c "grep -q '^OK' <<< \"\$1\" && [ \"\$(cat /etc/dvelazquez/ddns/desti)\" = 'duckdns||' ] && [ \"\$(stat -c '%U %a' /etc/dvelazquez/ddns/desti)\" = 'root 600' ]" _ "$r"
# Lo que haría un paquete importado (o editar ddns.conf a mano): otro servidor y usuario
sed -i -e 's/^DDNS_PROVEIDOR=.*/DDNS_PROVEIDOR=dyndns2/' -e 's/^DDNS_SERVIDOR=.*/DDNS_SERVIDOR=evil.example/' \
	-e 's/^DDNS_USUARI=.*/DDNS_USUARI=x/' -e 's/^DDNS_DOMINIS=.*/DDNS_DOMINIS=a.example.com/' "$DVELAZQUEZ/scripts/gestio/ddns.conf"
n_ev=$(t_ev_n '|ddns|error|DNS dinámico: falla la actualización')
r=$(cli gestio ddns actualitzar)
comprova "DDNS: ddns.conf cambiado a otro servidor → no manda el token (error claro y evento)" bash -c "grep -q '^Error: token sin enviar: el token guardado es de otro proveedor' <<< \"\$1\" && [ \"\$(grep -c '|ddns|error|DNS dinámico: falla la actualización' $T_ESDEV)\" -gt $n_ev ] && grep -q '|error||token sin enviar' /var/lib/dvelazquez/ddns/darrera" _ "$r"
comprova "DDNS: tampoco arranca el temporizador y el estado dice qué falta" bash -c "grep -q '^Error: no se puede activar: el token guardado es de otro' <<< \"\$(echo 'gestio ddns activar' | nc -U /run/dvelazquez-srv/ordres.sock)\" && grep -q '^falta|el token guardado es de otro' <<< \"\$(echo 'gestio ddns estat' | nc -U /run/dvelazquez-srv/ordres.sock)\""
comprova "DDNS: guardar otra cosa sin volver a escribir el token se rechaza" grep -q 'hay que volver a escribir el token' <<< "$(cli gestio ddns guardar interval=7)"
r=$(cli gestio ddns guardar "token=$(t_enc 'pa"s\w')")
comprova "DDNS: con el token escrito de nuevo, el destino pasa a ser el nuevo" bash -c "grep -q '^OK' <<< \"\$1\" && [ \"\$(cat /etc/dvelazquez/ddns/desti)\" = 'dyndns2|evil.example|x' ]" _ "$r"
# Una contraseña de dyndns2 nunca va a DuckDNS
sed -i -e 's/^DDNS_PROVEIDOR=.*/DDNS_PROVEIDOR=duckdns/' -e 's/^DDNS_DOMINIS=.*/DDNS_DOMINIS=proves8t/' "$DVELAZQUEZ/scripts/gestio/ddns.conf"
comprova "DDNS: la contraseña de dyndns2 no se manda a DuckDNS" grep -q '^Error: token sin enviar' <<< "$(cli gestio ddns actualitzar)"
echo 'duckdns||' > /etc/dvelazquez/ddns/desti
comprova "DDNS: a DuckDNS solo va un token con su formato" grep -q '^Error: el token guardado no es un token de DuckDNS' <<< "$(cli gestio ddns actualitzar)"
cli gestio ddns aturar >/dev/null 2>&1
install -m 644 "$T_BAK/ddns.conf" "$DVELAZQUEZ/scripts/gestio/ddns.conf"
rm -rf /etc/dvelazquez/ddns /var/lib/dvelazquez/ddns
[ -d "$T_BAK/ddns-secret" ] && cp -a "$T_BAK/ddns-secret" /etc/dvelazquez/ddns
[ -d "$T_BAK/ddns-dades" ] && cp -a "$T_BAK/ddns-dades" /var/lib/dvelazquez/ddns

# Dominio local: solo sufijos privados
cli gestio dns desactivar >/dev/null 2>&1
for d in com example.com local fabrica.local lan.com arpa; do
	comprova "DNS local: dominio $d rechazado" grep -q '^Error: domini: dominio local no válido: solo dominios privados' <<< "$(cli gestio dns guardar "domini=$d")"
done
for d in fabrica.lan home.arpa casa.internal localdomain; do
	comprova "DNS local: dominio $d aceptado" grep -q '^OK' <<< "$(cli gestio dns guardar "domini=$d")"
done
comprova "DNS local: el de fábrica (lan) sigue valiendo y FIABLES de fábrica = VLAN 1" bash -c "grep -q '^OK' <<< \"\$(echo 'gestio dns guardar domini=lan' | nc -U /run/dvelazquez-srv/ordres.sock)\" && grep -qx 'DNS_DOMINI=lan' '$DVELAZQUEZ/scripts/config/fabrica/dns.conf' && grep -qx 'fiables|1' <<< \"\$(echo 'gestio dns mostrar' | nc -U /run/dvelazquez-srv/ordres.sock)\""
comprova "DNS local: FIABLES no válido rechazado" grep -q '^Error: fiables' <<< "$(cli gestio dns guardar fiables=0,5000)"

# DNS local: no arranca si otro programa tiene el puerto 53 de una IP del router (y no se guarda)
T_GW=$(cli gestio dns vlans | awk -F'|' '$5 != "-" && $6 == 1 {print $2; exit}')
if [ -n "$T_GW" ]; then
	python3 -c 'import socket, sys, time; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind((sys.argv[1], 53)); time.sleep(20)' "$T_GW" >/dev/null 2>&1 &
	T_PY=$!; sleep 1
	r=$(cli gestio dns activar)
	comprova "DNS local: puerto 53 de $T_GW ocupado → Error y dns.conf sin activar" bash -c "grep -q '^Error: no se puede activar: el puerto 53 de $T_GW ya lo usa otro programa' <<< \"\$1\" && grep -qx 'DNS_ACTIU=0' '$DVELAZQUEZ/scripts/gestio/dns.conf'" _ "$r"
	kill "$T_PY" 2>/dev/null; wait "$T_PY" 2>/dev/null
fi

# Nombres locales: el nombre que dice un equipo solo se publica desde las VLANs de confianza
cli gestio dns guardar "servidors=192.168.77.53" fiables=1 >/dev/null
cli gestio dns activar >/dev/null
T_IF1=$(cli gestio dns vlans | awk -F'|' '$1 ~ /\.1$/ && $5 != "-" && $6 == 1 {print $1 "|" $2; exit}')
T_IFN=$(cli gestio dns vlans | awk -F'|' '$1 !~ /\.1$/ && $5 != "-" && $6 == 1 {print $1 "|" $2; exit}')
if [ -n "$T_IF1" ] && [ -n "$T_IFN" ]; then
	T_P1=${T_IF1#*|}; T_P1=${T_P1%.*}; T_PN=${T_IFN#*|}; T_PN=${T_PN%.*}
	cli lan dhcp reservar 02:00:00:8b:00:01 "$T_P1.95" camara8t >/dev/null
	T_DD="$DVELAZQUEZ/scripts/gestio/dns_dhcp"
	"$T_DD" add 02:00:00:8b:00:02 "$T_PN.96" intrus8t
	comprova "nombres: una concesión de una VLAN que no es de confianza (${T_IFN%|*}) no se publica" bash -c "! grep -q 'intrus8t' <<< \"\$1\"" _ "$(cli gestio dns noms)"
	"$T_DD" del 02:00:00:8b:00:02 "$T_PN.96" intrus8t
	"$T_DD" add 02:00:00:8b:00:03 "$T_PN.97" camara8t
	comprova "nombres: un equipo de otra VLAN no le quita el nombre a una reserva" bash -c "[ \"\$(grep -c '|camara8t\.lan$' <<< \"\$1\")\" = 1 ] && grep -qx '$T_P1.95|camara8t.lan' <<< \"\$1\"" _ "$(cli gestio dns noms)"
	"$T_DD" del 02:00:00:8b:00:03 "$T_PN.97" camara8t
	"$T_DD" add 02:00:00:8b:00:04 "$T_P1.98" camara8t
	comprova "nombres: ni uno de la VLAN de confianza" bash -c "[ \"\$(grep -c '|camara8t\.lan$' <<< \"\$1\")\" = 1 ] && grep -qx '$T_P1.95|camara8t.lan' <<< \"\$1\"" _ "$(cli gestio dns noms)"
	"$T_DD" del 02:00:00:8b:00:04 "$T_P1.98" camara8t
	"$T_DD" add 02:00:00:8b:00:05 "$T_P1.99" propi8t
	comprova "nombres: una concesión de la VLAN de confianza (${T_IF1%|*}) sí se publica" grep -qx "$T_P1.99|propi8t.lan" <<< "$(cli gestio dns noms)"
	"$T_DD" del 02:00:00:8b:00:05 "$T_P1.99" propi8t
fi

# VPN: las redes remotas de un cliente no pueden tapar el DNS ni la puerta de enlace de la WAN
cli gestio vpn desactivar >/dev/null 2>&1
r=$(cli gestio vpn client afegir nom=t8dns remotes=192.168.77.0/24)
comprova "VPN: red remota con el DNS de Internet del DNS local (192.168.77.53) rechazada" bash -c "grep -q 'contiene 192.168.77.53 (DNS de Internet del DNS local)' <<< \"\$1\" && ! grep -q '^VPN_CLIENT=t8dns|' '$DVELAZQUEZ/scripts/gestio/vpn.conf'" _ "$r"
comprova "VPN: red remota que no tapa nada aceptada" grep -q '^OK' <<< "$(cli gestio vpn client afegir nom=t8rem remotes=192.168.79.0/24)"
cli gestio vpn activar >/dev/null
comprova "VPN: la ruta a la red remota va con métrica alta (9000)" bash -c "ip -4 route show dev wg0 | grep -q '^192.168.79.0/24 .*metric 9000'"
cp -a "$DVELAZQUEZ/scripts/gestio/vpn.conf" "$T_BAK/vpn-actiu.conf"
r=$(cli gestio vpn guardar port=53)
comprova "VPN: guardar port=53 con el DNS local en marcha → Error, vpn.conf sin cambios y la VPN sigue" bash -c "grep -q '^Error: no se guarda: el puerto UDP 53 ya lo usa otro programa' <<< \"\$1\" && cmp -s '$DVELAZQUEZ/scripts/gestio/vpn.conf' '$T_BAK/vpn-actiu.conf' && wg show wg0 listen-port | grep -qx 51820" _ "$r"
# El DNS de Internet pasa a estar en la red remota: al aplicar, ese cliente no se conecta
cli gestio dns guardar "servidors=192.168.79.53" >/dev/null
n_ev=$(t_ev_n '|vpn|avis|VPN: el cliente t8rem no se conecta')
r=$(cli gestio vpn aplicar)
comprova "VPN: al aplicar, un cliente cuya red tapa el DNS se queda fuera con aviso y evento" bash -c "grep -q '^Aviso: el cliente t8rem no se conecta: la red 192.168.79.0/24 contiene 192.168.79.53' <<< \"\$1\" && ! wg show wg0 allowed-ips | grep -q '192.168.79.0/24' && ! ip -4 route show dev wg0 | grep -q 192.168.79.0 && [ \"\$(grep -c '|vpn|avis|VPN: el cliente t8rem no se conecta' $T_ESDEV)\" -gt $n_ev ] && grep -q '^VPN_CLIENT=t8rem|.*|1|router$' '$DVELAZQUEZ/scripts/gestio/vpn.conf'" _ "$r"
cli gestio vpn desactivar >/dev/null 2>&1
cli gestio vpn client esborrar t8rem >/dev/null 2>&1

# Alertas: vaciar la cola espera a que acabe la ronda de envío (mismo bloqueo)
mkdir -p /run/dvelazquez
flock /run/dvelazquez/alertes.lock sleep 3 &
T_FL=$!; sleep 0.5
t0=$(date +%s); cli gestio alertes cua buidar >/dev/null; t1=$(date +%s)
comprova "alertas: «vaciar cola» espera al bloqueo de la ronda" test $((t1 - t0)) -ge 2
wait "$T_FL" 2>/dev/null

# Equipos: inundación de MAC (fuentes simuladas, inventario en una carpeta aparte)
T_EQ=$(mktemp -d)
t_flood() {
	bash -c 'source "$1/scripts/utils/variables.conf"; source "$DIR_SCRIPTS/utils/utils"
		EQUIPS_DIR="$2"; EQUIPS_BLOQUEIG="$2/lock"; source "$DIR_SCRIPTS/monitor/monitor_equips"; ESDEV_FITXER="$2/esdev"; T_N="$3"
		fnc_equips_font_neigh() { :; }; fnc_equips_font_leases() { :; }; fnc_equips_font_reserves() { :; }
		fnc_equips_font_fdb() { local i; for ((i = 0; i < T_N; i++)); do printf "02:f1:00:00:%02x:%02x dev port3 vlan 3 master br0\n" $((i / 256)) $((i % 256)); done; }
		fnc_equips_recollir' _ "$DVELAZQUEZ" "$T_EQ" "$1"
}
t_flood 0 >/dev/null; t_flood 2 >/dev/null
r=$(t_flood 300)
comprova "equipos: 298 MAC nuevas en una VLAN → no se añaden (posible inundación)" bash -c "grep -q ', 0 nuevo(s), 298 sin añadir (posible inundación de MAC)' <<< \"\$1\" && [ \"\$(sqlite3 '$T_EQ/equips.db' 'SELECT COUNT(*) FROM equip;')\" = 2 ]" _ "$r"
t_flood 300 >/dev/null
comprova "equipos: un solo evento de inundación (no uno por MAC ni uno por recogida)" bash -c "[ \"\$(grep -c '|equips|avis|Posible inundación de MAC en .*br0\.3.*: 298 equipos nuevos' '$T_EQ/esdev')\" = 1 ] && [ \"\$(grep -c 'Equipo nuevo' '$T_EQ/esdev')\" = 2 ]"
sqlite3 "$T_EQ/equips.db" "UPDATE equip SET darrer = darrer - 40 * 86400;"
r=$(t_flood 0)
comprova "equipos: los sin aprobar que no se ven en 30 días se borran" bash -c "grep -q '2 sin aprobar borrado(s) por no verse en 30 día(s)' <<< \"\$1\" && [ \"\$(sqlite3 '$T_EQ/equips.db' 'SELECT COUNT(*) FROM equip;')\" = 0 ]" _ "$r"
rm -rf "$T_EQ"

# Instalador: lo que excluye el tar (nombres sin «./») y variables que se conservan
T_IN=$(mktemp -d)
mkdir -p "$T_IN/src/scripts/bd" "$T_IN/src/scripts/scr_x" "$T_IN/src/cgi-bin/lan/bak" "$T_IN/src/cgi-bin/scr_y"
for f in scripts/bd/dvelazquez.db scripts/bd/dvelazquez.db-journal scripts/bd/lan_bd scripts/scr_x/a cgi-bin/lan/bak/l.cgi cgi-bin/lan/ok.cgi cgi-bin/scr_y/b; do echo x > "$T_IN/src/$f"; done
L=$(bash -c 'eval "$(sed -n "/^fnc_tar_instalacio() {/,/^}/p" "$1/install/install_dvz")"; fnc_tar_instalacio "$2/src" cgi-bin scripts | tar -tf -' _ "$DVELAZQUEZ" "$T_IN")
comprova "instalador: el tar no lleva la base de datos del repositorio ni copias antiguas" bash -c "grep -qx 'scripts/bd/lan_bd' <<< \"\$1\" && grep -qx 'cgi-bin/lan/ok.cgi' <<< \"\$1\" && ! grep -qE '^(scripts/bd/dvelazquez\.db|cgi-bin/lan/bak|cgi-bin/scr_|scripts/scr_)' <<< \"\$1\"" _ "$L"
mkdir -p "$T_IN/desti/scripts/utils"
printf 'X=1\nINTERFICIES_FISIQUES="wan0 port1 port2"\nINTERFICIES_RESERVADES="eth9"\n' > "$T_IN/desti/scripts/utils/variables.conf"
r=$(bash -c 'eval "$(awk "/^fnc_vars_[a-z]*\\(\\) \\{/,/^}/" "$1/install/install_dvz")"; f="$2/desti/scripts/utils/variables.conf"
	v=$(fnc_vars_conservades "$f"); cp "$1/scripts/utils/variables.conf" "$f"; sed -i "s/^INTERFICIES_\(FISIQUES\|RESERVADES\)=.*/INTERFICIES_\1=\"\"/" "$f"
	fnc_vars_restaura "$f" "$v" >/dev/null; fnc_vars_reserva "$f" eth0 eth9 >/dev/null; grep "^INTERFICIES_" "$f"' _ "$DVELAZQUEZ" "$T_IN")
comprova "instalador: reinstalar conserva INTERFICIES_FISIQUES y añade (sin repetir) a INTERFICIES_RESERVADES" bash -c "grep -qx 'INTERFICIES_FISIQUES=\"wan0 port1 port2\"' <<< \"\$1\" && grep -qx 'INTERFICIES_RESERVADES=\"eth9 eth0\"' <<< \"\$1\"" _ "$r"
comprova "instalador: la instalación del laboratorio conserva INTERFICIES_FISIQUES" grep -qE '^INTERFICIES_FISIQUES="[^"]+"' "$DVELAZQUEZ/scripts/utils/variables.conf"
rm -rf "$T_IN"
if [ -f /etc/fail2ban/jail.d/dvelazquez.conf ]; then
	comprova "fail2ban: la jaula usa los puertos configurados de la web" bash -c "source '$DVELAZQUEZ/install/install_variables.conf'; grep -qx \"port = \$APACHE_PORT_HTTP,\$APACHE_PORT_HTTPS\" /etc/fail2ban/jail.d/dvelazquez.conf"
fi

# Limpieza: todo como estaba
cli gestio dns aturar >/dev/null 2>&1
for f in dns.conf vpn.conf; do install -m 644 "$T_BAK/$f" "$DVELAZQUEZ/scripts/gestio/$f"; done
sqlite3 "$T_DB" "DELETE FROM dhcp; DELETE FROM dhcp_reserva;"
[ -n "$T_DHCP" ] && sqlite3 "$T_DB" <<< "$T_DHCP"
cli lan dhcp aplicar >/dev/null 2>&1
cli gestio dns aplicar >/dev/null 2>&1
cli gestio vpn aplicar >/dev/null 2>&1
cli gestio ddns aplicar >/dev/null 2>&1
rm -f /etc/dvelazquez/wireguard/clients/t8*.key /etc/dvelazquez/wireguard/clients/t8*.psk
if [ -f "$T_BAK/esdeveniments" ]; then cp -a "$T_BAK/esdeveniments" "$T_ESDEV"; else rm -f "$T_ESDEV"; fi
rm -rf "$T_BAK"
######################################################################
seccio "8q. Configuración: firma, secuencia y guardado"
######################################################################
SOCK=/run/dvelazquez-srv/ordres.sock
CLAU=/etc/dvelazquez/config-firma.key
SEQ_A=/etc/dvelazquez/config-sequencia-aplicada
GUARDADA=/etc/dvelazquez/config
Q=$(mktemp -d)
# Lo que se cambia aquí se deja como estaba al final
[ -e "$SEQ_A" ] && cp -a "$SEQ_A" "$Q/seq-aplicada"
[ -d "$GUARDADA" ] && cp -a "$GUARDADA" "$Q/guardada"
cli config exportar $Q/a.tgz >/dev/null      # (crea la clave si no la había)
cp -a "$CLAU" "$Q/clau"
mal_q() { rm -rf "${Q:?}/x"; mkdir "$Q/x"; tar -xzf "$1" -C "$Q/x"; }
paq_q() { rm -f "$1"; (cd "$Q/x" && tar -czf "$1" -- *); }

# La clave nunca en la línea de órdenes (cualquier usuario lee /proc/<pid>/cmdline)
sh -c "sleep 3; true $(cat "$CLAU")" & CTL=$!
sleep 0.5
comprova "firma: (control) la búsqueda en /proc/*/cmdline encuentra la clave si está en la línea de órdenes" bash -c "grep -qalsF -f $CLAU /proc/[0-9]*/cmdline"
kill $CTL 2>/dev/null; wait $CTL 2>/dev/null
( for i in 1 2 3 4; do cli config exportar $Q/b.tgz >/dev/null; cli config importar comprovar $Q/b.tgz >/dev/null; done; touch $Q/fi ) &
vist=0
while [ ! -e $Q/fi ]; do grep -qalsF -f "$CLAU" /proc/[0-9]*/cmdline && vist=1; done
wait
comprova "firma: la clave nunca aparece en /proc/*/cmdline al exportar e importar" test "$vist" = 0
comprova "firma: paquete exportado firmado (64 cifras hexadecimales)" bash -c "tar -xzOf $Q/b.tgz firma | grep -qxE '[0-9a-f]{64}'"

# Firma vacía o clave inservible: nunca se acepta
mal_q $Q/a.tgz; : > $Q/x/firma; paq_q $Q/buida.tgz
comprova "firma vacía: la aplicación automática la rechaza" grep -q '^Error: el paquete no está firmado' <<< "$(cli config importar auto $Q/buida.tgz)"
comprova "firma vacía: importar a mano avisa de que no es de este router" grep -q '^Aviso: el paquete no lo ha exportado' <<< "$(cli config importar comprovar $Q/buida.tgz)"
mv "$CLAU" "$Q/clau-real"; mkdir "$CLAU"
comprova "clave inservible: exportar falla y no deja un paquete sin firma" bash -c "grep -q '^Error: no se ha podido firmar' <<< \"\$(echo 'config exportar $Q/c.tgz' | nc -U $SOCK)\" && test ! -e $Q/c.tgz"
comprova "clave inservible: una firma vacía tampoco vale" grep -q '^Error: el paquete no está firmado' <<< "$(cli config importar auto $Q/buida.tgz)"
rmdir "$CLAU"; mv "$Q/clau-real" "$CLAU"

# Secuencia: la aplicación automática solo acepta paquetes más nuevos que el último aplicado
seq_a=$(tar -xzOf $Q/a.tgz sequencia)
comprova "secuencia: el paquete lleva número y uso (guardar) dentro de la firma" bash -c "[[ '$seq_a' =~ ^[0-9]+$ ]] && [ \"\$(tar -xzOf $Q/a.tgz us)\" = guardar ]"
comprova "secuencia: cada exportación tiene un número más alto" test "$(tar -xzOf $Q/b.tgz sequencia)" -gt "$seq_a"
(umask 077; echo "$seq_a" > "$SEQ_A")   # como si ya se hubiera aplicado el paquete a
comprova "secuencia: un paquete ya aplicado (o más antiguo) no se aplica solo" grep -q '^Error: paquete antiguo o ya aplicado' <<< "$(cli config importar auto $Q/a.tgz)"
comprova "secuencia: a mano se puede cargar, pero avisa de que es antiguo" bash -c "r=\$(echo 'config importar comprovar $Q/a.tgz' | nc -U $SOCK); grep -q '^Aviso: paquete ANTIGUO' <<< \"\$r\" && grep -q '^OK' <<< \"\$r\""
mal_q $Q/a.tgz; echo 999999999 > $Q/x/sequencia; paq_q $Q/seq.tgz
comprova "secuencia: cambiar el número rompe la firma" grep -q '^Error: el paquete no está firmado' <<< "$(cli config importar auto $Q/seq.tgz)"
mal_q $Q/a.tgz; rm -f "$Q/x/sequencia" "$Q/x/us"; signa $Q/x; paq_q $Q/vell.tgz
comprova "secuencia: un paquete firmado sin número (versión anterior) no se aplica solo" grep -q '^Error: el paquete es de una versión anterior' <<< "$(cli config importar auto $Q/vell.tgz)"
cli config exportar $Q/d.tgz descarga >/dev/null
comprova "descarga: el paquete publicado para descargar lleva us=descarga" test "$(tar -xzOf $Q/d.tgz us 2>/dev/null)" = descarga
comprova "descarga: nunca se aplica solo aunque sea nuevo y esté firmado" grep -q '^Error: es el archivo de descarga' <<< "$(cli config importar auto $Q/d.tgz)"
comprova "descarga: a mano sí se puede comprobar" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar $Q/d.tgz)"

# Esquema de la base de datos: lista blanca (exactamente el de lan_bd)
mal_q $Q/a.tgz; rm -f "$Q/x/firma"
sqlite3 $Q/x/dvelazquez.db "CREATE TABLE r2 (mac TEXT PRIMARY KEY, ip TEXT NOT NULL UNIQUE); INSERT INTO r2 SELECT mac, ip FROM dhcp_reserva; DROP TABLE dhcp_reserva; ALTER TABLE r2 RENAME TO dhcp_reserva;"
paq_q $Q/esq.tgz
comprova "esquema: una tabla a la que le falta una columna se rechaza" grep -q 'esquema que no es de DVelázquez' <<< "$(cli config importar comprovar $Q/esq.tgz)"
mal_q $Q/a.tgz; rm -f "$Q/x/firma"
sqlite3 $Q/x/dvelazquez.db "CREATE TABLE r2 (mac TEXT PRIMARY KEY, ip TEXT NOT NULL UNIQUE, nom TEXT DEFAULT/**/(lower(''))); INSERT INTO r2 SELECT * FROM dhcp_reserva; DROP TABLE dhcp_reserva; ALTER TABLE r2 RENAME TO dhcp_reserva;"
paq_q $Q/esq.tgz
comprova "esquema: DEFAULT con una función escondida tras un comentario se rechaza" grep -q 'esquema que no es de DVelázquez' <<< "$(cli config importar comprovar $Q/esq.tgz)"
mal_q $Q/a.tgz; rm -f "$Q/x/firma"
sqlite3 $Q/x/dvelazquez.db "PRAGMA foreign_keys=OFF; BEGIN; CREATE TABLE vlan_nova (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			vid INTEGER NOT NULL,
			nom TEXT NOT NULL,
			lan_id INTEGER NOT NULL UNIQUE,
			bridge TEXT NOT NULL DEFAULT 'br0',
			UNIQUE(bridge, vid),
			FOREIGN KEY(lan_id) REFERENCES lan(id) ON DELETE CASCADE);
	INSERT INTO vlan_nova SELECT id, vid, nom, lan_id, bridge FROM vlan; DROP TABLE vlan; ALTER TABLE vlan_nova RENAME TO vlan; COMMIT;"
paq_q $Q/esq.tgz
comprova "esquema: una base de datos migrada en la 0.10 (tabla renombrada) se sigue aceptando" grep -q '^OK Paquete válido' <<< "$(cli config importar comprovar $Q/esq.tgz)"

# Nombres de los archivos del paquete: exactos
mal_q $Q/a.tgz; echo x > "$Q/x/moduls data"; paq_q $Q/esp.tgz
comprova "paquete: un archivo con espacios hecho de nombres válidos ('moduls data') se rechaza" grep -q '^Error: el paquete contiene algo que no es' <<< "$(cli config importar comprovar $Q/esp.tgz)"
# WAN_INT: solo un puerto físico de este PC
for w in br0.1 lo; do
	mal_q $Q/a.tgz; rm -f "$Q/x/firma"; sed -i "s/^WAN_INT=.*/WAN_INT=$w/" $Q/x/wan.conf; paq_q $Q/wan.tgz
	comprova "paquete: WAN_INT=$w (no es un puerto físico) rechazado" grep -q 'no es un puerto físico' <<< "$(cli config importar comprovar $Q/wan.tgz)"
done

# Exportar: la carpeta real, sin enlaces en ningún punto del camino
mkdir -p /tmp/proves-real; ln -sfn /tmp/proves-real /tmp/proves-enllac-dir
comprova "exportar: /./ a través de un enlace simbólico rechazado" bash -c "grep -q '^Error: el destino debe estar en una carpeta de root' <<< \"\$(echo 'config exportar /tmp/proves-enllac-dir/./x.tgz' | nc -U $SOCK)\" && test ! -e /tmp/proves-real/x.tgz"
comprova "exportar: carpeta que es un enlace simbólico rechazada" bash -c "grep -q '^Error: el destino debe estar en una carpeta de root' <<< \"\$(echo 'config exportar /tmp/proves-enllac-dir/x.tgz' | nc -U $SOCK)\" && test ! -e /tmp/proves-real/x.tgz"
mkdir -p /tmp/proves-real/sub && chmod 777 /tmp/proves-real
comprova "exportar: carpeta dentro de otra en la que puede escribir cualquiera rechazada" grep -q '^Error: el destino debe estar en una carpeta de root' <<< "$(cli config exportar /tmp/proves-real/sub/x.tgz)"
rm -rf /tmp/proves-real /tmp/proves-enllac-dir

# Guardar: de uno en uno (flock), completo, y el arranque se recupera de un corte
( cli config guardar > $Q/g1 ) & ( cli config guardar > $Q/g2 ) &
wait
comprova "guardar: dos a la vez acaban bien y la configuración guardada queda completa" bash -c "grep -q '^OK' $Q/g1 && grep -q '^OK' $Q/g2 && test -f $GUARDADA/empremta && test -s $GUARDADA/dvelazquez.db && test ! -e $GUARDADA.antiga"
comprova "guardar: el bloqueo solo lo puede abrir root (600)" test "$(stat -c '%U %a' /etc/dvelazquez/config.lock)" = "root 600"
G=$(mktemp -d)
mkdir "$G/config.antiga"; echo x > "$G/config.antiga/empremta"; echo x > "$G/config.antiga/dvelazquez.db"; echo "wan=1" > "$G/config.antiga/moduls"
DIR_CONFIG_GUARDADA="$G/config" bash -c "source $DVELAZQUEZ/scripts/config/config >/dev/null 2>&1; fnc_config_recupera"
comprova "guardar: si se corta entre los dos cambios de nombre, vale la anterior (.antiga)" bash -c "test -f $G/config/empremta && test ! -e $G/config.antiga"
rm -rf "${G:?}"

# «Configuración de fábrica»: clave de firma nueva
comprova "fábrica: fnc_fabrica_esborra_dades cambia la clave de firma" bash -c "source $DVELAZQUEZ/scripts/config/config >/dev/null 2>&1; declare -f fnc_fabrica_esborra_dades | grep -q fnc_fabrica_rota_clau"
bash -c "source $DVELAZQUEZ/scripts/config/config >/dev/null 2>&1; fnc_fabrica_rota_clau"
comprova "fábrica: la clave es otra (y válida)" bash -c "grep -qxE '[0-9a-f]{64}' $CLAU && ! cmp -s $CLAU $Q/clau"
comprova "fábrica: con la clave nueva, un paquete exportado antes ya no se aplica solo" grep -q '^Error: el paquete no está firmado' <<< "$(cli config importar auto $Q/b.tgz)"
cp -a "$Q/clau" "$CLAU"

# TFTP: subidas seguidas, otra carga en marcha, IP manual ocupada y carpeta ajena
DADES=/var/lib/dvelazquez/tftp
TCONF="$DVELAZQUEZ/scripts/gestio/tftp.conf"; cp -a "$TCONF" $Q/tftp.conf
TCARPETA=$(cli gestio tftp mostrar | sed -n 's/^carpeta|//p'); TPUJ=$(cli gestio tftp mostrar | sed -n 's/^fitxer_pujada|//p')
if [ -n "$TCARPETA" ] && [ -n "$TPUJ" ] && ! systemctl is-active --quiet dvelazquez-tftp-auto.path; then
	TCREADA=""
	[ -d "$TCARPETA" ] || { mkdir -p "$TCARPETA"; TCREADA=1; }
	for f in darrera_pujada darrera_importacio; do [ -e $DADES/$f ] && cp -a $DADES/$f $Q/$f; done
	echo hola > "${TCARPETA:?}/${TPUJ:?}"; mkdir -p $DADES; date +%s > $DADES/darrera_pujada
	bash "$DVELAZQUEZ/scripts/gestio/gestio" tftp rebut >/dev/null 2>&1
	comprova "TFTP rebut: una subida demasiado seguida no se aplica (se queda en la carpeta)" bash -c "test -e '$TCARPETA/$TPUJ' && test ! -e $DADES/rebut.tgz && grep -q 'demasiado seguida' $DADES/darrera_importacio"
	rm -f $DADES/darrera_pujada
	systemd-run --quiet --collect --unit=dvelazquez-tftp-importacio sleep 30
	bash "$DVELAZQUEZ/scripts/gestio/gestio" tftp rebut >/dev/null 2>&1
	comprova "TFTP rebut: con otra carga en marcha no pisa el archivo (se queda en la carpeta)" bash -c "test -e '$TCARPETA/$TPUJ' && test ! -e $DADES/rebut.tgz && grep -q 'Ya se está cargando' $DADES/darrera_importacio"
	systemctl stop dvelazquez-tftp-importacio 2>/dev/null
	rm -f "${TCARPETA:?}/${TPUJ:?}" $DADES/rebut.tgz $DADES/darrera_pujada $DADES/darrera_importacio
	for f in darrera_pujada darrera_importacio; do [ -e $Q/$f ] && cp -a $Q/$f $DADES/$f; done
	[ -n "$TCREADA" ] && rmdir "$TCARPETA" 2>/dev/null
fi
BD_Q="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
read -r QX QG <<< "$(sqlite3 "$BD_Q" "SELECT ip_xarxa, ip_gateway FROM lan WHERE if_lan='br0.1';" | tr '|' ' ')"
if [ -n "$QX" ] && ip link show br0.1 >/dev/null 2>&1; then
	QP=$(sqlite3 "$BD_Q" "SELECT inici FROM dhcp WHERE iface='br0.1';")
	[ -n "$QP" ] && comprova "TFTP: IP manual dentro del rango DHCP de la VLAN Admin rechazada" grep -q 'rango DHCP' <<< "$(cli gestio tftp guardar ip=$QP)"
	QR="${QX%.*}.241"
	sqlite3 "$BD_Q" "INSERT INTO dhcp_reserva (mac, ip, nom) VALUES ('02:00:00:00:99:41', '$QR', 'proves8q');"
	comprova "TFTP: IP manual reservada en el DHCP rechazada" grep -q 'reservada en el DHCP' <<< "$(cli gestio tftp guardar ip=$QR)"
	sqlite3 "$BD_Q" "DELETE FROM dhcp_reserva WHERE mac='02:00:00:00:99:41';"
	QPC=$(pc pc1 ip -4 -o addr show dev eth0 2>/dev/null | awk '{print $4}' | head -1); QPC=${QPC%/*}
	if [ -n "$QPC" ] && [ "${QPC%.*}" = "${QX%.*}" ]; then
		comprova "TFTP: IP manual que ya usa otro equipo (pc1) rechazada" grep -q 'ya la usa otro equipo' <<< "$(cli gestio tftp guardar ip=$QPC)"
	fi
	comprova "TFTP: los errores de la IP no cambian tftp.conf" cmp -s "$TCONF" $Q/tftp.conf
fi
if [ -x /usr/sbin/in.tftpd ] && id tftp >/dev/null 2>&1 && ip link show br0.1 >/dev/null 2>&1; then
	mkdir -p /srv/proves-aliena && echo dades > /srv/proves-aliena/altre.txt && chown -R nobody /srv/proves-aliena && chmod 750 /srv/proves-aliena
	sed -i 's#^TFTP_CARPETA=.*#TFTP_CARPETA=/srv/proves-aliena#; s#^TFTP_ACTIU=.*#TFTP_ACTIU=1#; s#^TFTP_PUJADA=.*#TFTP_PUJADA=1#' "$TCONF"
	comprova "TFTP: una carpeta que ya existe con otros archivos no se usa" grep -q 'no es del TFTP de DVelázquez' <<< "$(cli gestio tftp aplicar)"
	comprova "TFTP: ni se le cambian el dueño ni los permisos" test "$(stat -c '%U %a' /srv/proves-aliena)" = "nobody 750"
	rm -rf /srv/proves-aliena
fi
cp -a $Q/tftp.conf "$TCONF"; cli gestio tftp aplicar >/dev/null 2>&1

# Se deja todo como estaba
if [ -e "$Q/seq-aplicada" ]; then cp -a "$Q/seq-aplicada" "$SEQ_A"; else rm -f "$SEQ_A"; fi
rm -rf /etc/dvelazquez/config; [ -d "$Q/guardada" ] && cp -a "$Q/guardada" /etc/dvelazquez/config
rm -rf "${Q:?}"
######################################################################
seccio "8r. Red: escudo WAN, aislamiento entre VLANs y bloqueo automático"
######################################################################
SOCK=/run/dvelazquez-srv/ordres.sock
BD8R="$DVELAZQUEZ/scripts/bd/dvelazquez.db"
WANCONF="$DVELAZQUEZ/scripts/wan/wan.conf"; FWCONF="$DVELAZQUEZ/scripts/firewall/firewall.conf"
cp -a "$WANCONF" /tmp/proves-8r-wan.conf; cp -a "$FWCONF" /tmp/proves-8r-fw.conf
RESERVADES=$(bash -c 'source "$1"; echo $INTERFICIES_RESERVADES' _ "$DVELAZQUEZ/scripts/utils/variables.conf")
for m in wan lan enrutar; do [ "$(cli $m estat | head -1)" = ACTIVAT ] || cli $m iniciar >/dev/null 2>&1; done
cli firewall activar >/dev/null
# Puertos de las pruebas: port1 Admin (VLAN 1), port2 VLAN 2, port4 VLAN 10; port5 sin configurar
declare -A FILA8R=()
for p in port1 port2 port4 port5; do FILA8R[$p]=$(sqlite3 "$BD8R" "SELECT vlan_untag || '|' || vlans_tag || '|' || bridge FROM bridge_ports WHERE interface='$p';"); done
VLANS8R_NOVES=""
for v in 2 10; do
	grep -q "|$v|10.0.$v.0/24|" <<< "$(cli lan configurar vlan mostrar)" && continue
	cli lan configurar vlan guardar $v Proves8r$v 10.0.$v.0/24 10.0.$v.1/24 >/dev/null; VLANS8R_NOVES+=" $v"
done
cli wan escut web 0 >/dev/null
declare -A IPS8R=() GW8R=()
for n in pc1 pc2 pc4 pc5; do
	IPS8R[$n]=$(pc $n ip -4 -o addr show dev eth0 | awk '{print $4}')
	GW8R[$n]=$(pc $n ip -4 route show default | awk '{print $3; exit}')
done
cli lan configurar bridge establir port1 1 0 br0 >/dev/null
cli lan configurar bridge establir port2 2 0 br0 >/dev/null
cli lan configurar bridge establir port4 10 0 br0 >/dev/null
sqlite3 "$BD8R" "DELETE FROM bridge_ports WHERE interface='port5';"
cli lan reiniciar >/dev/null 2>&1
for d in "pc1 10.0.1.10 10.0.1.1" "pc2 10.0.2.20 10.0.2.1" "pc4 10.0.10.40 10.0.10.1"; do
	read -r n a g <<< "$d"
	pc "$n" ip -4 addr flush dev eth0; pc "$n" ip addr add "$a/24" dev eth0; pc "$n" ip route replace default via "$g"
	espera_ping "$n" "$g"
done

# Puerto sin configurar: fuera del bridge
comprova "puerto sin configurar (port5): sin VLANs ni bridge" grep -q '^port5|lan|.*|0|0|$' <<< "$(cli lan configurar bridge mostrar ports)"
comprova "puerto sin configurar (port5): no está en br0 después de lan reiniciar" bash -c "! ip link show port5 | grep -q 'master br0'"

# Escudo WAN: lista blanca de interfaces
e=$(nft list chain inet dvelazquez_wan entrada)
comprova "escudo: ya no acepta «todo lo que no es la WAN» (iifname !=)" bash -c "! grep -q 'iifname !=' <<< \"\$1\"" _ "$e"
comprova "escudo: lista blanca con lo y los bridges (br*)" bash -c "grep -q 'iifname \"lo\" accept' <<< \"\$1\" && grep -q 'iifname \"br\*\" accept' <<< \"\$1\"" _ "$e"
for r in $RESERVADES; do
	comprova "escudo: la reservada $r está en la lista blanca (nunca se filtra)" bash -c "grep -q \"iifname \\\"$r\\\" accept\" <<< \"\$1\" && nft list chain inet dvelazquez_wan pas | grep -q \"iifname \\\"$r\\\" accept\"" _ "$e"
done
# Una interfaz que no es de confianza (port5, fuera de la LAN y que no es la WAN) se trata como Internet
ip addr add 198.18.5.1/24 dev port5; ip link set port5 up
pc pc5 ip -4 addr flush dev eth0; pc pc5 ip addr add 198.18.5.5/24 dev eth0
comprova_no "escudo: por una interfaz que no es de confianza (port5) no se llega a la web" pc pc5 nc -z -w 2 198.18.5.1 443
comprova "escudo: ... pero el ping (limitado) sí" pc pc5 ping -c 1 -W 2 198.18.5.1
ip addr del 198.18.5.1/24 dev port5
# Sin WAN configurada el escudo sigue cargado (falla cerrado)
printf 'WAN_MODE=dhcp\nWAN_INT=\n' > "$WANCONF"
cli wan escut aplicar >/dev/null
comprova "escudo sin WAN configurada: sigue cargado y descarta" bash -c "nft list chain inet dvelazquez_wan entrada | grep -q 'escudo WAN: entrada no permitida' && echo 'wan escut mostrar' | nc -U $SOCK | grep -qx 'wan|'"
WAN_S=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | head -1); WAN_S=${WAN_S%/*}
comprova "escudo sin WAN configurada: desde Internet (wan0) tampoco se llega a la web" test "$(pc isp curl -sk -o /dev/null -w '%{http_code}' --max-time 3 https://$WAN_S/dvelazquez/)" = 000
# WAN_INT que no es un puerto físico (br0.1, lo, una reservada): se ignora
for x in br0.1 lo $RESERVADES; do
	printf 'WAN_MODE=dhcp\nWAN_INT=%s\n' "$x" > "$WANCONF"
	comprova "wan.conf con WAN_INT=$x: no se usa como WAN" bash -c "[ \"\$(echo 'wan configurar mostrar parametres' | nc -U $SOCK | xargs)\" = dhcp ] && echo 'wan escut mostrar' | nc -U $SOCK | grep -qx 'wan|'"
done
comprova "wan.conf con WAN_INT=br0.1: br0.1 conserva su dirección" bash -c "ip -4 addr show dev br0.1 | grep -q '10.0.1.1/24'"
cp -a /tmp/proves-8r-wan.conf "$WANCONF"; cli wan escut aplicar >/dev/null
# La WAN no puede ser un puerto de la LAN
cp -a "$WANCONF" /tmp/proves-8r-wan.ref
comprova "WAN en un puerto del bridge (port1): rechazada y wan.conf sin tocar" bash -c "echo 'wan configurar guardar dhcp port1' | nc -U $SOCK | grep -q 'es un puerto de la LAN' && cmp -s '$WANCONF' /tmp/proves-8r-wan.ref"
rm -f /tmp/proves-8r-wan.ref
comprova "WAN br0.1: rechazada" grep -q '^Error' <<< "$(cli wan configurar guardar dhcp br0.1)"

# Cambiar la WAN en marcha: la anterior se detiene (dhcpcd, IP, ruta) y la NAT y el escudo pasan a la nueva.
# La WAN nueva es port5 por DHCP: pc5 hace de servidor DHCP sin puerta de enlace ni DNS
# (así no se añade ninguna ruta por defecto que compita con la del laboratorio)
PID_DHCP8R=/run/proves-8r-dnsmasq.pid
pc pc5 dnsmasq --port=0 --no-resolv --no-hosts --bind-interfaces --interface=eth0 --dhcp-authoritative \
	--dhcp-range=198.18.5.100,198.18.5.150,255.255.255.0,10m --dhcp-option=3 --dhcp-option=6 \
	--dhcp-leasefile=/run/proves-8r.leases --pid-file="$PID_DHCP8R"
r=$(cli wan configurar guardar dhcp port5)
comprova "cambiar la WAN en marcha (wan0 → port5): se detiene la anterior y arranca la nueva" bash -c "grep -q 'se detiene con la configuración anterior' <<< \"\$1\" && grep -q '^OK WAN iniciada' <<< \"\$1\"" _ "$r"
for _ in $(seq 1 20); do ip -4 -br addr show dev port5 | grep -q 198.18.5.1 && break; sleep 0.5; done
comprova "WAN anterior: sin dhcpcd y sin dirección en wan0" bash -c "! pgrep -f '^dhcpcd(:| ).*wan0' && ! ip -4 addr show dev wan0 | grep -q inet"
comprova "WAN anterior: ninguna ruta por defecto por wan0" bash -c "! ip route show default | grep -q 'dev wan0'"
comprova "WAN nueva: port5 recibe dirección por DHCP" bash -c "ip -4 -br addr show dev port5 | grep -q 198.18.5.1"
comprova "la NAT de Enrutar pasa a port5 (ninguna regla en wan0)" bash -c "iptables -t nat -S POSTROUTING | grep -q -- '-o port5 .*dvelazquez-nat' && ! iptables -t nat -S POSTROUTING | grep -q -- '-o wan0 '"
comprova "el escudo pasa a port5 y wan0 sigue sin ser de confianza" bash -c "echo 'wan escut mostrar' | nc -U $SOCK | grep -qx 'wan|port5' && ! nft list chain inet dvelazquez_wan entrada | grep -q 'iifname \"wan0\" accept'"
# Códigos de salida: si el escudo no se puede cargar, "wan iniciar" falla y no levanta la WAN
cli wan aturar >/dev/null 2>&1
comprova "wan aturar: port5 sin dhcpcd ni dirección" bash -c "! pgrep -f '^dhcpcd(:| ).*port5' && ! ip -4 addr show dev port5 | grep -q 198.18.5.1"
FAKE=$(mktemp -d); printf '#!/bin/sh\nexit 1\n' > "$FAKE/nft"; chmod +x "$FAKE/nft"
PATH="$FAKE:$PATH" "$DVELAZQUEZ/scripts/wan/wan" iniciar >/dev/null 2>&1; rc=$?
comprova "código de salida: wan iniciar sin escudo devuelve error ($rc) y no levanta la WAN" bash -c "[ '$rc' != 0 ] && ! pgrep -f '^dhcpcd(:| ).*port5' && [ ! -e /run/dvelazquez/wan_iniciada ]"
rm -rf "$FAKE"
[ -s "$PID_DHCP8R" ] && kill "$(cat "$PID_DHCP8R")" 2>/dev/null; rm -f "$PID_DHCP8R" /run/proves-8r.leases
pc pc5 ip -4 addr flush dev eth0
"$DVELAZQUEZ/scripts/wan/wan_escut" xyz >/dev/null 2>&1; rc=$?
comprova "código de salida: wan escut con una opción desconocida devuelve error" test "$rc" != 0
cli wan configurar guardar dhcp wan0 >/dev/null
cli wan iniciar >/dev/null 2>&1
for _ in $(seq 1 20); do ip -4 -br addr show dev wan0 | grep -q 203.0.113 && break; sleep 0.5; done
comprova "la WAN vuelve a wan0 (DHCP) y la NAT con ella" bash -c "ip -4 -br addr show dev wan0 | grep -q 203.0.113 && iptables -t nat -S POSTROUTING | grep -q -- '-o wan0 .*dvelazquez-nat' && ! iptables -t nat -S POSTROUTING | grep -q -- '-o port5 '"
for _ in $(seq 1 10); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && break; sleep 1; done
"$DVELAZQUEZ/scripts/enrutar/enrutar" iniciar >/dev/null 2>&1; rc=$?
comprova "código de salida: enrutar iniciar con el enrutamiento ya activo devuelve error" test "$rc" != 0

# Aislamiento entre VLANs (firewall.conf de fábrica: activado)
cli firewall vlans aillament 1 >/dev/null
v=$(cli firewall vlans mostrar)
comprova "aislamiento: activado y cargado, VLAN Admin br0.1" bash -c "grep -qx 'aillament|1' <<< \"\$1\" && grep -qx 'carregat|1' <<< \"\$1\" && grep -qx 'admin|br0.1' <<< \"\$1\"" _ "$v"
comprova_no "aislamiento: pc4 (VLAN 10) NO llega a pc1 (Admin)" ping_pc pc4 10.0.1.10
comprova_no "aislamiento: pc4 (VLAN 10) NO llega a pc2 (VLAN 2)" ping_pc pc4 10.0.2.20
comprova_no "aislamiento: pc2 (VLAN 2) NO llega a pc4 (VLAN 10)" ping_pc pc2 10.0.10.40
comprova "aislamiento: pc1 (Admin) llega a pc2 y a pc4" bash -c "ip netns exec pc1 ping -c 2 -W 1 -i 0.3 10.0.2.20 && ip netns exec pc1 ping -c 2 -W 1 -i 0.3 10.0.10.40"
comprova "aislamiento: pc4 sigue llegando a su puerta de enlace y a Internet" bash -c "ip netns exec pc4 ping -c 2 -W 1 -i 0.3 10.0.10.1 && ip netns exec pc4 ping -c 2 -W 1 -i 0.3 203.0.113.1"
comprova "aislamiento: excepción con la VLAN Admin de origen rechazada" grep -q '^Error: la VLAN Admin' <<< "$(cli firewall vlans permetre 1 2)"
comprova "aislamiento: excepción con una VLAN que no existe rechazada" grep -q '^Error: la VLAN de destino no existe' <<< "$(cli firewall vlans permetre 10 3999)"
comprova "aislamiento: excepción VLAN 10 → VLAN 2" grep -q '^OK' <<< "$(cli firewall vlans permetre 10 2)"
comprova "excepción: guardada en firewall.conf" grep -qx 'FW_VLAN_PERMES=br0.10|br0.2' "$FWCONF"
comprova "excepción: pc4 (VLAN 10) ya llega a pc2 (VLAN 2)" ping_pc pc4 10.0.2.20
comprova_no "excepción: solo en un sentido (pc2 sigue sin llegar a pc4)" ping_pc pc2 10.0.10.40
comprova_no "excepción: pc4 sigue sin llegar a Admin" ping_pc pc4 10.0.1.10
comprova "excepción: quitarla" grep -q '^OK' <<< "$(cli firewall vlans treure 10 2)"
comprova_no "excepción quitada: pc4 vuelve a no llegar a pc2" ping_pc pc4 10.0.2.20
cli firewall vlans aillament 0 >/dev/null
comprova "aislamiento desactivado: pc4 llega a pc1 (Admin)" ping_pc pc4 10.0.1.10
cli firewall vlans aillament 1 >/dev/null
# Web: Firewall → Resumen
pag=$(web firewall/firewall.cgi)
comprova "web: tarjeta de aislamiento entre VLANs con el formulario de excepciones" bash -c "grep -q 'id=\"vlans\"' <<< \"\$1\" && grep -q 'value=\"vlans_permetre\"' <<< \"\$1\"" _ "$pag"
comprova "menú Firewall: entrada Aislamiento entre VLANs" grep -q 'firewall.cgi#vlans' <<< "$(web firewall/firewall-menu.cgi)"
r=$(web_post firewall/firewall.cgi "accio=vlans_permetre&origen=br0.10&desti=br0.2")
comprova "web: añadir una excepción (303)" bash -c "grep -q '^303 ' <<< \"\$1\" && grep -qx 'FW_VLAN_PERMES=br0.10|br0.2' '$FWCONF'" _ "$r"
curl -s -b "$(sessio "$AUTH")" -o /dev/null --data "accio=vlans_aillament&valor=0" "$WEB/firewall/firewall.cgi"
comprova "web: POST sin origen (CSRF) no desactiva el aislamiento" grep -qx 'FW_AILLAMENT=1' "$FWCONF"
r=$(web_post firewall/firewall.cgi "accio=vlans_treure&origen=br0.10&desti=br0.2")
comprova "web: quitar la excepción" bash -c "! grep -q '^FW_VLAN_PERMES=' '$FWCONF'"
T8R=$(mktemp); printf 'FW_ACTIU=1\nFW_VLAN_PERMES=br0.10|x;reboot\n' > "$T8R"
comprova "firewall.conf importado con una excepción manipulada: rechazado" bash -c "source '$DVELAZQUEZ/scripts/utils/variables.conf'; source \$DIR_SCRIPTS/utils/utils; FW_TEMP=/nonexistent; FW_TAULA='inet dvelazquez'; source \$DIR_FIREWALL/firewall_ips; ! fnc_fw_conf_valida '$T8R' >/dev/null"
rm -f "$T8R"

# Bloqueo automático: nunca la puerta de enlace ni los DNS; solo en la entrada
WAN_S=$(ip -4 -o addr show dev wan0 | awk '{print $4}' | head -1); WAN_S=${WAN_S%/*}
GW_S=$(ip -4 route show default | awk '/dev wan0/ {print $3; exit}')
cli firewall auto guardar actiu=1 limit=5 temps=600 >/dev/null
comprova "bloqueo automático: la puerta de enlace ($GW_S) está en noauto4" bash -c "nft list set inet dvelazquez noauto4 | grep -qw '$GW_S'"
comprova "bloqueo automático: solo en la entrada al router (auto4 no se aplica al reenvío)" bash -c "nft list chain inet dvelazquez entrada | grep -q '@auto4' && ! nft list chain inet dvelazquez pas | grep -q '@auto4'"
comprova "bloqueo automático: solo cuenta los SYN de TCP" bash -c "nft list chain inet dvelazquez entrada | grep 'update @flood4' | grep -q 'tcp flags'"
comprova "listas: en el reenvío, las bloqueadas se descartan antes de la confianza por destino" bash -c "c=\$(nft -a list chain inet dvelazquez pas); a=\$(grep -n 'ip saddr @bloq_e4 drop' <<< \"\$c\" | cut -d: -f1); b=\$(grep -n 'ip daddr @conf4 return' <<< \"\$c\" | cut -d: -f1); [ -n \"\$a\" ] && [ -n \"\$b\" ] && [ \"\$a\" -lt \"\$b\" ]"
pc isp ip addr add 198.51.100.69/32 dev lo 2>/dev/null
for _ in $(seq 1 15); do pc isp nc -z -w 1 -s "$GW_S" "$WAN_S" 22 >/dev/null 2>&1; pc isp nc -z -w 1 -s 198.51.100.69 "$WAN_S" 22 >/dev/null 2>&1; done
comprova "bloqueo automático: una IP de Internet que abre muchas conexiones queda bloqueada" bash -c "nft list set inet dvelazquez auto4 | grep -q 198.51.100.69"
comprova "bloqueo automático: la puerta de enlace ($GW_S) nunca se bloquea" bash -c "! nft list set inet dvelazquez auto4 | grep -qw '$GW_S'"
comprova "con el bloqueo automático la WAN sigue funcionando (pc1 llega a Internet)" ping_pc pc1 203.0.113.1
pc isp ip addr del 198.51.100.69/32 dev lo 2>/dev/null
nft delete element inet dvelazquez auto4 "{ 198.51.100.69 }" 2>/dev/null

# Enrutar aturar siempre para: aunque "enrutar estat" diga DESACTIVAT
cli enrutar aturar >/dev/null 2>&1
sysctl -qw net.ipv4.ip_forward=1
iptables -t nat -A POSTROUTING -o port5 -m comment --comment dvelazquez-nat -j MASQUERADE
comprova "enrutar estat: DESACTIVAT con una NAT antigua en otra interfaz" test "$(cli enrutar estat | head -1)" = DESACTIVAT
cli enrutar aturar >/dev/null 2>&1
comprova "enrutar aturar con estado DESACTIVAT: quita el reenvío y la NAT antigua" bash -c "[ \"\$(sysctl -n net.ipv4.ip_forward)\" = 0 ] && ! iptables -t nat -S POSTROUTING | grep -q dvelazquez-nat"
cli enrutar iniciar >/dev/null 2>&1

# Restaurar
install -m 644 /tmp/proves-8r-fw.conf "$FWCONF"; cli firewall aplicar >/dev/null
cp -a /tmp/proves-8r-wan.conf "$WANCONF"; cli wan escut aplicar >/dev/null
rm -f /tmp/proves-8r-wan.conf /tmp/proves-8r-fw.conf
for p in port1 port2 port4 port5; do
	if [ -n "${FILA8R[$p]}" ]; then
		IFS='|' read -r u t b <<< "${FILA8R[$p]}"
		sqlite3 "$BD8R" "INSERT OR REPLACE INTO bridge_ports (interface, vlan_untag, vlans_tag, bridge) VALUES ('$p', $u, '$t', '$b');"
	else
		sqlite3 "$BD8R" "DELETE FROM bridge_ports WHERE interface='$p';"
	fi
done
for v in $VLANS8R_NOVES; do cli lan configurar vlan esborrar "$v" >/dev/null; done
cli lan reiniciar >/dev/null 2>&1
for n in pc1 pc2 pc4 pc5; do
	pc $n ip -4 addr flush dev eth0
	for a in ${IPS8R[$n]}; do pc $n ip addr add "$a" dev eth0; done
	[ -n "${GW8R[$n]}" ] && pc $n ip route replace default via "${GW8R[$n]}" 2>/dev/null
done
for _ in $(seq 1 10); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && break; sleep 1; done
comprova "8r restaurado: WAN, LAN y Enrutar en marcha" bash -c "for m in wan lan enrutar; do [ \"\$(echo \"\$m estat\" | nc -U $SOCK | head -1)\" = ACTIVAT ] || exit 1; done"

######################################################################
seccio "9. Reiniciar y detener"
######################################################################
cli lan bridge configurar 0 120 >/dev/null
mac_br=$(cat /sys/class/net/br0.1/address 2>/dev/null)
comprova "LAN reiniciar" test -z "$(cli lan reiniciar | grep -i error)"
comprova "LAN reiniciar: el router conserva su MAC (br0 y br0.1 iguales, fija y local 02:...)" bash -c "m=\$(cat /sys/class/net/br0.1/address); [ \"\$m\" = '$mac_br' ] && [ \"\$m\" = \"\$(cat /sys/class/net/br0/address)\" ] && [[ \$m == 02:* ]]"
comprova "lan iniciar aplica bridge.conf (memoria 120 s)" grep -qx 'ageing|120' <<< "$(cli lan bridge estat)"
cli lan bridge configurar 0 300 >/dev/null
# El bridge recién creado tarda unos segundos en reenviar (estado forwarding)
for _ in 1 2 3 4 5; do ping_pc pc1 10.0.1.1 >/dev/null 2>&1 && break; sleep 1; done
comprova "después de reiniciar pc1 vuelve a llegar a 10.0.1.1" ping_pc pc1 10.0.1.1
cli lan bridge configurar 1 300 >/dev/null; cli lan reiniciar >/dev/null 2>&1
comprova "con STP, al iniciar la LAN los puertos pasan por listening/learning" grep -qE '^port1\|(listening|learning|blocking)$' <<< "$(cli lan bridge ports)"
cli lan bridge configurar 0 300 >/dev/null
comprova "al desactivar STP los puertos pasan a forwarding al instante" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
cli enrutar aturar >/dev/null 2>&1
comprova "enrutar aturar: DESACTIVAT" test "$(cli enrutar estat)" = DESACTIVAT
comprova "enrutar aturar quita la regla MASQUERADE" test "$(iptables -t nat -S POSTROUTING | grep -c MASQUERADE)" = 0
cli lan aturar >/dev/null 2>&1
comprova "LAN aturar: br0 borrado" bash -c "! ip link show br0"
comprova "LAN aturar detiene también el DHCP" bash -c "! systemctl is-active --quiet dvelazquez-dhcp"
comprova "página Bridge con la LAN detenida" grep -q "La LAN está detenida" <<< "$(web lan/lan_bridge.cgi)"
comprova "LAN aturar dos veces: 'Ya está desactivado'" grep -q "Ya está desactivado" <<< "$(cli lan aturar)"
cli wan aturar >/dev/null 2>&1
comprova "WAN aturar: wan0 sin dirección" bash -c "! ip -4 addr show dev wan0 | grep -q inet"
comprova "IPv6 restaurado" test "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6)" = 0

######################################################################
seccio "10. DEBUG-LOG"
######################################################################
comprova "log buidar" grep -q "Log vaciado" <<< "$(cli log buidar)"
cli lan iniciar >/dev/null 2>&1
cli lan aturar >/dev/null 2>&1
cli wan estat >/dev/null
cli lan configurar vlan guardar Mal 0 10.9.9.0/24 10.9.9.1/24 >/dev/null
log=$(cli log mostrar 5000)
comprova "registra la orden recibida (lan iniciar)" grep -q '|REQ|[0-9]*|A||lan iniciar$' <<< "$log"
comprova "registra los comandos de Linux (ip ... br0 type bridge)" grep -q '|CMD|[0-9]*|A|0|ip l a name br0 address 02:[0-9a-f:]* type bridge' <<< "$log"
comprova "registra la salida de los comandos (sqlite3)" grep -q '|OUT|[0-9]*|A||1|10.0.1.1/24|br0.1' <<< "$log"
comprova "registra el código de retorno de un comando que falla" grep -qE '\|CMD\|[0-9]+\|A\|1\|ip link show br0' <<< "$log"
comprova "marca los errores que el script silencia" grep -q '|ERR|[0-9]*|A|s|Device "br0" does not exist.' <<< "$log"
comprova "registra la respuesta enviada (error de validación)" grep -q '|RES|[0-9]*|A||Error: VID no válido' <<< "$log"
comprova "las consultas se marcan como C" grep -q '|REQ|[0-9]*|C||wan estat$' <<< "$log"
comprova "fin de cada orden con código y duración" grep -qE '\|END\|[0-9]+\|A\|[0-9]+\|[0-9]+$' <<< "$log"
comprova "mostrar acciones excluye las consultas" bash -c "! echo 'log mostrar 5000 accions' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '|C|'"
comprova "la orden log no se registra" bash -c "! echo 'log mostrar 5000' | nc -U /run/dvelazquez-srv/ordres.sock | grep -q '|REQ|.*|log '"
comprova "las respuestas no cambian con el registro" test "$(cli prompt)" = "DVELAZQUEZ_v$(sed -n 's/^VERSIO=//p' /usr/local/DVelazquez/scripts/utils/variables.conf)"
html=$(web "debug/debug-dades.cgi?n=5000&veure=accions")
comprova "terminal: un bloque por orden con el prompt" grep -q 'class="t-req"' <<< "$html"
comprova "terminal: el texto se escapa (HTML)" grep -q '&quot;br0&quot; does not exist' <<< "$html"
comprova "terminal: bloque con error marcado" grep -q 'data-error="1"' <<< "$html"
comprova "barra superior: pestaña DEBUG-LOG" grep -q "DEBUG-LOG" <<< "$(web main/index-admin.cgi)"
comprova "descarga en texto plano" grep -q "|REQ|" <<< "$(web 'debug/debug-dades.cgi?format=text&n=100&veure=tot')"
comprova "web: POST sin origen no vacía el log" bash -c "curl -s -o /dev/null -b '$(sessio "$AUTH")' --data accio=buidar '$WEB/debug/debug.cgi'; test \$(echo 'log mida' | nc -U /run/dvelazquez-srv/ordres.sock) -gt 0"
comprova "web: vaciar el log (303)" grep -q "^303" <<< "$(web_post debug/debug.cgi accio=buidar)"
comprova "después de vaciar, el log está vacío" test "$(cli log mida)" -lt 2000

######################################################################
seccio "11. Desinstalación (sin ejecutarla)"
######################################################################
FRASE="Si estoy seguro de que deseo borrarlo"
comprova "el desinstalador existe en la instalación" test -f "$DVELAZQUEZ/install/uninstall_dvz"
comprova "registro de la instalación" test -f /etc/dvelazquez/instalacio.conf
pla=$(cli desinstalar pla)
comprova "plan: detiene el router" grep -q '^router|' <<< "$pla"
comprova "plan: borra $DVELAZQUEZ" grep -qx "fitxers|$DVELAZQUEZ" <<< "$pla"
comprova "plan: borra también el servicio de arranque y la configuración guardada" grep -q "^servei|.*dvelazquez-arranque.*configuración guardada" <<< "$pla"
comprova "plan: borra /etc/dvelazquez" grep -qx "fitxers|/etc/dvelazquez" <<< "$pla"
comprova "CLI: frase incorrecta rechazada" grep -q "no es correcta" <<< "$(cli desinstalar confirmar si)"
comprova "CLI: frase sin mayúscula rechazada" grep -q "no es correcta" <<< "$(cli desinstalar confirmar si estoy seguro de que deseo borrarlo)"
comprova "CLI: sin frase rechazado" grep -q "no es correcta" <<< "$(cli desinstalar confirmar)"
pg=$(web usuaris/usuaris-desinstalar.cgi)
comprova "web: página de desinstalación para admin" grep -q 'Zona peligrosa' <<< "$pg"
comprova "web: diálogo con la frase a escribir" grep -q "class=\"frase\">$FRASE<" <<< "$pg"
comprova "web: botón OK rojo desactivado hasta escribir la frase" grep -q 'class="btn-perill" id="ok-desinstal" disabled' <<< "$pg"
comprova "web: lista lo que se borrará" grep -q "$DVELAZQUEZ" <<< "$pg"
comprova "web: menú ☰ con Desinstalar DVelázquez (admin)" grep -q "usuaris-desinstalar.cgi" <<< "$(web main/main.cgi)"
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode accio=desinstalar --data-urlencode "confirmacio=si" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: frase incorrecta → no se desinstala" grep -q "no es correcta: no se ha desinstalado nada" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" --data-urlencode accio=desinstalar --data-urlencode "confirmacio=$FRASE" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: POST sin origen rechazado (CSRF)" grep -q "origen no válido" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" -H 'Origin: https://evil.test' --data-urlencode accio=desinstalar --data-urlencode "confirmacio=$FRASE" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: POST de otro origen rechazado (CSRF)" grep -q "origen no válido" <<< "$r"
comprova "después de todo, DVelázquez sigue instalado" bash -c "test -d $DVELAZQUEZ && systemctl is-active --quiet dvelazquez_srv && ! systemctl is-active --quiet dvelazquez-desinstalacio"

# Limpieza de los clientes (y de las concesiones DHCP de las pruebas: la LAN está detenida)
rm -f /var/lib/dvelazquez/dhcp.leases /var/lib/dhcpcd/eth0*.lease*
for n in pc1 pc2 pc3 pc4 pc5; do
	pc "$n" ip -4 addr flush dev eth0 2>/dev/null
	pc "$n" ip link del eth0.10 2>/dev/null
	pc "$n" ip link del eth0.1 2>/dev/null
done

######################################################################
printf '\n\e[1mResultado: %d correctas, %d errores\e[0m\n' "$PASS" "$FAIL"
for f in "${FALLADES[@]}"; do printf '  - %s\n' "$f"; done
[ "$FAIL" -eq 0 ]
