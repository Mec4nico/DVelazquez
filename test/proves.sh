#!/bin/bash

# Proves de punta a punta de JSBach sobre el laboratori (lab_wsl.sh).
# Requereix JSBach instal·lat (install_jsb), el laboratori creat i
# l'usuari web admin amb contrasenya admin.
#
# Ús: sudo ./proves.sh

JSBACH="${JSBACH:-/usr/local/JSBach}"
WEB="https://127.0.0.1/jsbach"
AUTH="admin:admin"
ORIGIN="Origin: https://127.0.0.1"
TLS_CERT="/etc/jsbach/tls/jsbach.crt"

# El certificat és autofirmat: curl el verifica contra el propi certificat
curl() { command curl --cacert "$TLS_CERT" "$@"; }
export -f curl
export TLS_CERT

PASS=0
FAIL=0
FALLADES=()

ok() { PASS=$((PASS + 1)); printf '  \e[32m✔\e[0m %s\n' "$1"; }
ko() { FAIL=$((FAIL + 1)); FALLADES+=("$1"); printf '  \e[31m✘ %s\e[0m\n' "$1"; [ -n "$2" ] && printf '      %s\n' "$2"; }
seccio() { printf '\n\e[1m== %s ==\e[0m\n' "$1"; }

# comprova "descripció" ordre...   (èxit si l'ordre retorna 0)
comprova() {
	local desc="$1"; shift
	if "$@" >/dev/null 2>&1; then ok "$desc"; else ko "$desc" "ordre: $*"; fi
}
# comprova_no "descripció" ordre... (èxit si l'ordre FALLA)
comprova_no() {
	local desc="$1"; shift
	if "$@" >/dev/null 2>&1; then ko "$desc" "s'esperava que fallés: $*"; else ok "$desc"; fi
}

cli() { echo "$*" | nc 127.0.0.1 1234; }

# Login amb el formulari (mod_auth_form): deixa la galeta de sessió en un fitxer
# sessio usuari:contrasenya [base]  -> escriu el camí del fitxer de galetes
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
# Demana IP per DHCP des d'un PC del laboratori (dhcpcd sense scripts: no toca
# el resolv.conf de la màquina). Escriu l'adreça obtinguda (buida si cap)
dhcp_pc() {
	rm -f /var/lib/dhcpcd/"$2"*.lease*
	pc "$1" ip -4 addr flush dev "$2"
	timeout 25 ip netns exec "$1" dhcpcd -1 -4 -t 12 -c /bin/true -L "$2" >/dev/null 2>&1
	pc "$1" ip -4 -br addr show dev "$2" | awk '{print $3}'
}

# Estat port per a una VLAN segons el servei: U / T / N
estat_port() {
	local fila untag tags
	fila=$(cli lan configurar bridge mostrar ports | grep "^$1|")
	IFS='|' read -r _ _ _ _ untag tags <<< "$fila"
	if [ "$untag" = "$2" ]; then echo U
	elif [[ ",$tags," == *",$2,"* ]]; then echo T
	else echo N; fi
}

if [[ "$EUID" -ne 0 ]]; then
	echo "Aquest script s'ha d'executar com a root" >&2
	exit 1
fi

# Les proves canvien la configuració (VLANs, ports, WAN): només al laboratori
if ! ip netns list | grep -qw pc1 || ! ip link show port1 >/dev/null 2>&1; then
	echo "No s'ha trobat el laboratori (test/lab_wsl.sh crear)." >&2
	echo "Aquestes proves MODIFIQUEN la configuració: no les executis en un router en ús." >&2
	exit 1
fi

# Estat inicial net
cli enrutar aturar >/dev/null 2>&1
cli lan aturar >/dev/null 2>&1
cli wan aturar >/dev/null 2>&1

######################################################################
seccio "1. Servei i instal·lació"
######################################################################
comprova "servei jsbach_srv actiu" systemctl is-active --quiet jsbach_srv
comprova "el servei respon (prompt)" grep -q JSBACH <<< "$(cli prompt)"
comprova "Apache actiu" systemctl is-active --quiet apache2
comprova "fitxer d'usuaris amb permisos 640 www-data" test "$(stat -c '%a %U' "$JSBACH/auth/jsbach.htpasswd")" = "640 www-data"
comprova "CGIs executables" test -x "$JSBACH/cgi-bin/lan/lan_modificar_vlan.cgi"

######################################################################
seccio "2. Ports físics"
######################################################################
# Al laboratori la WAN és wan0 (al PC real es tria des de la web)
cli wan configurar guardar dhcp wan0 >/dev/null
ports=$(cli lan configurar bridge mostrar ports)
comprova "es detecten 6 ports" test "$(grep -c '|' <<< "$ports")" -eq 6
comprova "wan0 té el rol WAN" grep -q "^wan0|wan|" <<< "$ports"
comprova "port1..port5 tenen el rol LAN" test "$(grep -c '^port[1-5]|lan|' <<< "$ports")" -eq 5
comprova "la llista de WAN només ofereix ports físics" test "$(cli wan configurar mostrar interfaces | tr '\n' ' ')" = "wan0 port1 port2 port3 port4 port5 "
comprova "eth0 de WSL no apareix com a port" bash -c "! grep -q '^eth0|' <<< \"$ports\""

