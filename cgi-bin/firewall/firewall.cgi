#!/bin/bash

# Firewall → Resumen: estado, aislamiento entre VLANs, motor (nftables),
# tablas cargadas y reglas activas.
# (los bloqueos se gestionan en Firewall → Conexiones)

source ../../scripts/utils/web_comu

h() { fnc_web_html "$1"; }

# VLAN del formulario: el VID (= br0.<vid>) o la interfaz (br1.10); si no, vacía
fnc_camp_vlan() {
	local v
	v=$(fnc_web_camp "$1" | tr -d '[:space:]')
	[[ "$v" =~ ^(br[0-9]{1,2}\.)?[1-9][0-9]{0,3}$ ]] && echo "$v"
}

# Encender / apagar el firewall de DVelázquez y aislamiento entre VLANs
# (POST con comprobación de origen)
RESPOSTA=""
if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		RESPOSTA="Error: petición rechazada: origen no válido."
	else
		ancora=estat
		case "$(fnc_web_camp accio)" in
		activar) RESPOSTA=$(fnc_dvelazquez firewall activar) ;;
		desactivar) RESPOSTA=$(fnc_dvelazquez firewall desactivar) ;;
		vlans_aillament)
			ancora=vlans
			v=$(fnc_web_camp valor)
			if [[ "$v" =~ ^[01]$ ]]; then
				RESPOSTA=$(fnc_dvelazquez firewall vlans aillament "$v")
			else
				RESPOSTA="Error: valor no válido."
			fi
			;;
		vlans_permetre | vlans_treure)
			ancora=vlans
			o=$(fnc_camp_vlan origen); d=$(fnc_camp_vlan desti)
			if [ -n "$o" ] && [ -n "$d" ]; then
				RESPOSTA=$(fnc_dvelazquez firewall vlans "$([ "$(fnc_web_camp accio)" = vlans_permetre ] && echo permetre || echo treure)" "$o" "$d")
			else
				RESPOSTA="Error: elige la VLAN de origen y la de destino."
			fi
			;;
		*) RESPOSTA="Error: acción desconocida." ;;
		esac
		# Post/Redirect/Get: recargar la página no repite la acción
		echo "Status: 303 See Other"
		echo "Location: firewall.cgi?m=$(printf '%s' "$RESPOSTA" | head -c 900 | od -An -v -tx1 | tr -d ' \n' | sed 's/../%&/g')#$ancora"
		echo ""
		exit 0
	fi
fi
[ -z "$RESPOSTA" ] && RESPOSTA=$(fnc_web_get m)

declare -A E
while IFS='|' read -r k v; do
	[ -n "$k" ] && E[$k]=$v
done <<< "$(fnc_dvelazquez firewall estat)"

# Tabla elegida (?taula=familia+nombre): se valida aquí y en el CLI
SEL=$(fnc_web_get taula)
if [[ ! "$SEL" =~ ^(ip|ip6|inet|arp|bridge|netdev)\ [A-Za-z0-9_.-]{1,64}$ ]]; then
	SEL=""
fi

fnc_gestor() {
	case "$1" in
	dvelazquez) echo "<span class=\"badge badge-ok\">Firewall DVelázquez</span>" ;;
	iptables) echo "<span class=\"badge badge-warn\" title=\"Reglas que ponen Enrutar (NAT) y Gestión → TFTP con iptables, que usa nftables por debajo\">iptables (Enrutar / TFTP)</span>" ;;
	*) echo "<span class=\"badge badge-off\" title=\"Tabla de otro programa del sistema\">Otro programa</span>" ;;
	esac
}

fnc_web_capcalera "Firewall"
fnc_web_titol "Firewall" "Cortafuegos del router con nftables: el motor, las tablas y las reglas que hay cargadas en el kernel. Para ver quién se conecta y bloquear direcciones, ve a Conexiones."

while IFS= read -r l; do
	case "$l" in
	Error*) fnc_web_error "$l" ;;
	OK* | Aviso*) fnc_web_ok "$l" ;;
	esac
done <<< "$RESPOSTA"

