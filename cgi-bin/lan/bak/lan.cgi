#!/bin/bash


echo "Content-type: text/html; charset=utf-8"
echo ""

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Respostes LAN</title>"

cat ../utils/styles.css

echo "</head>"
echo "<body>"

comand=$(echo "$QUERY_STRING" | sed -n 's/^.*comand=\([^&]*\).*$/\1/p')

case $comand in	
    	iniciar|aturar|estat)
    		echo "<h2>LAN $comand </h2>"
		echo "<pre>$(echo "lan $comand"|nc 127.0.0.1 1234)</pre>"
		;;
	configurar)
		# Recollim si estem configurant 'vlan' o 'bridge'
		tipus=$(echo "$QUERY_STRING" | sed -n 's/^.*tipus=\([^&]*\).*$/\1/p')
		# Si no ve informat per un paràmetre 'tipus', mirem si ve per 'opcio' per compatibilitat prèvia, 
		# o assumim 'vlan' per defecte si ve del formulari antic de vlan.
		# Però per fer-ho robust amb l'esquema del script 'lan', esperarem 'tipus=vlan' o 'tipus=bridge'.
		
		# Si el teu formulari envia directament 'tipus' (ex: tipus=vlan o tipus=bridge), 
		# l'opcio serà la subacció (guardar, modificar, esborrar)
		
		opcio=$(echo "$QUERY_STRING" | sed -n 's/^.*opcio=\([^&]*\).*$/\1/p')		
		
		# Per si vols compatibilitat total amb l'estructura: lan configurar [vlan|bridge] [accio]
		# Podem determinar el tipus segons d'on vingui o afegint un camp hidden al formulari.
		# Suposarem que a partir d'ara passarem 'tipus=vlan' o 'tipus=bridge' als formularis.
		
		# Si no ve el paràmetres 'tipus', per defecte assumim 'vlan' per no trencar el que ja funciona:
		[ -z "$tipus" ] && tipus="vlan"

		case "$tipus" in
			vlan)
				case $opcio in			
					guardar)
						vid=$(echo "$QUERY_STRING" | sed -n 's/^.*vid=\([^&]*\).*$/\1/p')
						nom=$(echo "$QUERY_STRING" | sed -n 's/^.*nom=\([^&]*\).*$/\1/p' | sed 's/%20/ /g' | sed 's/%2F/\//g')
						ip_xarxa=$(echo "$QUERY_STRING" | sed -n 's/^.*ip_xarxa=\([^&]*\).*$/\1/p' | sed 's/%2F/\//g')
						ip_gateway=$(echo "$QUERY_STRING" | sed -n 's/^.*ip_gateway=\([^&]*\).*$/\1/p' | sed 's/%2F/\//g')
						
						echo "<h2>Creació de nova VLAN $vid ($nom)</h2>"
						echo "<pre>$(echo "lan configurar vlan guardar $vid $nom $ip_xarxa $ip_gateway" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_vlan.cgi\">Tornar a la configuració de VLANs</a>"
					;;
					modificar)
						vid=$(echo "$QUERY_STRING" | sed -n 's/^.*vid=\([^&]*\).*$/\1/p')
						nom=$(echo "$QUERY_STRING" | sed -n 's/^.*nom=\([^&]*\).*$/\1/p' | sed 's/%20/ /g' | sed 's/%2F/\//g')
						ip_xarxa=$(echo "$QUERY_STRING" | sed -n 's/^.*ip_xarxa=\([^&]*\).*$/\1/p' | sed 's/%2F/\//g')
						ip_gateway=$(echo "$QUERY_STRING" | sed -n 's/^.*ip_gateway=\([^&]*\).*$/\1/p' | sed 's/%2F/\//g')
						
						echo "<h2>Modificació de VLAN $vid</h2>"
						echo "<pre>$(echo "lan configurar vlan modificar $vid $nom $ip_xarxa $ip_gateway" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_vlan.cgi\">Tornar a la configuració de VLANs</a>"
					;;
					esborrar)
						vid=$(echo "$QUERY_STRING" | sed -n 's/^.*vid=\([^&]*\).*$/\1/p')
						
						echo "<h2>Esborrar VLAN $vid</h2>"
						echo "<pre>$(echo "lan configurar vlan esborrar $vid" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_vlan.cgi\">Tornar a la configuració de VLANs</a>"
					;;
				esac
				;;
			bridge)
				case $opcio in
					guardar)
						interface=$(echo "$QUERY_STRING" | sed -n 's/^.*interface=\([^&]*\).*$/\1/p')
						vlan_untag=$(echo "$QUERY_STRING" | sed -n 's/^.*vlan_untag=\([^&]*\).*$/\1/p')
						vlans_tag=$(echo "$QUERY_STRING" | sed -n 's/^.*vlans_tag=\([^&]*\).*$/\1/p' | sed 's/%2C/,/g')
						
						echo "<h2>Guardar Port Bridge: $interface</h2>"
						echo "<pre>$(echo "lan configurar bridge guardar $interface $vlan_untag $vlans_tag" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_bridge.cgi\">Tornar a la configuració de Bridge</a>"
					;;
					modificar)
						interface=$(echo "$QUERY_STRING" | sed -n 's/^.*interface=\([^&]*\).*$/\1/p')
						vlan_untag=$(echo "$QUERY_STRING" | sed -n 's/^.*vlan_untag=\([^&]*\).*$/\1/p')
						vlans_tag=$(echo "$QUERY_STRING" | sed -n 's/^.*vlans_tag=\([^&]*\).*$/\1/p' | sed 's/%2C/,/g')
						
						echo "<h2>Modificar Port Bridge: $interface</h2>"
						echo "<pre>$(echo "lan configurar bridge modificar $interface $vlan_untag $vlans_tag" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_bridge.cgi\">Tornar a la configuració de Bridge</a>"
					;;
					esborrar)
						interface=$(echo "$QUERY_STRING" | sed -n 's/^.*interface=\([^&]*\).*$/\1/p')
						
						echo "<h2>Esborrar Port Bridge: $interface</h2>"
						echo "<pre>$(echo "lan configurar bridge esborrar $interface" | nc 127.0.0.1 1234)</pre>"
						echo "<br><a href=\"lan_configurar_bridge.cgi\">Tornar a la configuració de Bridge</a>"
					;;
				esac
				;;
		esac
		;;
esac

echo "</body>"
echo "</html>"