######################################################################
seccio "2b. HTTPS"
######################################################################
comprova "certificat amb localhost i 127.0.0.1" bash -c "openssl x509 -in $TLS_CERT -noout -ext subjectAltName | grep -q 'DNS:localhost' && openssl x509 -in $TLS_CERT -noout -ext subjectAltName | grep -q 'IP Address:127.0.0.1'"
comprova "clau privada només llegible per root (600)" test "$(stat -c '%a %U' /etc/jsbach/tls/jsbach.key)" = "600 root"
comprova "HTTPS amb el certificat verificat: 200" test "$(web_codi main/main.cgi)" = 200
comprova "https://localhost verifica el nom del certificat" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH https://localhost/jsbach)" https://localhost/jsbach/main/main.cgi)" = 200
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1/)
comprova "http://IP/ (arrel) porta a HTTPS" test "$r" = "301 https://127.0.0.1/"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' https://localhost/)
comprova "https://localhost/ porta a la web (no a la pàgina d'Apache)" test "$r" = "302 https://localhost/jsbach/main/main.cgi"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' https://localhost/index.html)
comprova "qualsevol altra ruta també porta a la web" test "$r" = "302 https://localhost/jsbach/main/main.cgi"
r=$(curl -s -L -o /dev/null -w '%{http_code} %{url_effective}' http://localhost)
comprova "http://localhost acaba al login per HTTPS" test "$r" = "200 https://localhost/jsbach/login/login.cgi"
IP_EXT=$(hostname -I | awk '{print $1}')
r=$(command curl -sk -L -o /dev/null -w '%{http_code} %{url_effective}' "http://$IP_EXT")
comprova "per la IP del PC ($IP_EXT) també s'arriba al login" test "$r" = "200 https://$IP_EXT/jsbach/login/login.cgi"
comprova "el lloc per defecte d'Apache està desactivat" test ! -e /etc/apache2/sites-enabled/000-default.conf
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1/jsbach/main/main.cgi)
comprova "HTTP redirigeix a HTTPS (301)" test "$r" = "301 https://127.0.0.1/jsbach/main/main.cgi"
r=$(command curl -s -o /dev/null -w '%{http_code} %{redirect_url}' 'http://localhost/jsbach/lan/lan.cgi?comand=estat')
comprova "la redirecció conserva el host i la consulta" test "$r" = "301 https://localhost/jsbach/lan/lan.cgi?comand=estat"
comprova "per HTTP no es demana la contrasenya (no hi ha 401)" bash -c "! command curl -s -D - -o /dev/null http://127.0.0.1/jsbach/main/main.cgi | grep -qi 'WWW-Authenticate'"
comprova "TLS 1.3 acceptat" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_3 </dev/null 2>&1 | grep -q 'TLSv1.3'"
comprova "TLS 1.2 acceptat" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_2 </dev/null 2>&1 | grep -q 'TLSv1.2'"
comprova "TLS 1.1 rebutjat pel servidor" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1_1 -cipher 'DEFAULT:@SECLEVEL=0' </dev/null 2>&1 | grep -q 'alert protocol version'"
comprova "TLS 1.0 rebutjat pel servidor" bash -c "openssl s_client -connect 127.0.0.1:443 -tls1 -cipher 'DEFAULT:@SECLEVEL=0' </dev/null 2>&1 | grep -q 'alert protocol version'"
cap=$(curl -s -D - -o /dev/null -b "$(sessio $AUTH)" "$WEB/main/main.cgi")
comprova "capçalera X-Content-Type-Options" grep -qi '^X-Content-Type-Options: nosniff' <<< "$cap"
comprova "capçalera X-Frame-Options" grep -qi '^X-Frame-Options: SAMEORIGIN' <<< "$cap"

######################################################################
seccio "3. Autenticació web"
######################################################################
LOGIN="https://127.0.0.1/jsbach/login/login.cgi"
comprova "sense sessió: redirigeix al login" test "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' $WEB/main/main.cgi)" = "302 $LOGIN"
comprova "la pàgina de login s'obre sense sessió" grep -q 'name="httpd_password"' <<< "$(curl -s $LOGIN)"
comprova "el login té l'estil de la web" grep -q 'class="card login-card"' <<< "$(curl -s $LOGIN)"
comprova "el navegador no mostra la finestra d'autenticació" bash -c "! curl -s -D - -o /dev/null $WEB/main/main.cgi | grep -qi 'WWW-Authenticate'"
r=$(curl -s -D - -o /dev/null --data 'httpd_username=admin&httpd_password=admin' $WEB/entrar)
comprova "login correcte: galeta HttpOnly, Secure i SameSite" grep -qiE '^Set-Cookie: jsbach_sessio=.*HttpOnly.*Secure.*SameSite=Strict' <<< "$r"
comprova "login correcte: entra a la web" grep -qi '^Location: /jsbach/main/main.cgi' <<< "$r"
valor=$(sed -n 's/^Set-Cookie: jsbach_sessio=\([^;]*\).*/\1/Ip' <<< "$r")
comprova "la galeta va xifrada (no conté usuari ni contrasenya)" bash -c "[ \${#1} -gt 40 ] && ! grep -qi 'admin\|httpd' <<< \"\$1\"" _ "$valor"
comprova "admin:admin entra: 200" test "$(web_codi main/main.cgi)" = 200
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --data 'httpd_username=admin&httpd_password=dolenta' $WEB/entrar)
comprova "contrasenya dolenta: torna al login amb error" test "$r" = "302 $LOGIN?error=1"
comprova "contrasenya dolenta: sense sessió" test "$(web_codi main/main.cgi admin:dolenta)" = 302
comprova "el login avisa de l'error" grep -q 'msg-error' <<< "$(curl -s "$LOGIN?error=1")"
j=$(sessio $AUTH)
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$j" -c "$j" $WEB/sortir)
comprova "tancar sessió torna al login" grep -qxE "30[27] $LOGIN\?sortit=1" <<< "$r"
comprova "després de tancar la sessió ja no s'entra" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$j" $WEB/main/main.cgi)" = 302
comprova "el menú té l'opció Tancar sessió" grep -q '/jsbach/sortir' <<< "$(web main/main.cgi)"
comprova "fitxers estàtics (jsbach.js): 200" test "$(web_codi utils/jsbach.js)" = 200
r=$(web_post usuaris/usuaris-gestio.cgi "accio=crear&usuari=prova&nova=Prova1234&repeteix=Prova1234")
comprova "admin crea l'usuari prova" grep -q "^200" <<< "$r"
comprova "prova entra a la web" test "$(web_codi main/main.cgi prova:Prova1234)" = 200
comprova "prova NO pot obrir la gestió d'usuaris" test "$(web_codi usuaris/usuaris-gestio.cgi prova:Prova1234)" != 200
comprova "prova NO pot obrir la desinstal·lació" test "$(web_codi usuaris/usuaris-desinstalar.cgi prova:Prova1234)" != 200
comprova "prova NO pot desinstal·lar (POST)" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio prova:Prova1234)" -H "$ORIGIN" --data-urlencode 'accio=desinstalar' --data-urlencode "confirmacio=Si estoy seguro de que deseo borrarlo" $WEB/usuaris/usuaris-desinstalar.cgi)" != 200
comprova "el menú de prova no té Desinstal·lar" bash -c "! grep -q usuaris-desinstalar <<< \"\$1\"" _ "$(curl -s -b "$(sessio prova:Prova1234)" $WEB/main/main.cgi)"
comprova "petició d'un altre origen rebutjada (CSRF)" grep -q "origen no vàlid" <<< "$(curl -s -b "$(sessio $AUTH)" -H 'Origin: https://evil.test' --data 'accio=esborrar&usuari=prova' $WEB/usuaris/usuaris-gestio.cgi)"
jp=$(sessio prova:Prova1234)
web_post usuaris/usuaris-gestio.cgi "accio=esborrar&usuari=prova" >/dev/null
comprova "admin esborra l'usuari prova: ja no pot entrar" test "$(web_codi main/main.cgi prova:Prova1234)" = 302
comprova "la sessió oberta de prova també queda tancada" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$jp" $WEB/main/main.cgi)" = 302

