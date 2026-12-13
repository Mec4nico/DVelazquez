#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Configuració de VLANs</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

echo "<h2>Configuració de VLANs</h2>"

echo "<br><a href=\"lan_nova_vlan.cgi\"><button> Crear Nova VLAN</button></a><br><br>"
echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>Nom</th>"
echo "  <th>VID</th>"
echo "  <th>IP Xarxa</th>"
echo "  <th>IP Porta d'Enllaç</th>"
echo "  <th>Accions</th>"
echo "</tr>"

# Demanem les dades al dimoni a través de netcat
output=$(echo "lan configurar vlan mostrar" | nc 127.0.0.1 1234)

# Llegim la sortida línia a línia (separada per '|')
while IFS='|' read -r nom vid ip_xarxa ip_gateway; do
    if [ -n "$vid" ]; then
        echo "<tr>"
        echo "  <td>$nom</td>"
        echo "  <td>$vid</td>"
        echo "  <td>$ip_xarxa</td>"
        echo "  <td>$ip_gateway</td>"
        echo "  <td>"
        echo "      <a href=\"lan_modificar_vlan.cgi?vid=$vid\"><button>Modificar</button></a>"
        # Condició per evitar eliminar la VLAN 1 i 2
        if [ "$vid" -gt 2 ]; then
            echo "  <a href=\"lan.cgi?comand=configurar&opcio=esborrar&vid=$vid\" onclick=\"return confirm('Estàs segur que vols eliminar la VLAN $vid?');\"><button>Eliminar</button></a>"
        else
            echo "  <span style=\"font-size: 0.8em; color: gray;\">(Protegida)</span>"
        fi
        echo "  </td>"
        echo "</tr>"
    fi
done <<< "$output"

echo "</table>"

echo "<br><a href=\"lan_configurar_vlan.cgi\"><button>Actualitzar</button></a>"

echo "</body>"
echo "</html>"
