#!/bin/bash

# Laboratori de proves per a WSL (o qualsevol Linux sense 6 NIC reals).
#
# Simula el PC router amb 6 "ports físics" fets amb parells veth:
#
#   wan0  <──>  isp0   (netns isp: "Internet" 203.0.113.1 amb DHCP i DNS - dnsmasq)
#   port1 <──>  eth0   (netns pc1)
#   port2 <──>  eth0   (netns pc2)
#   port3 <──>  eth0   (netns pc3)
#   port4 <──>  eth0   (netns pc4)
#   port5 <──>  eth0   (netns pc5)
#
# Els extrems wan0/port1..5 queden al namespace principal, on s'executa
# JSBach. Mai es toca la interfície real de WSL (eth0).
#
# Ús: sudo ./lab_wsl.sh crear|destruir|estat

JSBACH="${JSBACH:-/usr/local/JSBach}"
PORTS="wan0 port1 port2 port3 port4 port5"
CLIENTS="pc1 pc2 pc3 pc4 pc5"
PID_DNSMASQ="/run/jsbach-lab-dnsmasq.pid"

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
		--address=/jsbach.test/203.0.113.1 \
		--dhcp-leasefile=/run/jsbach-lab.leases --pid-file="$PID_DNSMASQ"

	# --- Clients de la LAN ---
	local i
	for i in 1 2 3 4 5; do
		ip netns add "pc$i"
		ip link add "port$i" type veth peer name eth0 netns "pc$i"
		ip -n "pc$i" link set lo up
		ip -n "pc$i" link set eth0 up
		ip link set "port$i" up
	done

	# --- JSBach: els 6 ports del laboratori són els "ports físics" ---
	if [ -f "$JSBACH/scripts/utils/variables.conf" ]; then
		sed -i "s/^INTERFICIES_FISIQUES=.*/INTERFICIES_FISIQUES=\"$PORTS\"/" "$JSBACH/scripts/utils/variables.conf"
		echo "INTERFICIES_FISIQUES=\"$PORTS\" a $JSBACH/scripts/utils/variables.conf"
	fi

	echo "Laboratori creat:"
	fnc_estat
}

fnc_destruir() {
	[ -f "$PID_DNSMASQ" ] && kill "$(cat "$PID_DNSMASQ")" 2>/dev/null
	rm -f "$PID_DNSMASQ" /run/jsbach-lab.leases

	local ns p
	for ns in isp $CLIENTS; do
		ip netns del "$ns" 2>/dev/null
	done
	# En esborrar els namespaces desapareixen també els parells veth
	for p in $PORTS; do
		ip link del "$p" 2>/dev/null
	done

	if [ -f "$JSBACH/scripts/utils/variables.conf" ]; then
		sed -i 's/^INTERFICIES_FISIQUES=.*/INTERFICIES_FISIQUES=""/' "$JSBACH/scripts/utils/variables.conf"
	fi
	echo "Laboratori esborrat"
}

fnc_estat() {
	ip -br link show | grep -E "^(wan0|port[1-5]|br0)" || echo "(cap port del laboratori)"
	echo "Namespaces: $(ip netns list | awk '{print $1}' | tr '\n' ' ')"
}

if [[ "$EUID" -ne 0 ]]; then
	echo "Aquest script s'ha d'executar com a root" >&2
	exit 1
fi

case "$1" in
crear) fnc_destruir >/dev/null 2>&1; fnc_crear ;;
destruir) fnc_destruir ;;
estat) fnc_estat ;;
*) echo "Ús: $0 crear|destruir|estat" ;;
esac
