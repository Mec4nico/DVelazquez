#!/bin/bash

# Bridge br0: esquema visual (VLANs → bridge → ports), configuració
# (STP i temps de memòria de les MAC) i equips connectats (taula MAC)

source ../../scripts/utils/web_lan

ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petició rebutjada: origen no vàlid."
	else
		case "$(fnc_web_camp accio)" in
		desar)
			resposta=$(fnc_jsbach lan bridge configurar "$(fnc_web_camp stp)" "$(fnc_web_camp ageing)")
			grep -qi "error" <<< "$resposta" && ERROR="$resposta" || fnc_web_redirigeix "lan_bridge.cgi?ok=desat"
			;;
		buidar)
			resposta=$(fnc_jsbach lan bridge buidar)
			grep -qi "error" <<< "$resposta" && ERROR="$resposta" || fnc_web_redirigeix "lan_bridge.cgi?ok=buidat"
			;;
		*)
			ERROR="Acció desconeguda."
			;;
		esac
	fi
fi

fnc_lan_carregar

# Estat del bridge
declare -A BR=()
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && BR[$clau]="$valor"
done < <(fnc_jsbach lan bridge estat)

# Ports membres (port → estat STP) i subinterfícies actives (vid → adreça)
declare -A MEMBRE=() IF_IP=() IF_ESTAT=()
while IFS='|' read -r iface estat; do
	[ -n "$iface" ] && MEMBRE[$iface]="$estat"
done < <(fnc_jsbach lan bridge ports)
while IFS='|' read -r nom vid adreca estat; do
	[ -n "$vid" ] && IF_IP[$vid]="$adreca" && IF_ESTAT[$vid]="$estat"
done < <(fnc_jsbach lan bridge interficies)

actiu="${BR[actiu]}"
stp="${BR[stp_conf]:-0}"
ageing="${BR[ageing_conf]:-300}"

fnc_web_capcalera "Bridge"
fnc_web_titol "Bridge br0" "El commutador de la LAN: uneix els ports i separa el trànsit per VLANs"

case "$(fnc_web_get ok)" in
desat) fnc_web_ok "Configuració del bridge desada." ;;
buidat) fnc_web_ok "Taula MAC buidada: el bridge tornarà a aprendre els equips a mesura que enviïn trànsit." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

if [ "$actiu" != "1" ]; then
	echo "<div class=\"msg-avis\">La LAN està aturada: el bridge no existeix. Es mostra la configuració desada."
	echo " <a class=\"btn btn-sm\" href=\"/jsbach/lan/lan.cgi?comand=iniciar\">Iniciar la LAN</a></div>"
fi

######################################################################
###  Esquema
######################################################################
if [ "$actiu" = "1" ]; then
	badge=$(fnc_web_badge ACTIVAT)
	[ "${BR[stp]}" != "0" ] && txt_stp="STP activat" || txt_stp="STP desactivat"
	info="MAC ${BR[mac]} · $txt_stp · memòria MAC ${BR[ageing]} s"
else
	badge=$(fnc_web_badge DESACTIVAT)
	info="Bridge amb VLANs (es crea en iniciar la LAN)"
fi

echo "<div class=\"card\"><div class=\"card-head\"><h3>Esquema</h3>$badge</div>"
echo "<div class=\"topo\">"

# Nivell 3: una subinterfície br0.<vid> per VLAN (porta d'enllaç del router)
echo "<div class=\"topo-capa\"><div class=\"topo-etiqueta\">Router · una interfície per VLAN</div><div class=\"topo-fila\">"
for vid in "${VLAN_VIDS[@]}"; do
	adreca="${IF_IP[$vid]:-${VLAN_GW[$vid]}}"
	cls="topo-if"
	[ "$actiu" = "1" ] && [ -z "${IF_ESTAT[$vid]}" ] && cls+=" is-off"
	[ "$actiu" != "1" ] && cls+=" is-off"
	echo "<a class=\"$cls\" href=\"lan_modificar_vlan.cgi?vid=$vid\" title=\"Editar la VLAN\">"
	echo "  <span class=\"topo-if-nom\">$(fnc_web_html "${VLAN_NOM[$vid]}")</span>"
	echo "  <span class=\"topo-if-vid\">VLAN $vid · <span class=\"mono\">br0.$vid</span></span>"
	echo "  <span class=\"mono\">$(fnc_web_html "$adreca")</span>"
	echo "  $(fnc_lan_ports_mini "$vid")"
	echo "</a>"
done
echo "</div></div>"

# El bridge
[ "$actiu" = "1" ] && cls_bus="topo-bus" || cls_bus="topo-bus is-off"
echo "<div class=\"$cls_bus\"><span class=\"topo-bus-nom\">br0</span><span class=\"topo-bus-info\">$(fnc_web_html "$info")</span></div>"

