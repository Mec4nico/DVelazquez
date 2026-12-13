#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Afegir Nova Interfície al Bridge</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

echo "<h2>Afegir Nova Interfície al Bridge</h2>"

echo "<form method=\"GET\" action=\"lan.cgi\">"
echo "<input type=\"hidden\" name=\"comand\" value=\"configurar\">"
echo "<input type=\"hidden\" name=\"tipus\" value=\"bridge\">"
echo "<input type=\"hidden\" name=\"opcio\" value=\"guardar\">"

echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>Seleccionar Interfície Lliure</th>"
echo "  <td>"
echo "      <select name=\"interface\" required>"
echo "          <option value=\"\">-- Tria una interfície --</option>"


# Obtenim la llista d'interfícies lliures des del dimoni
interfaces_lliures=$(echo "lan configurar bridge mostrar interfaces" | nc 127.0.0.1 1234)
while read -r iface; do
    if [ -n "$iface" ]; then
        echo "          <option value=\"$iface\">$iface</option>"
    fi
done <<< "$interfaces_lliures"

echo "      </select>"
echo "  </td>"
echo "</tr>"
echo "<tr>"
echo "  <th>VLAN Untagged (ex: 1 o 0)</th>"
echo "  <td><input type=\"text\" name=\"vlan_untag\" value=\"0\" required></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>VLANs Tagged (ex: 10,20 o 0)</th>"
echo "  <td><input type=\"text\" name=\"vlans_tag\" value=\"0\" required></td>"
echo "</tr>"
echo "</table>"
echo "<br>"
echo "<button type=\"submit\">Guardar Interfície</button>"
echo "</form>"

echo "<br><a href=\"lan_configurar_bridge.cgi\">Tornar enrere</a>"

echo "</body>"
echo "</html>"
