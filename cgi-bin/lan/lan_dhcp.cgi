#!/bin/bash

# Servidor DHCP de la LAN: un rang per VLAN (com en un router amb switch
# gestionat). Cada port rep les adreces de les VLANs que hi té: la untagged
# (PCs, impressores...) i les tagged (switch, punt d'accés...).

source ../../scripts/utils/web_lan

ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petició rebutjada: origen no vàlid."
	else
		case "$(fnc_web_camp accio)" in
		desar)
			vid=$(fnc_web_camp vid)
			resposta=$(fnc_jsbach lan dhcp guardar "$vid" "$(fnc_web_camp actiu)" "$(fnc_web_camp inici)" \
				"$(fnc_web_camp fi)" "$(fnc_web_camp hores)" "$(fnc_web_camp dns | tr -d ' ')")
			[[ "$resposta" == OK* ]] && fnc_web_redirigeix "lan_dhcp.cgi?ok=desat&vid=$vid#vlan-$vid" || ERROR="$resposta"
			;;
		reservar)
			resposta=$(fnc_jsbach lan dhcp reservar "$(fnc_web_camp mac | tr -d ' ')" "$(fnc_web_camp ip | tr -d ' ')" "$(fnc_web_camp nom | tr -d ' ')")
			[[ "$resposta" == OK* ]] && fnc_web_redirigeix "lan_dhcp.cgi?ok=reservat#reserves" || ERROR="$resposta"
			;;
		alliberar)
			resposta=$(fnc_jsbach lan dhcp alliberar "$(fnc_web_camp mac)")
			[[ "$resposta" == OK* ]] && fnc_web_redirigeix "lan_dhcp.cgi?ok=alliberat#reserves" || ERROR="$resposta"
			;;
		*)
			ERROR="Acció desconeguda."
			;;
		esac
	fi
fi

fnc_lan_carregar

declare -A D_ACTIU=() D_INICI=() D_FI=() D_HORES=() D_DNS=() ESTAT=()
while IFS='|' read -r vid actiu inici fi hores dns; do
	[ -n "$vid" ] || continue
	D_ACTIU[$vid]="$actiu"; D_INICI[$vid]="$inici"; D_FI[$vid]="$fi"; D_HORES[$vid]="$hores"; D_DNS[$vid]="$dns"
done < <(fnc_jsbach lan dhcp mostrar)
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && ESTAT[$clau]="$valor"
done < <(fnc_jsbach lan dhcp estat)

declare -A RESERVA_IP=()
mapfile -t RESERVES < <(fnc_jsbach lan dhcp reserves | grep '|')
for r in "${RESERVES[@]}"; do
	IFS='|' read -r mac ip nom vid <<< "$r"
	RESERVA_IP[$mac]="$ip"
done
mapfile -t CONCESSIONS < <(fnc_jsbach lan dhcp concessions | grep '|' | sort -t'|' -k2,2V)

lan_activa=0
[ "$(fnc_jsbach lan estat | head -n 1)" = "ACTIVAT" ] && lan_activa=1

# Temps que falta fins a una data (epoch): "11 h 52 min"
fnc_dhcp_falta() {
	local s=$(($1 - $(date +%s)))
	[ "$1" = "0" ] && { echo "mai"; return; }
	[ "$s" -lt 0 ] && s=0
	if [ "$s" -ge 86400 ]; then
		echo "$((s / 86400)) d $((s % 86400 / 3600)) h"
	elif [ "$s" -ge 3600 ]; then
		echo "$((s / 3600)) h $((s % 3600 / 60)) min"
	else
		echo "$((s / 60)) min"
	fi
}

# Ports que reben la VLAN: "untagged" i "tagged" (números de port)
fnc_dhcp_ports_vlan() {
	local vid="$1" p u="" t=""
	for p in "${PORT_IFACES[@]}"; do
		case "$(fnc_lan_estat_port_vlan "$p" "$vid")" in
		U) u+="${u:+, }${PORT_NUM[$p]}" ;;
		T) t+="${t:+, }${PORT_NUM[$p]}" ;;
		esac
	done
	echo "$u|$t"
}

