#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

# Llegir la QUERY_STRING
QUERY="${QUERY_STRING}"

# Funció per extreure paràmetres de la URL
get_param() {
    echo "$1" | sed -n 's/^.*&*'$2'=\([^&]*\).*$/\1/p' | sed 's/%2F/\//g' | sed 's/%20/ /g'
}

vid_get=$(get_param "$QUERY" "vid")

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Modificar VLAN</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

# Demanem les dades de la VLAN concreta al dimoni a través de netcat
linia_vlan=$(echo "lan configurar vlan mostrar" | nc 127.0.0.1 1234 | grep "|$vid_get|")

IFS='|' read -r nom vid ip_xarxa ip_gateway <<< "$linia_vlan"

echo "<h2>Modificar VLAN: $vid_get</h2>"
# El formulari ara apunta directament a lan.cgi
echo "<form method=\"GET\" action=\"lan.cgi\">"
echo "<input type=\"hidden\" name=\"comand\" value=\"configurar\">"
echo "<input type=\"hidden\" name=\"opcio\" value=\"modificar\">"
echo "<input type=\"hidden\" name=\"vid\" value=\"$vid_get\">"

echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>Nom</th>"
echo "  <td><input type=\"text\" name=\"nom\" value=\"$nom\"></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>VID</th>"
echo "  <td><strong>$vid_get</strong> (No editable)</td>"
echo "</tr>"
echo "<tr>"
echo "  <th>IP Xarxa</th>"
echo "  <td><input type=\"text\" name=\"ip_xarxa\" value=\"$ip_xarxa\"></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>IP Porta d'Enllaç</th>"
echo "  <td><input type=\"text\" name=\"ip_gateway\" value=\"$ip_gateway\"></td>"
echo "</tr>"
echo "</table>"
echo "<br>"
echo "<button type=\"submit\">Aplicar canvis</button>"
echo "</form>"

echo "<br><a href=\"lan_configurar_vlan.cgi\">Tornar a la llista de VLANs</a>"

echo "</body>"
echo "</html>"