######################################################################
seccio "4. Validació (CLI port 1234)"
######################################################################
comprova "VID 4095 rebutjat" grep -q "VID no vàlid" <<< "$(cli lan configurar vlan guardar 4095 X 10.9.0.0/24 10.9.0.1/24)"
comprova "VID 0 rebutjat" grep -q "VID no vàlid" <<< "$(cli lan configurar vlan guardar 0 X 10.9.0.0/24 10.9.0.1/24)"
comprova "CIDR /33 rebutjat" grep -q "no vàlida" <<< "$(cli lan configurar vlan guardar 9 X 10.9.0.0/33 10.9.0.1/24)"
comprova "IP 256.x rebutjada" grep -q "no vàlida" <<< "$(cli lan configurar vlan guardar 9 X 256.9.0.0/24 10.9.0.1/24)"
comprova "injecció SQL al VID rebutjada" grep -q "VID no vàlid" <<< "$(cli "lan configurar vlan esborrar 1');DROP")"
comprova "nom amb cometa rebutjat" grep -q "nom no vàlid" <<< "$(cli "lan configurar vlan guardar 9 a'b 10.9.0.0/24 10.9.0.1/24")"
comprova "llista de tags 10,5000 rebutjada" grep -q "no vàlides" <<< "$(cli lan configurar bridge establir port1 0 10,5000)"
comprova "no es pot posar la WAN al bridge" grep -q "no és un port LAN" <<< "$(cli lan configurar bridge establir wan0 1 0)"
comprova "estat de port no vàlid rebutjat" grep -q "estat no vàlid" <<< "$(cli lan configurar vlan ports 1 port1:X)"
comprova "WAN manual: CIDR no vàlid rebutjat" grep -q "no vàlida" <<< "$(cli wan configurar guardar manual wan0 1.2.3.4 1.2.3.1 8.8.8.8)"

######################################################################
seccio "5. VLANs i ports des de la web"
######################################################################
# Neteja de proves anteriors
cli lan configurar vlan esborrar 10 >/dev/null
for p in port1 port2 port3 port4 port5; do cli lan configurar bridge establir "$p" 0 0 >/dev/null; done

# Crear VLAN 10 amb port4 untagged i port3 tagged (selector gràfic: camps p_<port>)
r=$(web_post lan/lan_nova_vlan.cgi "accio=desar&nom=Convidats&vid=10&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24&p_port1=N&p_port2=N&p_port3=T&p_port4=U&p_port5=N")
comprova "crear VLAN 10 redirigeix a la llista (303)" grep -q "^303 .*ok=creada" <<< "$r"
comprova "VLAN 10 desada" grep -q "^Convidats|10|10.0.10.0/24|10.0.10.1/24$" <<< "$(cli lan configurar vlan mostrar)"
comprova "port4 untagged a la VLAN 10" test "$(estat_port port4 10)" = U
comprova "port3 tagged a la VLAN 10" test "$(estat_port port3 10)" = T

# Errors de formulari
r=$(web_post_html lan/lan_nova_vlan.cgi "accio=desar&nom=Dup&vid=10&ip_xarxa=10.0.11.0%2F24&ip_gateway=10.0.11.1%2F24")
comprova "VID duplicat: missatge d'error" grep -q "Ja existeix una VLAN amb el VID 10" <<< "$r"
r=$(web_post_html lan/lan_nova_vlan.cgi "accio=desar&nom=Dup&vid=11&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24")
comprova "xarxa duplicada: missatge d'error" grep -q "ja estan en ús" <<< "$r"
comprova "xarxa duplicada: la VLAN 11 no es crea" bash -c "! echo 'lan configurar vlan mostrar' | nc 127.0.0.1 1234 | grep -q '|11|'"
r=$(web_post_html lan/lan_modificar_vlan.cgi "accio=desar&vid=10&nom=Convidats&ip_xarxa=10.0.1.0%2F24&ip_gateway=10.0.10.1%2F24")
comprova "modificar amb xarxa d'una altra VLAN: error" grep -q "ja les fa servir una altra VLAN" <<< "$r"