fnc_web_capcalera "DHCP"
fnc_web_titol "Servidor DHCP" "Reparteix adreces IP als equips de cada VLAN"

case "$(fnc_web_get ok)" in
desat) fnc_web_ok "Configuració DHCP de la VLAN $(fnc_web_get vid) desada$([ "$lan_activa" = 1 ] && echo " i aplicada")." ;;
reservat) fnc_web_ok "Reserva desada: l'equip rebrà sempre aquesta IP (en renovar la concessió)." ;;
alliberat) fnc_web_ok "Reserva esborrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

######################################################################
###  Estat
######################################################################
n_vlans=0
[ -n "${ESTAT[vlans]}" ] && n_vlans=$(tr ',' '\n' <<< "${ESTAT[vlans]}" | grep -c .)
if [ "${ESTAT[actiu]}" = "1" ]; then
	badge=$(fnc_web_badge ACTIVAT)
else
	badge=$(fnc_web_badge DESACTIVAT)
fi

echo "<div class=\"card\"><div class=\"card-head\"><h3>Estat</h3>$badge</div>"
echo "<div class=\"stat-row\"><span class=\"muted\">VLANs amb DHCP</span><b>$n_vlans</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Equips amb IP</span><b>${ESTAT[concessions]:-0}</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Reserves (IP fixa)</span><b>${ESTAT[reserves]:-0}</b></div>"
if [ "$lan_activa" != "1" ]; then
	echo "<div class=\"msg-avis\">La LAN està aturada: el servidor DHCP arrencarà en iniciar-la."
	echo " <a class=\"btn btn-sm\" href=\"/jsbach/lan/lan.cgi?comand=iniciar\">Iniciar la LAN</a></div>"
elif [ "$n_vlans" -gt 0 ] && [ "${ESTAT[actiu]}" != "1" ]; then
	echo "<div class=\"msg-avis\">Hi ha VLANs amb DHCP activat però el servidor no està en marxa (la VLAN es va crear amb la LAN activa?)."
	echo " <a class=\"btn btn-sm\" href=\"/jsbach/lan/lan.cgi?comand=reiniciar\">Reiniciar la LAN</a></div>"
fi
echo "<p class=\"muted\">Com en un router amb switch gestionat, el DHCP és <b>per VLAN</b>: cada port rep les adreces de la VLAN que hi tens com a <b>untagged</b> (PCs, impressores...), i en un port <b>trunk</b> cada VLAN tagged rep les seves (switch, punt d'accés). Per donar DHCP a un port, assigna-li la VLAN a <a href=\"lan_configurar_bridge.cgi\">LAN → Ports</a>.</p>"
echo "</div>"

######################################################################
###  Una targeta per VLAN
######################################################################
for vid in "${VLAN_VIDS[@]}"; do
	actiu="${D_ACTIU[$vid]:-0}"
	IFS='|' read -r ports_u ports_t <<< "$(fnc_dhcp_ports_vlan "$vid")"
	gw="${VLAN_GW[$vid]%/*}"
	[ "$actiu" = "1" ] && chip="<span class=\"badge badge-ok\">DHCP actiu</span>" || chip="<span class=\"badge badge-off\">DHCP desactivat</span>"
	on=""; off=" checked"
	[ "$actiu" = "1" ] && { on=" checked"; off=""; }

	echo "<div class=\"card\" id=\"vlan-$vid\"><div class=\"card-head\"><h3>$(fnc_web_html "${VLAN_NOM[$vid]}") <span class=\"muted\">· VLAN $vid · <span class=\"mono\">$(fnc_web_html "${VLAN_XARXA[$vid]}")</span></span></h3>$chip</div>"

	echo "<div class=\"dhcp-ports\">$(fnc_lan_ports_mini "$vid")<span>"
	if [ -z "$ports_u$ports_t" ]; then
		echo "<span class=\"muted\">Cap port té aquesta VLAN: assigna-la a <a href=\"lan_configurar_bridge.cgi\">LAN → Ports</a>.</span>"
	else
		[ -n "$ports_u" ] && echo "Reben IP els ports <b>$ports_u</b> (untagged)"
		[ -n "$ports_u" ] && [ -n "$ports_t" ] && echo " · "
		[ -n "$ports_t" ] && echo "trunk: <b>$ports_t</b> (tagged)"
	fi
	echo "</span></div>"

	hores_opts=""
	for h in 1 4 8 12 24 48 168; do
		case $h in 168) txt="7 dies" ;; 48) txt="2 dies" ;; 24) txt="1 dia" ;; *) txt="$h h" ;; esac
		[ "$h" = "${D_HORES[$vid]}" ] && sel=" selected" || sel=""
		hores_opts+="<option value=\"$h\"$sel>$txt</option>"
	done
	# Durada personalitzada (desada des del CLI)
	if [[ ! " 1 4 8 12 24 48 168 " == *" ${D_HORES[$vid]} "* ]]; then
		hores_opts+="<option value=\"${D_HORES[$vid]}\" selected>${D_HORES[$vid]} h</option>"
	fi

	cat <<EOM
