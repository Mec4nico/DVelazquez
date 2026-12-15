#!/bin/bash

# Monitor → Tráfico: datos para las gráficas (monitor_trafic.cgi los pide por fetch)
#   ?ara=1          velocidad ahora (por VLAN y por equipo)
#   ?p=1h|24h|7d    series de Internet, de cada VLAN y de los equipos que más usan
# Solo lectura (GET): texto plano, una línea por dato (clave|valores)

source ../../scripts/utils/web_comu

echo "Content-Type: text/plain; charset=utf-8"
echo "Cache-Control: no-store"
echo "X-Content-Type-Options: nosniff"

if [ "$REQUEST_METHOD" != "GET" ]; then
	echo "Status: 405 Method Not Allowed"
	echo ""
	echo "Error: solo GET"
	exit 0
fi

p=$(fnc_web_get p)
if [ "$(fnc_web_get ara)" = 1 ]; then
	echo ""
	fnc_dvelazquez monitor trafic ara
elif [[ "$p" =~ ^(1h|24h|7d)$ ]]; then
	echo ""
	fnc_dvelazquez monitor trafic dades "$p" 10
else
	echo "Status: 400 Bad Request"
	echo ""
	echo "Error: falta ara=1 o p=1h|24h|7d"
fi