# Modificar VLAN 1 (Admin) i 2 (DMZ): port1 untagged a la 1, port2 i port5 untagged a la 2, port3 trunk
r=$(web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=1&nom=Admin&ip_xarxa=10.0.1.0%2F24&ip_gateway=10.0.1.1%2F24&p_port1=U&p_port2=N&p_port3=T&p_port4=N&p_port5=N")
comprova "modificar VLAN 1 (303)" grep -q "^303 .*ok=modificada" <<< "$r"
r=$(web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=2&nom=DMZ&ip_xarxa=10.0.2.0%2F24&ip_gateway=10.0.2.1%2F24&p_port1=N&p_port2=U&p_port3=T&p_port4=N&p_port5=U")
comprova "modificar VLAN 2 (303)" grep -q "^303" <<< "$r"
comprova "port1 = U a VLAN 1" test "$(estat_port port1 1)" = U
comprova "port2 = U a VLAN 2" test "$(estat_port port2 2)" = U
comprova "port3 = trunk tagged 1,2,10" grep -q "^port3|lan|.*|0|1,2,10$" <<< "$(cli lan configurar bridge mostrar ports)"

# Untagged en una altra VLAN substitueix la nativa anterior
web_post lan/lan_modificar_vlan.cgi "accio=desar&vid=10&nom=Convidats&ip_xarxa=10.0.10.0%2F24&ip_gateway=10.0.10.1%2F24&p_port3=T&p_port4=U&p_port5=U&p_port1=N&p_port2=N" >/dev/null
comprova "port5 passa a nativa VLAN 10 (abans 2)" test "$(estat_port port5 10)/$(estat_port port5 2)" = "U/N"

# Editor de port: port5 -> nativa 2, tagged 10
r=$(web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=N&v_2=U&v_10=T")
comprova "editor de port desa (303)" grep -q "^303 .*ok=port" <<< "$r"
comprova "port5: nativa 2, tagged 10" grep -q "^port5|lan|.*|2|10$" <<< "$(cli lan configurar bridge mostrar ports)"
r=$(web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=U&v_2=U&v_10=N")
comprova "dues untagged: només la primera és nativa" grep -q "^port5|lan|.*|1|2$" <<< "$(cli lan configurar bridge mostrar ports)"
web_post lan/lan_modificar_bridge.cgi "interface=port5&v_1=N&v_2=U&v_10=T" >/dev/null
comprova "editor de port: la WAN no es pot editar" grep -q "no és un port LAN" <<< "$(web 'lan/lan_modificar_bridge.cgi?interface=wan0')"

# Esborrar una VLAN la treu dels ports
cli lan configurar vlan guardar 30 Temp 10.0.30.0/24 10.0.30.1/24 >/dev/null
cli lan configurar vlan ports 30 port4:T port5:T >/dev/null
r=$(web_post lan/lan_configurar_vlan.cgi "accio=esborrar&vid=30")
comprova "esborrar VLAN 30 des de la web (303)" grep -q "^303 .*ok=esborrada" <<< "$r"
comprova "VLAN 30 eliminada dels ports" bash -c "! echo 'lan configurar bridge mostrar ports' | nc 127.0.0.1 1234 | grep -q '30'"
comprova "les VLANs 1 i 2 no es poden esborrar" grep -q "protegides" <<< "$(web_post_html lan/lan_configurar_vlan.cgi 'accio=esborrar&vid=1')"

# Pàgines
html=$(web lan/lan_modificar_vlan.cgi?vid=10)
comprova "editor VLAN: frontal amb 6 ports" test "$(grep -c 'class="port ' <<< "$html")" -eq 6
comprova "editor VLAN: WAN marcada i no editable" grep -q 'div class="port is-W' <<< "$html"
comprova "editor VLAN: port4 marcat Untagged" grep -q 'class="port is-U amb-nota" data-iface="port4"' <<< "$html"
comprova "editor VLAN: port3 marcat Tagged" grep -q 'class="port is-T amb-nota" data-iface="port3"' <<< "$html"
comprova "editor VLAN: camps ocults per port" test "$(grep -c 'name="p_port' <<< "$html")" -eq 5
html=$(web lan/lan_modificar_bridge.cgi?interface=port3)
n_vlans=$(cli lan configurar vlan mostrar | grep -c '|')
comprova "editor de port: control U/T/— per a cada VLAN ($n_vlans)" test "$(grep -c 'name="v_' <<< "$html")" -eq $((n_vlans * 3))
for pg in main/main.cgi main/index-admin.cgi main/estat.cgi main/blanc.cgi wan/wan.cgi wan/wan-menu.cgi wan/wan-configurar.cgi \
	enrutar/enrutar.cgi enrutar/enrutar-menu.cgi lan/lan.cgi lan/lan-menu.cgi lan/lan_configurar_vlan.cgi lan/lan_nova_vlan.cgi \
	lan/lan_configurar_bridge.cgi lan/lan_bridge.cgi lan/lan_dhcp.cgi usuaris/usuaris-desinstalar.cgi debug/debug.cgi debug/debug-menu.cgi usuaris/usuaris-menu.cgi usuaris/usuaris-contrasenya.cgi usuaris/usuaris-gestio.cgi; do
	codi=$(web_codi "$pg")
	[ "$codi" = 200 ] && ok "pàgina $pg (200)" || ko "pàgina $pg ($codi)"
done
comprova "cap error de CGI al log d'Apache" bash -c "! grep -E 'AH01215|syntax error|command not found' /var/log/apache2/error_jsbach.log 2>/dev/null | grep -q ."

######################################################################
seccio "6. WAN (DHCP del laboratori)"
######################################################################
r=$(web_post_html wan/wan-configurar.cgi "int=wan0&mode=dhcp")
comprova "desar WAN dhcp a wan0 des de la web" grep -q "Configuració desada" <<< "$r"
# Primer s'atura: si el laboratori s'ha recreat amb la WAN activa queda un dhcpcd antic
cli wan aturar >/dev/null 2>&1
cli wan iniciar >/dev/null 2>&1
for i in $(seq 1 20); do ip -4 -br addr show dev wan0 | grep -q 203.0.113 && break; sleep 0.5; done
comprova "wan0 rep adreça per DHCP (203.0.113.x)" grep -q "203.0.113.1[0-5][0-9]" <<< "$(ip -4 -br addr show dev wan0)"
# L'estat comprova també la passarel·la i el DNS: just després del DHCP pot trigar un moment
for i in $(seq 1 10); do [ "$(cli wan estat | head -1)" = ACTIVAT ] && break; sleep 1; done
comprova "estat WAN: ACTIVAT" test "$(cli wan estat | head -1)" = ACTIVAT
comprova "la web mostra la WAN activa" grep -q "badge-ok" <<< "$(web wan/wan.cgi?comand=estat)"
comprova "IPv6 desactivat a wan0" test "$(cat /proc/sys/net/ipv6/conf/wan0/disable_ipv6)" = 1
comprova "IPv6 actiu al loopback (web local per ::1)" test "$(cat /proc/sys/net/ipv6/conf/lo/disable_ipv6)" = 0
comprova "la web respon per localhost amb la WAN activa" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH https://localhost/jsbach)" 'https://localhost/jsbach/main/main.cgi')" = 200
# Si Apache escolta en IPv6 (arrencat abans de la WAN), ::1 ha de donar JSBach i no el lloc per defecte
if ss -ltn | grep -qE '\[::(1)?\]:443 '; then
	comprova "per [::1] respon JSBach (no el 404 del lloc per defecte)" test "$(curl -s -o /dev/null -w '%{http_code}' -b "$(sessio $AUTH 'https://[::1]/jsbach')" 'https://[::1]/jsbach/main/main.cgi')" = 200
fi

######################################################################
seccio "7. LAN: bridge, VLANs i trànsit real"
######################################################################
comprova "LAN iniciar" test -z "$(cli lan iniciar | grep -i error)"
comprova "estat LAN: ACTIVAT" test "$(cli lan estat | head -1)" = ACTIVAT
comprova "iniciar dos cops: 'Ja esta actiu'" grep -q "Ja esta actiu" <<< "$(cli lan iniciar)"
comprova "wan0 no és al bridge" bash -c "! ip link show wan0 | grep -q 'master br0'"
comprova "port1: VLAN 1 PVID untagged" bridge vlan show dev port1 | grep -qE "^\S*\s+1 PVID Egress Untagged|\s1 PVID Egress Untagged"
comprova "port3: VLANs 1, 2 i 10 tagged sense PVID" test "$(bridge vlan show dev port3 | grep -cE '\s(1|2|10)\s*$')" -eq 3

# Clients
pc pc1 ip addr add 10.0.1.10/24 dev eth0; pc pc1 ip route add default via 10.0.1.1
pc pc2 ip addr add 10.0.2.20/24 dev eth0; pc pc2 ip route add default via 10.0.2.1
pc pc4 ip addr add 10.0.10.40/24 dev eth0; pc pc4 ip route add default via 10.0.10.1
pc pc5 ip addr add 10.0.1.50/24 dev eth0                       # IP de la VLAN 1 en un port de la VLAN 2
pc pc3 ip link add link eth0 name eth0.10 type vlan id 10      # trunk: VLAN 10 etiquetada
pc pc3 ip link set eth0.10 up; pc pc3 ip addr add 10.0.10.30/24 dev eth0.10
pc pc3 ip link add link eth0 name eth0.1 type vlan id 1
pc pc3 ip link set eth0.1 up; pc pc3 ip addr add 10.0.1.30/24 dev eth0.1

comprova "pc1 (untagged VLAN 1) arriba a la porta d'enllaç 10.0.1.1" ping_pc pc1 10.0.1.1
comprova "pc2 (untagged VLAN 2) arriba a 10.0.2.1" ping_pc pc2 10.0.2.1
comprova "pc4 (untagged VLAN 10) arriba a 10.0.10.1" ping_pc pc4 10.0.10.1
comprova "pc3 (trunk, tagged 10) arriba a 10.0.10.1" ping_pc pc3 10.0.10.1
comprova "pc3 (trunk, tagged 1) arriba a 10.0.1.1" ping_pc pc3 10.0.1.1
comprova "pc4 untagged ↔ pc3 tagged a la mateixa VLAN 10 (nivell 2)" ping_pc pc4 10.0.10.30
comprova "pc1 ↔ pc3 a la VLAN 1 (nivell 2)" ping_pc pc1 10.0.1.30
comprova_no "aïllament: pc5 (port de la VLAN 2) NO arriba a 10.0.1.1" ping_pc pc5 10.0.1.1
comprova_no "aïllament: pc5 NO veu pc1 encara que tingui IP de la VLAN 1" ping_pc pc5 10.0.1.10

######################################################################
seccio "7b. Bridge (LAN → Bridge)"
######################################################################
br=$(cli lan bridge estat)
comprova "bridge estat: actiu amb vlan_filtering" bash -c "grep -qx 'actiu|1' <<< \"$br\" && grep -qx 'vlan_filtering|1' <<< \"$br\""
comprova "bridge estat: STP i memòria MAC de bridge.conf (0 / 300 s)" bash -c "grep -qx 'stp|0' <<< \"$br\" && grep -qx 'ageing|300' <<< \"$br\""
comprova "bridge ports: port1 en forwarding" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
comprova "bridge ports: wan0 no hi és" bash -c "! grep -q '^wan0|' <<< \"$(cli lan bridge ports)\""
comprova "bridge interficies: br0.1 amb 10.0.1.1/24" grep -q '^br0.1|1|10.0.1.1/24|' <<< "$(cli lan bridge interficies)"
mac_pc1=$(pc pc1 cat /sys/class/net/eth0/address)
mac_pc3=$(pc pc3 cat /sys/class/net/eth0/address)
fdb=$(cli lan bridge fdb)
comprova "taula MAC: pc1 a port1, VLAN 1, amb IP 10.0.1.10" grep -qx "$mac_pc1|port1|1|10.0.1.10" <<< "$fdb"
comprova "taula MAC: pc3 (trunk) apareix a port3 a la VLAN 10" grep -q "^$mac_pc3|port3|10|" <<< "$fdb"
comprova "configurar: STP 2 rebutjat" grep -qi error <<< "$(cli lan bridge configurar 2 300)"
comprova "configurar: memòria 5 s rebutjada" grep -qi error <<< "$(cli lan bridge configurar 0 5)"
comprova "configurar: memòria 'abc' rebutjada" grep -qi error <<< "$(cli lan bridge configurar 0 abc)"
comprova "configurar: injecció rebutjada" grep -qi error <<< "$(cli 'lan bridge configurar 0;id 300')"
comprova "bridge.conf intacte després dels errors" grep -qx 'BRIDGE_AGEING=300' /usr/local/JSBach/scripts/lan/bridge.conf
html=$(web lan/lan_bridge.cgi)
comprova "pàgina Bridge: esquema amb br0 actiu" grep -q 'class="topo-bus"' <<< "$html"
comprova "pàgina Bridge: una interfície per VLAN" test "$(grep -cE 'class="topo-if( is-off)?"' <<< "$html")" -eq "$(cli lan configurar vlan mostrar | grep -c '|')"
comprova "pàgina Bridge: port1 Forwarding" grep -q 'class="port is-F' <<< "$html"
comprova "pàgina Bridge: MAC de pc1 a la taula" grep -q "$mac_pc1" <<< "$html"
comprova "menú LAN: entrada Bridge" grep -q 'lan_bridge.cgi' <<< "$(web lan/lan-menu.cgi)"
r=$(web_post lan/lan_bridge.cgi "accio=desar&stp=1&ageing=120")
comprova "web: desar STP activat i 120 s (303)" grep -q "^303 .*ok=desat" <<< "$r"
br=$(cli lan bridge estat)
comprova "aplicat en viu: STP actiu i memòria 120 s" bash -c "grep -qx 'stp|1' <<< \"$br\" && grep -qx 'ageing|120' <<< \"$br\""
comprova "web: memòria 5 s rebutjada" grep -q "msg-error" <<< "$(web_post_html lan/lan_bridge.cgi 'accio=desar&stp=0&ageing=5')"
comprova "web: POST sense origen rebutjat" grep -q "origen no vàlid" <<< "$(curl -s -b "$(sessio "$AUTH")" --data 'accio=buidar' "$WEB/lan/lan_bridge.cgi")"
web_post lan/lan_bridge.cgi "accio=desar&stp=0&ageing=300" >/dev/null
comprova "STP desactivat: port1 torna a forwarding" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
comprova "després de l'STP pc1 torna a arribar a 10.0.1.1" ping_pc pc1 10.0.1.1
r=$(web_post lan/lan_bridge.cgi "accio=buidar")
comprova "web: buidar taula MAC (303)" grep -q "^303 .*ok=buidat" <<< "$r"
comprova "taula MAC buidada: pc1 ja no hi és" bash -c "! grep -q '$mac_pc1' <<< \"$(cli lan bridge fdb)\""

######################################################################
seccio "8. Enrutament i NAT"
######################################################################
comprova_no "sense enrutar: pc1 NO arriba a Internet (203.0.113.1)" ping_pc pc1 203.0.113.1
cli enrutar iniciar >/dev/null 2>&1
comprova "estat enrutar: ACTIVAT" test "$(cli enrutar estat)" = ACTIVAT
comprova "pc1 (VLAN 1) arriba a Internet amb NAT" ping_pc pc1 203.0.113.1
comprova "pc4 (VLAN 10) arriba a Internet amb NAT" ping_pc pc4 203.0.113.1
comprova "pc1 → pc2 entre VLANs (enrutat)" ping_pc pc1 10.0.2.20
comprova "regla MASQUERADE a wan0" iptables -t nat -C POSTROUTING -o wan0 -m comment --comment jsbach-nat -j MASQUERADE
comprova "el NAT tradueix l'origen a la IP de la WAN" bash -c "grep -q 'src=10.0.1.10 dst=203.0.113.1 .*dst=203.0.113.1[0-9][0-9]' /proc/net/nf_conntrack"
comprova "enrutar estat detall: nat|1" grep -qx 'nat|1' <<< "$(cli enrutar estat detall)"
comprova "la pàgina Enrutar mostra MASQUERADE actiu" grep -q 'MASQUERADE</span><span class="badge badge-ok"' <<< "$(web enrutar/enrutar.cgi)"
comprova "enrutar iniciar dos cops: 'Ja esta actiu'" grep -q "Ja esta actiu" <<< "$(cli enrutar iniciar)"
comprova "una sola regla MASQUERADE" test "$(iptables -t nat -S POSTROUTING | grep -c MASQUERADE)" = 1
comprova "el tauler mostra els 3 mòduls actius" test "$(web main/estat.cgi | grep -c 'badge-ok')" -ge 3

######################################################################
seccio "8b. Servidor DHCP (LAN → DHCP)"
######################################################################
# pc5 és al port5: VLAN 2 (DMZ) untagged i VLAN 10 tagged
pc pc5 ip -4 addr flush dev eth0
# Es parteix de cap DHCP configurat
sqlite3 "$JSBACH/scripts/bd/jsbach.db" "DELETE FROM dhcp; DELETE FROM dhcp_reserva;"
cli lan dhcp aplicar >/dev/null
pg=$(web lan/lan_dhcp.cgi)
comprova "pàgina DHCP: una targeta per VLAN (1, 2, 10)" bash -c "grep -q 'id=\"vlan-1\"' <<< \"\$1\" && grep -q 'id=\"vlan-2\"' <<< \"\$1\" && grep -q 'id=\"vlan-10\"' <<< \"\$1\"" _ "$pg"
comprova "pàgina DHCP: diu quins ports reben IP (VLAN 2: ports 3 i 6 del frontal)" grep -q 'Reben IP els ports <b>3, 6</b> (untagged)' <<< "$pg"
comprova "menú LAN amb l'entrada DHCP" grep -q 'lan_dhcp.cgi' <<< "$(web lan/lan-menu.cgi)"
comprova "rang per defecte .100 - .200" grep -qx '2|0|10.0.2.100|10.0.2.200|12|1.1.1.1,8.8.8.8' <<< "$(cli lan dhcp mostrar)"
comprova "sense cap VLAN activada no hi ha servidor" bash -c "! systemctl is-active --quiet jsbach-dhcp"
comprova "rang fora de la xarxa rebutjat" grep -q "dins de la xarxa" <<< "$(cli lan dhcp guardar 2 1 10.0.3.100 10.0.3.150 12 1.1.1.1)"
comprova "rang amb la porta d'enllaç rebutjat" grep -q "porta d'enllaç" <<< "$(cli lan dhcp guardar 2 1 10.0.2.1 10.0.2.50 12 1.1.1.1)"
comprova "rang al revés rebutjat" grep -q "més petita" <<< "$(cli lan dhcp guardar 2 1 10.0.2.150 10.0.2.100 12 1.1.1.1)"
comprova "broadcast al rang rebutjat" grep -q "dins de la xarxa" <<< "$(cli lan dhcp guardar 2 1 10.0.2.100 10.0.2.255 12 1.1.1.1)"
comprova "DNS amb ordres rebutjat" grep -q "DNS no vàlids" <<< "$(cli 'lan dhcp guardar 2 1 10.0.2.100 10.0.2.150 12 1.1.1.1;reboot')"
comprova "durada 0 rebutjada" grep -q "durada" <<< "$(cli lan dhcp guardar 2 1 10.0.2.100 10.0.2.150 0 1.1.1.1)"
comprova "VLAN inexistent rebutjada" grep -q "no existeix" <<< "$(cli lan dhcp guardar 77 1 10.0.2.100 10.0.2.150 12 1.1.1.1)"
r=$(web_post_html lan/lan_dhcp.cgi "accio=desar&vid=2&actiu=1&inici=10.0.3.100&fi=10.0.3.150&hores=12&dns=1.1.1.1")
comprova "web: rang erroni mostra l'error" grep -q "dins de la xarxa" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" --data "accio=desar&vid=2&actiu=1&inici=10.0.2.100&fi=10.0.2.150&hores=12&dns=1.1.1.1" "$WEB/lan/lan_dhcp.cgi")
comprova "web: POST sense origen rebutjat (CSRF)" grep -q "origen no vàlid" <<< "$r"
r=$(web_post lan/lan_dhcp.cgi "accio=desar&vid=2&actiu=1&inici=10.0.2.100&fi=10.0.2.150&hores=12&dns=1.1.1.1%2C8.8.8.8")
comprova "web: activar DHCP a la DMZ (303)" grep -q "^303 .*ok=desat" <<< "$r"
comprova "servidor DHCP actiu (unitat jsbach-dhcp)" systemctl is-active --quiet jsbach-dhcp
comprova "només serveix a les VLANs activades" bash -c "grep -qx 'interface=br0.2' /run/jsbach/dhcp.conf && ! grep -qx 'interface=br0.1' /run/jsbach/dhcp.conf"
ip5=$(dhcp_pc pc5 eth0)
comprova "pc5 (port5, VLAN 2 untagged) rep IP del rang ($ip5)" grep -qE '^10\.0\.2\.(1[0-4][0-9]|150)/24$' <<< "$ip5"
comprova "pc5 rep la porta d'enllaç 10.0.2.1" grep -q "default via 10.0.2.1" <<< "$(pc pc5 ip -4 route)"
comprova "pc5 arriba a la porta d'enllaç i a Internet" bash -c "ip netns exec pc5 ping -c1 -W2 10.0.2.1 && ip netns exec pc5 ping -c1 -W2 203.0.113.1"
pc pc5 ip link add link eth0 name eth0.10 type vlan id 10; pc pc5 ip link set eth0.10 up
comprova "VLAN 10 sense DHCP: pc5 (tagged 10) no rep IP" test -z "$(dhcp_pc pc5 eth0.10)"
cli lan dhcp guardar 10 1 10.0.10.200 10.0.10.210 1 9.9.9.9 >/dev/null
ip5t=$(dhcp_pc pc5 eth0.10)
comprova "pc5 per la VLAN 10 tagged (trunk) rep 10.0.10.200-210 ($ip5t)" grep -qE '^10\.0\.10\.2(0[0-9]|10)/24$' <<< "$ip5t"
M5=$(pc pc5 cat /sys/class/net/eth0/address)
conc=$(cli lan dhcp concessions)
comprova "concessions: pc5 al port5, VLAN 2" grep -q "^$M5|${ip5%/*}||[0-9]*|2|port5$" <<< "$conc"
comprova "web: llista l'equip amb el botó Fixar IP" bash -c "grep -q '$M5' <<< \"\$1\" && grep -q 'Fixar IP' <<< \"\$1\"" _ "$(web lan/lan_dhcp.cgi)"
comprova "reserva: IP de la porta d'enllaç rebutjada" grep -q "porta d'enllaç" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 10.0.2.1)"
comprova "reserva: IP de cap VLAN rebutjada" grep -q "no és de cap VLAN" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 192.168.50.5)"
comprova "reserva: MAC no vàlida rebutjada" grep -q "MAC no vàlida" <<< "$(cli "lan dhcp reservar 02:00:00:00:00:0z 10.0.2.60")"
r=$(web_post lan/lan_dhcp.cgi "accio=reservar&mac=$M5&ip=10.0.2.50&nom=pc5")
comprova "web: reservar 10.0.2.50 per a pc5 (303)" grep -q "^303 .*ok=reservat" <<< "$r"
comprova "reserva: la mateixa IP per a una altra MAC rebutjada" grep -q "ja està reservada" <<< "$(cli lan dhcp reservar 02:00:00:00:00:01 10.0.2.50)"
comprova "pc5 rep la IP reservada 10.0.2.50" test "$(dhcp_pc pc5 eth0)" = "10.0.2.50/24"
comprova "web: la reserva surt a la llista" grep -q "10.0.2.50" <<< "$(web lan/lan_dhcp.cgi)"
comprova "el tauler mostra el DHCP actiu" grep -q "Actiu · 2 VLAN" <<< "$(web main/estat.cgi)"
cli lan configurar vlan guardar 31 Temp 10.0.31.0/24 10.0.31.1/24 >/dev/null
cli lan dhcp guardar 31 1 10.0.31.100 10.0.31.110 12 1.1.1.1 >/dev/null
comprova "VLAN nova (sense interfície fins reiniciar): el servidor continua actiu" systemctl is-active --quiet jsbach-dhcp
cli lan configurar vlan esborrar 31 >/dev/null
comprova "esborrar la VLAN esborra el seu DHCP" test -z "$(sqlite3 "$JSBACH/scripts/bd/jsbach.db" 'SELECT vid FROM dhcp WHERE vid=31')"
cli lan reiniciar >/dev/null 2>&1
comprova "lan reiniciar: el DHCP torna a arrencar" systemctl is-active --quiet jsbach-dhcp
systemctl restart jsbach_srv; sleep 1
comprova "reiniciar jsbach_srv no atura el DHCP" systemctl is-active --quiet jsbach-dhcp
comprova "reiniciar jsbach_srv no mata el dhcpcd de la WAN" pgrep -f "dhcpcd.*wan0"
r=$(web_post lan/lan_dhcp.cgi "accio=alliberar&mac=$M5")
comprova "web: esborrar la reserva (303)" grep -q "^303 .*ok=alliberat" <<< "$r"
comprova "reserva esborrada" test -z "$(cli lan dhcp reserves)"
comprova "DEBUG-LOG: registra l'arrencada del DHCP (systemd-run)" grep -q "systemd-run.*jsbach-dhcp" /var/log/jsbach/debug.log

######################################################################
seccio "9. Reiniciar i aturar"
######################################################################
cli lan bridge configurar 0 120 >/dev/null
comprova "LAN reiniciar" test -z "$(cli lan reiniciar | grep -i error)"
comprova "lan iniciar aplica bridge.conf (memòria 120 s)" grep -qx 'ageing|120' <<< "$(cli lan bridge estat)"
cli lan bridge configurar 0 300 >/dev/null
comprova "després de reiniciar pc1 torna a arribar a 10.0.1.1" ping_pc pc1 10.0.1.1
cli lan bridge configurar 1 300 >/dev/null; cli lan reiniciar >/dev/null 2>&1
comprova "amb STP, en iniciar la LAN els ports passen per listening/learning" grep -qE '^port1\|(listening|learning|blocking)$' <<< "$(cli lan bridge ports)"
cli lan bridge configurar 0 300 >/dev/null
comprova "en desactivar STP els ports passen a forwarding a l'instant" grep -qx 'port1|forwarding' <<< "$(cli lan bridge ports)"
cli enrutar aturar >/dev/null 2>&1
comprova "enrutar aturar: DESACTIVAT" test "$(cli enrutar estat)" = DESACTIVAT
comprova "enrutar aturar treu la regla MASQUERADE" test "$(iptables -t nat -S POSTROUTING | grep -c MASQUERADE)" = 0
cli lan aturar >/dev/null 2>&1
comprova "LAN aturar: br0 esborrat" bash -c "! ip link show br0"
comprova "LAN aturar atura també el DHCP" bash -c "! systemctl is-active --quiet jsbach-dhcp"
comprova "pàgina Bridge amb la LAN aturada" grep -q "La LAN està aturada" <<< "$(web lan/lan_bridge.cgi)"
comprova "LAN aturar dos cops: 'Ja esta desactivat'" grep -q "Ja esta desactivat" <<< "$(cli lan aturar)"
cli wan aturar >/dev/null 2>&1
comprova "WAN aturar: wan0 sense adreça" bash -c "! ip -4 addr show dev wan0 | grep -q inet"
comprova "IPv6 restaurat" test "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6)" = 0

######################################################################
seccio "10. DEBUG-LOG"
######################################################################
comprova "log buidar" grep -q "Log buidat" <<< "$(cli log buidar)"
cli lan iniciar >/dev/null 2>&1
cli lan aturar >/dev/null 2>&1
cli wan estat >/dev/null
cli lan configurar vlan guardar Mal 0 10.9.9.0/24 10.9.9.1/24 >/dev/null
log=$(cli log mostrar 5000)
comprova "registra l'ordre rebuda (lan iniciar)" grep -q '|REQ|[0-9]*|A||lan iniciar$' <<< "$log"
comprova "registra les comandes de Linux (ip ... br0 type bridge)" grep -q '|CMD|[0-9]*|A|0|ip l a name br0 type bridge' <<< "$log"
comprova "registra la sortida de les comandes (sqlite3)" grep -q '|OUT|[0-9]*|A||1|10.0.1.1/24|br0.1' <<< "$log"
comprova "registra el codi de retorn d'una comanda que falla" grep -qE '\|CMD\|[0-9]+\|A\|1\|ip link show br0' <<< "$log"
comprova "marca els errors que l'script silencia" grep -q '|ERR|[0-9]*|A|s|Device "br0" does not exist.' <<< "$log"
comprova "registra la resposta enviada (error de validació)" grep -q '|RES|[0-9]*|A||Error: VID no vàlid' <<< "$log"
comprova "les consultes es marquen com a C" grep -q '|REQ|[0-9]*|C||wan estat$' <<< "$log"
comprova "fi de cada ordre amb codi i durada" grep -qE '\|END\|[0-9]+\|A\|[0-9]+\|[0-9]+$' <<< "$log"
comprova "mostrar accions exclou les consultes" bash -c "! echo 'log mostrar 5000 accions' | nc 127.0.0.1 1234 | grep -q '|C|'"
comprova "l'ordre log no es registra" bash -c "! echo 'log mostrar 5000' | nc 127.0.0.1 1234 | grep -q '|REQ|.*|log '"
comprova "les respostes no canvien amb el registre" test "$(cli prompt)" = "JSBACH_v$(sed -n 's/^VERSIO=//p' /usr/local/JSBach/scripts/utils/variables.conf)"
html=$(web "debug/debug-dades.cgi?n=5000&veure=accions")
comprova "terminal: un bloc per ordre amb el prompt" grep -q 'class="t-req"' <<< "$html"
comprova "terminal: el text s'escapa (HTML)" grep -q '&quot;br0&quot; does not exist' <<< "$html"
comprova "terminal: bloc amb error marcat" grep -q 'data-error="1"' <<< "$html"
comprova "barra superior: pestanya DEBUG-LOG" grep -q "DEBUG-LOG" <<< "$(web main/index-admin.cgi)"
comprova "descàrrega en text pla" grep -q "|REQ|" <<< "$(web 'debug/debug-dades.cgi?format=text&n=100&veure=tot')"
comprova "web: POST sense origen no buida el log" bash -c "curl -s -o /dev/null -b '$(sessio "$AUTH")' --data accio=buidar '$WEB/debug/debug.cgi'; test \$(echo 'log mida' | nc 127.0.0.1 1234) -gt 0"
comprova "web: buidar el log (303)" grep -q "^303" <<< "$(web_post debug/debug.cgi accio=buidar)"
comprova "després de buidar, el log és buit" test "$(cli log mida)" -lt 2000

######################################################################
seccio "11. Desinstal·lació (sense executar-la)"
######################################################################
FRASE="Si estoy seguro de que deseo borrarlo"
comprova "el desinstal·lador existeix a la instal·lació" test -f "$JSBACH/install/uninstall_jsb"
comprova "registre de la instal·lació" test -f /etc/jsbach/instalacio.conf
pla=$(cli desinstalar pla)
comprova "pla: atura el router" grep -q '^router|' <<< "$pla"
comprova "pla: esborra $JSBACH" grep -qx "fitxers|$JSBACH" <<< "$pla"
comprova "pla: esborra /etc/jsbach" grep -qx "fitxers|/etc/jsbach" <<< "$pla"
comprova "CLI: frase incorrecta rebutjada" grep -q "no és correcta" <<< "$(cli desinstalar confirmar si)"
comprova "CLI: frase sense majúscula rebutjada" grep -q "no és correcta" <<< "$(cli desinstalar confirmar si estoy seguro de que deseo borrarlo)"
comprova "CLI: sense frase rebutjat" grep -q "no és correcta" <<< "$(cli desinstalar confirmar)"
pg=$(web usuaris/usuaris-desinstalar.cgi)
comprova "web: pàgina de desinstal·lació per a admin" grep -q 'Zona perillosa' <<< "$pg"
comprova "web: diàleg amb la frase a escriure" grep -q "class=\"frase\">$FRASE<" <<< "$pg"
comprova "web: botó OK vermell desactivat fins escriure la frase" grep -q 'class="btn-perill" id="ok-desinstal" disabled' <<< "$pg"
comprova "web: llista el que s'esborrarà" grep -q "$JSBACH" <<< "$pg"
comprova "web: menú ☰ amb Desinstal·lar JSBach (admin)" grep -q "usuaris-desinstalar.cgi" <<< "$(web main/main.cgi)"
r=$(curl -s -b "$(sessio "$AUTH")" -H "$ORIGIN" --data-urlencode accio=desinstalar --data-urlencode "confirmacio=si" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: frase incorrecta → no es desinstal·la" grep -q "no és correcta: no s&#39;ha desinstal·lat res" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" --data-urlencode accio=desinstalar --data-urlencode "confirmacio=$FRASE" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: POST sense origen rebutjat (CSRF)" grep -q "origen no vàlid" <<< "$r"
r=$(curl -s -b "$(sessio "$AUTH")" -H 'Origin: https://evil.test' --data-urlencode accio=desinstalar --data-urlencode "confirmacio=$FRASE" "$WEB/usuaris/usuaris-desinstalar.cgi")
comprova "web: POST d'un altre origen rebutjat (CSRF)" grep -q "origen no vàlid" <<< "$r"
comprova "després de tot, JSBach continua instal·lat" bash -c "test -d $JSBACH && systemctl is-active --quiet jsbach_srv && ! systemctl is-active --quiet jsbach-desinstalacio"

# Neteja dels clients (i de les concessions DHCP de les proves: la LAN és aturada)
rm -f /var/lib/jsbach/dhcp.leases /var/lib/dhcpcd/eth0*.lease*
for n in pc1 pc2 pc3 pc4 pc5; do
	pc "$n" ip -4 addr flush dev eth0 2>/dev/null
	pc "$n" ip link del eth0.10 2>/dev/null
	pc "$n" ip link del eth0.1 2>/dev/null
done

######################################################################
printf '\n\e[1mResultat: %d correctes, %d errors\e[0m\n' "$PASS" "$FAIL"
for f in "${FALLADES[@]}"; do printf '  - %s\n' "$f"; done
[ "$FAIL" -eq 0 ]