<form method="post" action="lan_dhcp.cgi">
<input type="hidden" name="accio" value="desar">
<input type="hidden" name="vid" value="$vid">
<div class="form-grid">
  <label>Servidor DHCP</label>
  <div class="seg">
    <input type="radio" id="d$vid-0" name="actiu" value="0"$off><label class="seg-N" for="d$vid-0">Desactivat</label>
    <input type="radio" id="d$vid-1" name="actiu" value="1"$on><label class="seg-on" for="d$vid-1">Activat</label>
  </div>
  <label for="i$vid">Rang d'adreces</label>
  <div class="rang">
    <input type="text" id="i$vid" name="inici" required pattern="$PATRO_IP" value="$(fnc_web_html "${D_INICI[$vid]}")" class="mono">
    <span class="muted">fins a</span>
    <input type="text" name="fi" required pattern="$PATRO_IP" value="$(fnc_web_html "${D_FI[$vid]}")" class="mono" aria-label="Última adreça">
  </div>
  <div class="hint">Adreces que es repartiran, dins de <span class="mono">$(fnc_web_html "${VLAN_XARXA[$vid]}")</span>. Deixa fora del rang les IPs fixes (servidors, impressores) i la porta d'enllaç.</div>
  <label for="h$vid">Durada de la concessió</label>
  <select id="h$vid" name="hores">$hores_opts</select>
  <label for="n$vid">Servidors DNS</label>
  <input type="text" id="n$vid" name="dns" required value="$(fnc_web_html "${D_DNS[$vid]}")" class="mono" pattern="[0-9., ]{7,50}">
  <div class="hint">Separats per comes. Porta d'enllaç que rebran els equips: <span class="mono">$(fnc_web_html "$gw")</span> (la del router en aquesta VLAN).</div>
