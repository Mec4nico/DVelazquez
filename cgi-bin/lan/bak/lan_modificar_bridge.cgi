#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

QUERY="${QUERY_STRING}"

get_param() {
    echo "$1" | sed -n 's/^.*&*'$2'=\([^&]*\).*$/\1/p' | sed 's/%2C/,/g'
}

iface_get=$(get_param "$QUERY" "interface")

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Modificar Port Bridge</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

# Obtenim les dades actuals del bridge
linia_bridge=$(echo "lan configurar bridge mostrar tot" | nc 127.0.0.1 1234 | grep "^$iface_get|")
IFS='|' read -r interface vlan_untag vlans_tag <<< "$linia_bridge"

echo "<h2>Modificar Port Bridge: $iface_get</h2>"

echo "<form method=\"GET\" action=\"lan.cgi\">"
echo "<input type=\"hidden\" name=\"comand\" value=\"configurar\">"
echo "<input type=\"hidden\" name=\"tipus\" value=\"bridge\">"
echo "<input type=\"hidden\" name=\"opcio\" value=\"modificar\">"
echo "<input type=\"hidden\" name=\"interface\" value=\"$iface_get\">"

echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>Interfície</th>"
echo "  <td><strong>$iface_get</strong> (No editable)</td>"
echo "</tr>"
echo "<tr>"
echo "  <th>VLAN Untagged</th>"
echo "  <td><input type=\"text\" name=\"vlan_untag\" value=\"$vlan_untag\" required></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>VLANs Tagged</th>"
echo "  <td><input type=\"text\" name=\"vlans_tag\" value=\"$vlans_tag\" required></td>"
echo "</tr>"
echo "</table>"
echo "<br>"
echo "<button type=\"submit\">Aplicar canvis</button>"
echo "</form>"

echo "<br><a href=\"lan_configurar_bridge.cgi\">Tornar enrere</a>"

echo "</body>"
echo "</html>"