######################################################################
###  Estado: encendido / apagado
######################################################################
if [ "${E[instalat]}" = 1 ]; then
	IFS='|' read -r n_bloq n_conf <<< "${E[llista]}"
	if [ "${E[actiu]}" = 1 ] && [ "${E[taula]}" = 1 ]; then
		badge="<span class=\"badge badge-ok\">Activo</span>"
		text="Filtra con las listas de bloqueo y confianza$([ "${E[auto]}" = 1 ] && echo ", el bloqueo automático") y apunta quién se conecta."
		boto="<form method=\"post\" class=\"form-inline\" data-confirm=\"¿Desactivar el firewall? El router dejará pasar todo como un Linux sin cortafuegos: no se aplicarán las listas de bloqueo ni el bloqueo automático.\"><input type=\"hidden\" name=\"accio\" value=\"desactivar\"><button type=\"submit\" class=\"btn-danger\">Desactivar firewall</button></form>"
	elif [ "${E[actiu]}" = 1 ]; then
		badge="<span class=\"badge badge-warn\">Sin cargar</span>"
		text="Está activado pero sus reglas no están en el kernel (se cargan al encender el router)."
		boto="<form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"activar\"><button type=\"submit\">Cargar ahora</button></form>"
	else
		badge="<span class=\"badge badge-off\">Inactivo</span>"
		text="Apagado: el router deja pasar todo, como un Linux sin cortafuegos. Las listas se guardan y se aplicarán al activarlo."
		boto="<form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"activar\"><button type=\"submit\">Activar firewall</button></form>"
	fi
	cat << EOM
<div class="card fw-estat" id="estat"><div class="card-head"><h3>Firewall de DVelázquez</h3>$badge</div>
<div class="fw-estat-cos"><div><p>$text</p>
<p class="muted">$(h "${n_bloq:-0}") direcciones bloqueadas y $(h "${n_conf:-0}") de confianza (permanentes) · bloqueo automático $([ "${E[auto]}" = 1 ] && echo activado || echo desactivado) · <a href="firewall_ips.cgi">Conexiones</a></p>
<p class="muted">Apagarlo solo quita el firewall de DVelázquez (tabla <span class="mono">inet dvelazquez</span>): la NAT de Enrutar y los cortafuegos de la VPN y del TFTP siguen, porque son parte de esos servicios.</p></div>
<div>$boto</div></div></div>
EOM
fi