</div>
<div class="form-actions"><button type="submit">Desar</button></div>
</form>
</div>
EOM
done
[ ${#VLAN_VIDS[@]} -eq 0 ] && echo "<div class=\"card\"><p class=\"muted\">No hi ha cap VLAN. Crea'n una a <a href=\"lan_configurar_vlan.cgi\">LAN → VLANs</a>.</p></div>"

######################################################################
###  Equips amb IP (concessions)
######################################################################
echo "<div class=\"card\" id=\"concessions\"><h3>Equips amb IP</h3>"
if [ ${#CONCESSIONS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Encara cap equip ha demanat adreça.</p>"
else
	echo "<table><thead><tr><th>Equip</th><th>IP</th><th>MAC</th><th>VLAN</th><th>Port</th><th>Caduca</th><th></th></tr></thead><tbody>"
	for c in "${CONCESSIONS[@]}"; do
		IFS='|' read -r mac ip nom caduca vid port <<< "$c"
		nom_net=$(tr -cd 'A-Za-z0-9-' <<< "$nom" | cut -c1-63)
		echo "<tr><td><b>$(fnc_web_html "${nom:-—}")</b></td><td class=\"mono\">$(fnc_web_html "$ip")</td><td class=\"mono\">$(fnc_web_html "$mac")</td>"
		echo "<td><span class=\"chip\">$(fnc_web_html "$(fnc_lan_nom_vlan "$vid")")</span></td>"
		if [ -n "$port" ]; then
			echo "<td><b>${PORT_NUM[$port]:-?}</b> <span class=\"muted mono\">$(fnc_web_html "$port")</span></td>"
		else
			echo "<td class=\"muted\">—</td>"
		fi
		echo "<td>$(fnc_dhcp_falta "$caduca")</td><td class=\"accions\">"
		if [ -n "${RESERVA_IP[$mac]}" ]; then
			echo "<span class=\"chip chip-u\">IP fixa</span>"
		else
			echo "<form class=\"inline\" method=\"post\" action=\"lan_dhcp.cgi\"><input type=\"hidden\" name=\"accio\" value=\"reservar\"><input type=\"hidden\" name=\"mac\" value=\"$(fnc_web_html "$mac")\"><input type=\"hidden\" name=\"ip\" value=\"$(fnc_web_html "$ip")\"><input type=\"hidden\" name=\"nom\" value=\"$(fnc_web_html "$nom_net")\"><button class=\"btn-sm\" type=\"submit\" title=\"Reservar aquesta IP per a aquest equip\">Fixar IP</button></form>"
		fi
		echo "</td></tr>"
	done
	echo "</tbody></table>"
fi
echo "</div>"

######################################################################
###  Reserves
######################################################################
echo "<div class=\"card\" id=\"reserves\"><h3>Reserves (IP fixa)</h3>"
echo "<p class=\"muted\">L'equip amb aquesta MAC rep sempre la mateixa IP. Pot ser fora del rang (recomanat). Funciona a les VLANs amb el DHCP activat.</p>"
if [ ${#RESERVES[@]} -gt 0 ]; then
	echo "<table><thead><tr><th>Equip</th><th>MAC</th><th>IP</th><th>VLAN</th><th></th></tr></thead><tbody>"
	for r in "${RESERVES[@]}"; do
		IFS='|' read -r mac ip nom vid <<< "$r"
		echo "<tr><td><b>$(fnc_web_html "${nom:-—}")</b></td><td class=\"mono\">$(fnc_web_html "$mac")</td><td class=\"mono\">$(fnc_web_html "$ip")</td>"
		echo "<td><span class=\"chip\">$(fnc_web_html "$(fnc_lan_nom_vlan "$vid")")</span></td><td class=\"accions\">"
		echo "<form class=\"inline\" method=\"post\" action=\"lan_dhcp.cgi\" data-confirm=\"Esborrar la reserva de $(fnc_web_html "$ip")?\"><input type=\"hidden\" name=\"accio\" value=\"alliberar\"><input type=\"hidden\" name=\"mac\" value=\"$(fnc_web_html "$mac")\"><button class=\"btn-sm btn-danger\" type=\"submit\">Esborrar</button></form>"
		echo "</td></tr>"
	done
	echo "</tbody></table>"
fi
cat <<EOM
<form method="post" action="lan_dhcp.cgi">
<input type="hidden" name="accio" value="reservar">
<div class="form-grid">
  <label for="r-mac">MAC</label>
  <input type="text" id="r-mac" name="mac" required class="mono" placeholder="00:11:22:33:44:55" pattern="([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}">
  <label for="r-ip">IP</label>
  <input type="text" id="r-ip" name="ip" required class="mono" placeholder="10.0.1.50" pattern="$PATRO_IP">
  <label for="r-nom">Nom (opcional)</label>
  <input type="text" id="r-nom" name="nom" placeholder="impressora" pattern="[A-Za-z0-9\-]{0,63}">
</div>
<div class="form-actions"><button type="submit">Afegir reserva</button></div>
</form>
</div>
EOM

fnc_web_peu