# Nivell 2: els ports
echo "<div class=\"topo-capa\"><div class=\"topo-fila topo-ports\">"
for p in "${PORT_IFACES[@]}"; do
	if [ "${PORT_ROL[$p]}" = "wan" ]; then
		fnc_lan_port a "$p" W "WAN · fora" "href=\"/jsbach/wan/wan-configurar.cgi\"" ""
		continue
	fi
	configurat=0
	{ [ "${PORT_UNTAG[$p]}" != "0" ] || [ "${PORT_TAGS[$p]}" != "0" ]; } && configurat=1
	if [ "$actiu" = "1" ]; then
		case "${MEMBRE[$p]}" in
		forwarding) estat=F; text="Forwarding" ;;
		listening|learning|blocking) estat=B; text="${MEMBRE[$p]^}" ;;
		disabled) estat=D; text="Sense enllaç" ;;
		*) estat=O; text="Fora" ;;
		esac
	else
		[ "$configurat" = "1" ] && { estat=D; text="Aturat"; } || { estat=O; text="Fora"; }
	fi
	fnc_lan_port a "$p" "$estat" "$text" "href=\"lan_modificar_bridge.cgi?interface=$(fnc_web_html "$p")\"" ""
done
echo "</div></div>"
echo "</div>"

cat <<'EOM'
<div class="legend">
  <span><i class="is-F"></i>Forwarding (passa trànsit)</span>
  <span><i class="is-B"></i>Listening / Learning / Blocking (STP)</span>
  <span><i class="is-D"></i>Al bridge, sense enllaç</span>
  <span><i class="is-O"></i>Fora del bridge (sense VLANs)</span>
  <span><i class="is-W"></i>WAN</span>
</div>
<p class="muted">Un port entra al bridge quan té alguna VLAN assignada (LAN → Ports). Fes clic a un port o a una VLAN per editar-los.</p>
</div>
EOM

######################################################################
###  Configuració
######################################################################
stp_on=""; stp_off=" checked"
[ "$stp" = "1" ] && { stp_on=" checked"; stp_off=""; }

cat <<EOM
<div class="card"><h3>Configuració</h3>
<form method="post" action="lan_bridge.cgi">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <label>Spanning Tree (STP)</label>
  <div class="seg">
    <input type="radio" id="stp0" name="stp" value="0"$stp_off><label class="seg-N" for="stp0">Desactivat</label>
    <input type="radio" id="stp1" name="stp" value="1"$stp_on><label class="seg-on" for="stp1">Activat</label>
  </div>
  <div class="hint">Evita bucles si connectes diversos switches entre ells. Amb STP, un port que s'activa (cable connectat o LAN iniciada) triga uns 30 s a passar trànsit: Listening → Learning → Forwarding.</div>
  <label for="ageing">Memòria de les MAC (segons)</label>
  <input type="number" id="ageing" name="ageing" min="10" max="1000000" required value="$(fnc_web_html "$ageing")">
  <div class="hint">Temps que el bridge recorda a quin port és cada equip si no en rep trànsit (per defecte 300).</div>
</div>
<div class="form-actions"><button type="submit">Desar</button></div>
</form>
</div>
EOM

######################################################################
###  Equips connectats (taula MAC)
######################################################################
echo "<div class=\"card\"><div class=\"card-head\"><h3>Equips connectats</h3>"
if [ "$actiu" = "1" ]; then
	echo "<form method=\"post\" action=\"lan_bridge.cgi\" class=\"inline\" data-confirm=\"Buidar la taula MAC del bridge?\"><input type=\"hidden\" name=\"accio\" value=\"buidar\"><button type=\"submit\" class=\"btn btn-sm btn-danger\">Buidar taula MAC</button></form>"
fi
echo "</div>"

if [ "$actiu" != "1" ]; then
	echo "<p class=\"muted\">La LAN està aturada.</p>"
else
	files=""
	while IFS='|' read -r mac port vlan ip; do
		[ -n "$mac" ] || continue
		if [ "$vlan" != "0" ]; then
			txt_vlan=$(fnc_lan_nom_vlan "$vlan")
		else
			txt_vlan="—"
		fi
		files+="<tr><td class=\"mono\">$(fnc_web_html "$mac")</td><td class=\"mono\">$(fnc_web_html "${ip:-—}")</td>"
		files+="<td><b>${PORT_NUM[$port]:-?}</b> <span class=\"muted mono\">$(fnc_web_html "$port")</span></td>"
		files+="<td><span class=\"chip\">$(fnc_web_html "$txt_vlan")</span></td></tr>"
	done < <(fnc_jsbach lan bridge fdb | sort -t'|' -k2,2V -k3,3n)

	if [ -n "$files" ]; then
		echo "<table><thead><tr><th>MAC</th><th>IP</th><th>Port</th><th>VLAN</th></tr></thead><tbody>$files</tbody></table>"
		echo "<p class=\"muted\">Equips que el bridge ha vist enviar trànsit. La IP apareix si l'equip ha parlat amb el router.</p>"
	else
		echo "<p class=\"muted\">Encara no s'ha detectat cap equip: apareixeran quan enviïn trànsit.</p>"
	fi
fi
echo "</div>"

fnc_web_peu
