#!/bin/bash

source ../../scripts/utils/web_lan

MISSATGE=""
ERROR=""

######################################################################
###  Desar (POST)
######################################################################

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	mode=$(fnc_web_camp mode)
	int=$(fnc_web_camp int)
	ip=$(fnc_web_camp ip)
	pe=$(fnc_web_camp pe)
	dns=$(fnc_web_camp dns)

	if ! fnc_web_mateix_origen; then
		ERROR="Petició rebutjada: origen no vàlid."
	elif [ -z "$int" ]; then
		ERROR="Tria el port WAN."
	else
		case "$mode" in
		dhcp) resposta=$(fnc_jsbach wan configurar guardar dhcp "$int") ;;
		manual) resposta=$(fnc_jsbach wan configurar guardar manual "$int" "$ip" "$pe" "$dns") ;;
		*) resposta="Error: mode no vàlid" ;;
		esac
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		else
			MISSATGE="Configuració desada. Atura i torna a iniciar la WAN perquè s'apliqui."
		fi
	fi
fi

######################################################################
###  Configuració actual
######################################################################

fnc_lan_carregar
read -r conf_mode conf_int conf_ip conf_pe conf_dns <<< "$(fnc_jsbach wan configurar mostrar parametres)"

# Si hi ha hagut un error, es mantenen els valors que s'han enviat
if [ -n "$ERROR" ]; then
	conf_mode="$mode"; conf_int="$int"; conf_ip="$ip"; conf_pe="$pe"; conf_dns="$dns"
fi

fnc_web_capcalera "Configuració de la WAN"
fnc_web_titol "Configuració de la WAN" "Port i adreçament de la connexió a Internet"
[ -n "$MISSATGE" ] && fnc_web_ok "$MISSATGE"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

check_dhcp=""
check_manual=""
if [ "$conf_mode" = "manual" ]; then
	check_manual="checked"
else
	check_dhcp="checked"
fi

echo "<form method=\"POST\" action=\"wan-configurar.cgi\" autocomplete=\"off\">"

# --- Port WAN ---
echo "<div class=\"card\">"
echo "  <div class=\"card-head\"><h3>Port WAN</h3><span class=\"muted\">Fes clic al port connectat a Internet</span></div>"
echo "  <div class=\"faceplate\" data-editor=\"wan\">"
for p in "${PORT_IFACES[@]}"; do
	if [ "$p" = "$conf_int" ]; then
		fnc_lan_port button "$p" W "WAN" "" "is-sel"
	else
		fnc_lan_port button "$p" N " "
	fi
done
echo "  </div>"
echo "  <input type=\"hidden\" id=\"wan-int\" name=\"int\" value=\"$(fnc_web_html "$conf_int")\">"
echo "  <p class=\"muted\" style=\"margin:0\">El port WAN queda fora del bridge LAN encara que tingui VLANs configurades.</p>"
echo "</div>"

# --- Adreçament ---
/bin/cat <<EOM
<div class="card">
  <h3>Adreçament</h3>
  <div class="form-grid">
    <label>Mode</label>
    <div class="seg">
      <input type="radio" id="mode-dhcp" name="mode" value="dhcp" $check_dhcp><label class="seg-on" for="mode-dhcp">DHCP</label>
      <input type="radio" id="mode-manual" name="mode" value="manual" $check_manual><label class="seg-on" for="mode-manual">Manual</label>
    </div>
  </div>
  <div class="form-grid" id="seccio-manual">
    <label for="ip">Adreça IP (CIDR)</label>
    <input type="text" id="ip" name="ip" value="$(fnc_web_html "$conf_ip")" pattern="$PATRO_CIDR" placeholder="192.168.1.10/24">
    <label for="pe">Porta d'enllaç</label>
    <input type="text" id="pe" name="pe" value="$(fnc_web_html "$conf_pe")" pattern="$PATRO_IP" placeholder="192.168.1.1">
    <label for="dns">Servidor DNS</label>
    <input type="text" id="dns" name="dns" value="$(fnc_web_html "$conf_dns")" pattern="$PATRO_IP" placeholder="1.1.1.1">
  </div>
</div>

<div class="form-actions">
  <button type="submit">Desar</button>
  <a class="btn" href="wan.cgi?comand=estat">Cancel·lar</a>
</div>
</form>
EOM

fnc_web_peu
