#!/bin/bash

# Firewall → Resumen: motor (nftables), tablas cargadas y reglas activas.
# De momento solo consulta: no cambia nada del cortafuegos

source ../../scripts/utils/web_comu

h() { fnc_web_html "$1"; }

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
fnc_web_titol "Firewall" "Cortafuegos del router con nftables. De momento esta página solo consulta: muestra el motor, las tablas y las reglas que hay cargadas en el kernel."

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
	echo "<div class=\"stat-row\"><span class=\"muted\">Tabla de DVelázquez</span><b class=\"mono\">inet dvelazquez · $([ "${E[taula]}" = 1 ] && echo "cargada" || echo "sin crear todavía")</b></div>"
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
