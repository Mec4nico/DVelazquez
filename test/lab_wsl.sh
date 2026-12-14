#!/bin/bash

# Laboratorio de pruebas para WSL (o cualquier Linux sin 6 NIC reales).
#
# Simula el PC router con 6 "puertos físicos" hechos con pares veth:
#
#   wan0  <──>  isp0   (netns isp: "Internet" 203.0.113.1 con DHCP y DNS - dnsmasq)
#   port1 <──>  eth0   (netns pc1)
#   port2 <──>  eth0   (netns pc2)
#   port3 <──>  eth0   (netns pc3)
#   port4 <──>  eth0   (netns pc4)
#   port5 <──>  eth0   (netns pc5)
#
# Los extremos wan0/port1..5 quedan en el namespace principal, donde se ejecuta
# DVelázquez. Nunca se toca la interfaz real de WSL (eth0).
#
# Uso: sudo ./lab_wsl.sh crear|destruir|estat

DVELAZQUEZ="${DVELAZQUEZ:-/usr/local/DVelazquez}"
PORTS="wan0 port1 port2 port3 port4 port5"
CLIENTS="pc1 pc2 pc3 pc4 pc5"
PID_DNSMASQ="/run/dvelazquez-lab-dnsmasq.pid"

fnc_crear() {
	modprobe bridge 2>/dev/null
	modprobe 8021q 2>/dev/null

	# --- "Internet" (ISP) ---
	ip netns add isp
	ip link add wan0 type veth peer name isp0 netns isp
	ip -n isp addr add 203.0.113.1/24 dev isp0
	ip -n isp link set lo up
	ip -n isp link set isp0 up
	ip link set wan0 up
	ip netns exec isp dnsmasq --no-resolv --no-hosts --bind-interfaces --interface=isp0 --dhcp-authoritative \
		--dhcp-range=203.0.113.100,203.0.113.150,255.255.255.0,1h \
		--dhcp-option=3,203.0.113.1 --dhcp-option=6,203.0.113.1 \
		--address=/dvelazquez.test/203.0.113.1 \
		--dhcp-leasefile=/run/dvelazquez-lab.leases --pid-file="$PID_DNSMASQ"

	# --- Clientes de la LAN ---
	local i
	for i in 1 2 3 4 5; do
		ip netns add "pc$i"
		ip link add "port$i" type veth peer name eth0 netns "pc$i"
		ip -n "pc$i" link set lo up
		ip -n "pc$i" link set eth0 up
		ip link set "port$i" up
	done

	# --- DVelázquez: los 6 puertos del laboratorio son los "puertos físicos" ---
	if [ -f "$DVELAZQUEZ/scripts/utils/variables.conf" ]; then
		sed -i "s/^INTERFICIES_FISIQUES=.*/INTERFICIES_FISIQUES=\"$PORTS\"/" "$DVELAZQUEZ/scripts/utils/variables.conf"
		echo "INTERFICIES_FISIQUES=\"$PORTS\" en $DVELAZQUEZ/scripts/utils/variables.conf"
	fi

	echo "Laboratorio creado:"
	fnc_estat
}

fnc_destruir() {
	[ -f "$PID_DNSMASQ" ] && kill "$(cat "$PID_DNSMASQ")" 2>/dev/null
	rm -f "$PID_DNSMASQ" /run/dvelazquez-lab.leases

	local ns p
	for ns in isp $CLIENTS; do
		ip netns del "$ns" 2>/dev/null
	done
	# Al borrar los namespaces desaparecen también los pares veth
	for p in $PORTS; do
		ip link del "$p" 2>/dev/null
	done

	if [ -f "$DVELAZQUEZ/scripts/utils/variables.conf" ]; then
		sed -i 's/^INTERFICIES_FISIQUES=.*/INTERFICIES_FISIQUES=""/' "$DVELAZQUEZ/scripts/utils/variables.conf"
	fi
	echo "Laboratorio borrado"
}

fnc_estat() {
	ip -br link show | grep -E "^(wan0|port[1-5]|br[0-9])" || echo "(ningún puerto del laboratorio)"
	echo "Namespaces: $(ip netns list | awk '{print $1}' | tr '\n' ' ')"
}

if [[ "$EUID" -ne 0 ]]; then
	echo "Este script se debe ejecutar como root" >&2
	exit 1
fi

case "$1" in
crear) fnc_destruir >/dev/null 2>&1; fnc_crear ;;
destruir) fnc_destruir ;;
estat) fnc_estat ;;
*) echo "Uso: $0 crear|destruir|estat" ;;
esac