######################################################################
###  Aislamiento entre VLANs
######################################################################
if [ "${E[instalat]}" = 1 ]; then
	declare -A V=() V_NOM=()
	V_IFS=(); V_PERM=()
	while IFS='|' read -r k a b c d; do
		case "$k" in
		vlan) [[ "$a" =~ ^br[0-9]{1,2}\.[0-9]{1,4}$ ]] || continue; V_IFS+=("$a"); V_NOM[$a]="$c" ;;
		permes) [[ "$a|$b" =~ ^br[0-9]{1,2}\.[0-9]{1,4}\|br[0-9]{1,2}\.[0-9]{1,4}$ ]] && V_PERM+=("$a|$b") ;;
		aillament | firewall | carregat | admin) V[$k]=$a ;;
		esac
	done < <(fnc_dvelazquez firewall vlans mostrar)
	# "Usuarios (br0.10)"
	nom_vlan() { echo "$(h "${V_NOM[$1]:-VLAN}") <span class=\"mono muted\">($(h "$1"))</span>"; }
	opcions_vlan() {
		local i
		for i in "${V_IFS[@]}"; do
			[ "$1" = origen ] && [ "$i" = "${V[admin]}" ] && continue
			echo -n "<option value=\"$(h "$i")\">$(h "${V_NOM[$i]:-VLAN}") ($(h "$i"))</option>"
		done
	}
	if [ "${V[aillament]}" = 1 ] && [ "${V[firewall]}" = 1 ]; then
		badge="<span class=\"badge badge-ok\">Activado</span>"
		boto="<form method=\"post\" class=\"form-inline\" data-confirm=\"¿Desactivar el aislamiento? Todas las VLANs podrán abrir conexiones hacia las demás (también hacia Admins).\"><input type=\"hidden\" name=\"accio\" value=\"vlans_aillament\"><input type=\"hidden\" name=\"valor\" value=\"0\"><button type=\"submit\" class=\"btn-danger\">Desactivar aislamiento</button></form>"
	elif [ "${V[aillament]}" = 1 ]; then
		badge="<span class=\"badge badge-warn\">Sin aplicar</span>"
		boto=""
	else
		badge="<span class=\"badge badge-off\">Desactivado</span>"
		boto="<form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"vlans_aillament\"><input type=\"hidden\" name=\"valor\" value=\"1\"><button type=\"submit\">Activar aislamiento</button></form>"
	fi
	echo "<div class=\"card\" id=\"vlans\"><div class=\"card-head\"><h3>Aislamiento entre VLANs</h3>$badge</div>"
	echo "<div class=\"fw-estat-cos\"><div><p>Con el aislamiento activado, una VLAN no puede abrir conexiones hacia otra: solo la VLAN Admin (<span class=\"mono\">$(h "${V[admin]}")</span>) llega a todas, y entre las demás solo pasan las excepciones de abajo. Las respuestas siempre vuelven. No afecta a la salida a Internet, a la VPN (tiene sus propias reglas por cliente) ni al DHCP y al DNS del router.</p>"
	[ "${V[firewall]}" = 1 ] || echo "<p class=\"muted\">El firewall está desactivado: el aislamiento se aplicará al activarlo.</p>"
	echo "</div><div>$boto</div></div>"
	if [ "${#V_PERM[@]}" = 0 ]; then
		echo "<p class=\"muted\">No hay ninguna excepción.</p>"
	else
		echo "<table><thead><tr><th>Desde (origen)</th><th></th><th>Hacia (destino)</th><th></th></tr></thead><tbody>"
		for p in "${V_PERM[@]}"; do
			o=${p%%|*}; d=${p#*|}
			echo "<tr><td>$(nom_vlan "$o")</td><td>&rarr;</td><td>$(nom_vlan "$d")</td>"
			echo "<td class=\"accions\"><form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"vlans_treure\"><input type=\"hidden\" name=\"origen\" value=\"$(h "$o")\"><input type=\"hidden\" name=\"desti\" value=\"$(h "$d")\"><button type=\"submit\" class=\"btn btn-sm btn-danger\">Quitar</button></form></td></tr>"
		done
		echo "</tbody></table>"
	fi
	if [ "${#V_IFS[@]}" -ge 2 ]; then
		echo "<form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"vlans_permetre\">"
		echo "<label for=\"origen\">Desde</label><select name=\"origen\" id=\"origen\">$(opcions_vlan origen)</select>"
		echo "<label for=\"desti\">hacia</label><select name=\"desti\" id=\"desti\">$(opcions_vlan desti)</select>"
		echo "<button type=\"submit\">Añadir excepción</button></form>"
		echo "<p class=\"muted\">Una excepción deja que los equipos de la VLAN de origen abran conexiones hacia la de destino (p. ej. Usuarios → SCADA), no al revés.</p>"
	fi
	echo "</div>"
fi

######################################################################
###  Motor
######################################################################
echo "<div class=\"card\" id=\"motor\"><div class=\"card-head\"><h3>Motor del cortafuegos</h3>"
if [ "${E[instalat]}" = 1 ]; then
	echo "<span class=\"badge badge-ok\">nftables ${E[versio]}</span></div>"
else
	echo "<span class=\"badge badge-warn\">Sin nftables</span></div>"
	echo "<div class=\"msg-error\">Falta nftables (paquete <span class=\"mono\">nftables</span>). Instálalo con <span class=\"mono\">sudo apt install nftables</span> o vuelve a ejecutar el instalador de DVelázquez.</div>"
fi
if [ "${E[instalat]}" = 1 ]; then
	echo "<div class=\"stat-row\"><span class=\"muted\">Tabla de DVelázquez</span><b class=\"mono\">inet dvelazquez · $([ "${E[taula]}" = 1 ] && echo "cargada" || echo "sin cargar")</b></div>"
	[ "${E[taula]}" = 1 ] && echo "<div class=\"stat-row\"><span class=\"muted\">IPs vistas (última hora) / bloqueadas</span><b class=\"mono\"><a href=\"firewall_ips.cgi\">$(h "${E[vistes]:-0}") / $(h "${E[bloquejades]:-0}")</a></b></div>"
	case "${E[iptables]}" in
	nf_tables) ipt="sobre nftables (iptables-nft): sus reglas se ven aquí" ;;
	legacy) ipt="legacy: sus reglas NO se ven aquí" ;;
	*) ipt="—" ;;
	esac
	echo "<div class=\"stat-row\"><span class=\"muted\">iptables (Enrutar y TFTP)</span><b>$(h "$ipt")</b></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Tablas / reglas cargadas</span><b class=\"mono\">$(h "${E[taules]:-0}") / $(h "${E[regles]:-0}")</b></div>"
	IFS='|' read -r ct ctmax <<< "${E[conntrack]}"
	if [[ "$ct" =~ ^[0-9]+$ ]] && [[ "$ctmax" =~ ^[0-9]+$ ]] && [ "$ctmax" -gt 0 ]; then
		echo "<div class=\"stat-row\"><span class=\"muted\">Conexiones seguidas (conntrack)</span><b class=\"mono\">$ct / $ctmax <span class=\"muted\">($(( ct * 100 / ctmax ))%)</span></b></div>"
	else
		echo "<div class=\"stat-row\"><span class=\"muted\">Conexiones seguidas (conntrack)</span><b class=\"muted\">módulo no cargado</b></div>"
	fi
	echo "<div class=\"stat-row\"><span class=\"muted\">Reenvío IPv4 (Enrutar)</span><b>$([ "${E[forward]}" = 1 ] && echo "Activo" || echo "Inactivo")</b></div>"
