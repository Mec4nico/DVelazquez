#!/bin/bash

echo "Content-type: text/html; charset=utf-8"
echo ""

echo "<html>"
echo "<head>"
echo "    <meta charset=\"utf-8\">"
echo "    <title>Configuració de Bridge Ports</title>"
cat ../utils/styles.css
echo "</head>"
echo "<body>"

echo "<h2>Configuració de Bridge Ports</h2>"

# Botó per afegir una nova interfície al bridge
echo "<a href=\"lan_nou_bridge.cgi\"><button> Afegir Nova Interfície</button></a><br><br>"

echo "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">"
echo "<tr>"
echo "  <th>Interfície</th>"
echo "  <th>VLAN Untagged</th>"
echo "  <th>VLANs Tagged</th>"
echo "  <th>Accions</th>"
echo "</tr>"

# Demanem les dades al dimoni a través de netcat
output=$(echo "lan configurar bridge mostrar tot" | nc 127.0.0.1 1234)

# Llegim la sortida línia a línia (separada per '|')
while IFS='|' read -r interface vlan_untag vlans_tag; do
    if [ -n "$interface" ]; then
        echo "<tr>"
        echo "  <td>$interface</td>"
        echo "  <td>$vlan_untag</td>"
        echo "  <td>$vlans_tag</td>"
        echo "  <td>"
        echo "      <a href=\"lan_modificar_bridge.cgi?interface=$interface\"><button>Modificar</button></a>"
        echo "      <a href=\"lan.cgi?comand=configurar&tipus=bridge&opcio=esborrar&interface=$interface\" onclick=\"return confirm('Estàs segur que vols eliminar la interfície $interface del bridge?');\"><button>Eliminar</button></a>"
        echo "  </td>"
        echo "</tr>"
    fi
done <<< "$output"

echo "</table>"

echo "<br><a href=\"lan_configurar_bridge.cgi\"><button>Actualitzar</button></a>"

echo "</body>"
echo "</html>"
