#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Crear Nova VLAN</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

echo "<h2>Crear Nova VLAN</h2>"

# El formulari apunta a lan.cgi amb les opcions de guardar
echo "<form method=\"GET\" action=\"lan.cgi\">"
echo "<input type=\"hidden\" name=\"comand\" value=\"configurar\">"
echo "<input type=\"hidden\" name=\"opcio\" value=\"guardar\">"

echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>VID (ID de VLAN)</th>"
echo "  <td><input type=\"text\" name=\"vid\" placeholder=\"Ex: 10\" required></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>Nom</th>"
echo "  <td><input type=\"text\" name=\"nom\" placeholder=\"Ex: Guest\" required></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>IP Xarxa</th>"
echo "  <td><input type=\"text\" name=\"ip_xarxa\" placeholder=\"Ex: 10.0.10.0/24\" required></td>"
echo "</tr>"
echo "<tr>"
echo "  <th>IP Porta d'Enllaç</th>"
echo "  <td><input type=\"text\" name=\"ip_gateway\" placeholder=\"Ex: 10.0.10.1/24\" required></td>"
echo "</tr>"
echo "</table>"
echo "<br>"
echo "<button type=\"submit\">Guardar Nova VLAN</button>"
echo "</form>"

echo "<br><a href=\"lan_configurar_vlan.cgi\"><button>Tornar enrere</button></a>"

echo "</body>"
echo "</html>"
