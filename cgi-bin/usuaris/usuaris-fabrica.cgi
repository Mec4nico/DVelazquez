#!/bin/bash

# Configuración de fábrica: solo la cuenta admin (Apache también lo restringe).
# Muestra qué haría en este PC (primer puerto = WAN, VLANs Admins, Usuarios,
# SCADA y Camaras, un puerto para cada una) y la aplica si se confirma

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Configuración de fábrica"
fnc_web_titol "Configuración de fábrica" "Vuelve a la configuración inicial del router, preparada según los puertos de este PC"

if [ "$USUARI_ACTUAL" != "$USUARI_ADMIN" ]; then
	fnc_web_error "Solo la cuenta $USUARI_ADMIN puede volver a la configuración de fábrica."
	fnc_web_peu
	exit 0
fi

RESULTAT=""
if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petición rechazada: origen no válido."
	elif [ "$(fnc_web_camp accio)" != "aplicar" ]; then
		fnc_web_error "Acción desconocida."
	elif [ "$(fnc_web_camp confirmacio)" != "1" ]; then
		fnc_web_error "Marca la casilla de confirmación: no se ha cambiado nada."
	elif ! fnc_usuari_verifica "$USUARI_ADMIN" "$(fnc_web_camp contrasenya)"; then
		# Se vuelve a pedir la contraseña: una sesión robada o abierta no basta
		fnc_web_error "La contraseña de $USUARI_ADMIN no es correcta: no se ha cambiado nada."
	else
		RESULTAT=$(fnc_dvelazquez config fabrica aplicar)
	fi
fi

if [ -n "$RESULTAT" ]; then
	if grep -q "^OK" <<< "$RESULTAT"; then
		ok=$(grep '^OK' <<< "$RESULTAT" | sed 's/^OK //')
		echo "<div class=\"msg-ok\">$(fnc_web_html "$ok")</div>"
	else
		echo "<div class=\"msg-error\">No se ha podido aplicar la configuración de fábrica.</div>"
	fi
	echo "<div class=\"card\"><h3>Resultado</h3><pre class=\"registre\">$(fnc_web_html "$RESULTAT")</pre>"
	echo "<p class=\"muted\">Si estabas conectado por otro puerto, conéctate ahora al puerto de la VLAN <b>Admins</b> (red 10.0.1.0/24, el router es <span class=\"mono\">10.0.1.1</span>; el DHCP te da una IP).</p></div>"
	fnc_web_peu
	exit 0
fi

PLA=$(fnc_dvelazquez config fabrica pla)
echo "<div class=\"card\"><h3>Qué se hará en este PC</h3>"
if grep -q "^Error" <<< "$PLA"; then
	echo "<div class=\"msg-error\">$(fnc_web_html "$(grep '^Error' <<< "$PLA" | sed 's/^Error: //')")</div></div>"
	fnc_web_peu
	exit 0
fi
echo "<ul class=\"fabrica-pla\">"
grep -v '^Aviso' <<< "$PLA" | while read -r l; do echo "<li class=\"mono\">$(fnc_web_html "$l")</li>"; done
echo "</ul>"
grep '^Aviso' <<< "$PLA" | while read -r l; do fnc_web_avis "${l#Aviso: }"; done
cat << 'EOM'
<p>VLANs, todas en el bridge <span class="mono">br0</span> y con servidor DHCP (rango .100 - .200):</p>
<table><thead><tr><th>VLAN</th><th>VID</th><th>Red</th><th>Router</th></tr></thead><tbody>
<tr><td><b>Admins</b></td><td>1</td><td class="mono">10.0.1.0/24</td><td class="mono">10.0.1.1</td></tr>
<tr><td><b>Usuarios</b></td><td>10</td><td class="mono">10.0.10.0/24</td><td class="mono">10.0.10.1</td></tr>
<tr><td><b>SCADA</b></td><td>2</td><td class="mono">10.0.2.0/24</td><td class="mono">10.0.2.1</td></tr>
<tr><td><b>Camaras</b></td><td>3</td><td class="mono">10.0.3.0/24</td><td class="mono">10.0.3.1</td></tr>
</tbody></table>
<p class="muted">El primer puerto es la WAN (Internet por DHCP). Los demás, uno por VLAN y sin etiquetar, en este orden: Admins siempre tiene puerto, y los que sobran van a Usuarios. Arrancan WAN, LAN y ENRUTAR, y queda guardada como configuración de arranque. Antes se pasa el diagnóstico y se repara lo que se pueda. Los usuarios de la web y el certificado no cambian.</p>
</div>
<div class="card"><h3>Aplicar</h3>
<div class="msg-avis">Se pierde la configuración actual (VLANs, puertos, WAN, DHCP, bridge, TFTP y VPN con sus clientes) y el router se reinicia: la conexión se corta unos segundos. Si quieres conservarla, descárgala antes (GESTIÓN → TFTP).</div>
<form method="post" action="usuaris-fabrica.cgi" data-confirm="¿Volver a la configuración de fábrica? Se pierde la configuración actual.">
<input type="hidden" name="accio" value="aplicar">
<label style="display:flex;gap:8px;align-items:center;margin:12px 0"><input type="checkbox" name="confirmacio" value="1" required> Entiendo que se pierde la configuración actual</label>
<label for="contrasenya-f">Contraseña de admin</label>
<input type="password" id="contrasenya-f" name="contrasenya" autocomplete="current-password" required>
<button type="submit" class="btn-danger">Aplicar la configuración de fábrica</button>
</form></div>
EOM

fnc_web_peu