fi
echo "</div>"

######################################################################
###  Tablas cargadas
######################################################################
if [ "${E[instalat]}" = 1 ]; then
	TAULES=$(fnc_dvelazquez firewall taules)
	echo "<div class=\"card\" id=\"taules\"><h3>Tablas cargadas</h3>"
	if [ -z "$TAULES" ]; then
		echo "<p class=\"muted\">No hay ninguna tabla de nftables cargada: el router no filtra nada.</p>"
	else
		echo "<table><thead><tr><th>Familia</th><th>Tabla</th><th>Cadenas</th><th>Reglas</th><th>Quién la gestiona</th><th></th></tr></thead><tbody>"
		while IFS='|' read -r familia nom cadenes regles gestor; do
			[ -n "$nom" ] || continue
			echo "<tr><td class=\"mono\">$(h "$familia")</td><td class=\"mono\"><b>$(h "$nom")</b></td><td>$(h "$cadenes")</td><td>$(h "$regles")</td><td>$(fnc_gestor "$gestor")</td>"
			echo "<td><a class=\"btn btn-sm\" href=\"firewall.cgi?taula=$(h "$familia")+$(h "$nom")#regles\">Ver reglas</a></td></tr>"
		done <<< "$TAULES"
		echo "</tbody></table>"
	fi
	echo "</div>"

######################################################################
###  Reglas activas
######################################################################
	if [ -n "$SEL" ]; then
		REGLES=$(fnc_dvelazquez firewall regles $SEL)
		titol="Reglas activas · <span class=\"mono\">$(h "$SEL")</span>"
		tots="<a class=\"btn btn-sm\" href=\"firewall.cgi#regles\">Ver todas</a>"
	else
		REGLES=$(fnc_dvelazquez firewall regles)
		titol="Reglas activas"
		tots=""
	fi
	echo "<div class=\"card\" id=\"regles\"><div class=\"card-head\"><h3>$titol</h3><div>$tots <a class=\"btn btn-sm\" href=\"firewall.cgi${SEL:+?taula=${SEL// /+}}#regles\">Actualizar</a></div></div>"
	echo "<p class=\"muted\">Lo que hay cargado ahora en el kernel (<span class=\"mono\">nft list $([ -n "$SEL" ] && echo "table $(h "$SEL")" || echo ruleset)</span>), de solo lectura.</p>"
	if [ -n "$REGLES" ]; then
		echo "<pre class=\"regles-fw\">$(h "$REGLES")</pre>"
	else
		echo "<p class=\"muted\">Sin reglas.</p>"
	fi
	echo "</div>"
fi

fnc_web_peu
