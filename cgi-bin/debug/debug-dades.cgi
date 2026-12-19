#!/bin/bash

# Datos del DEBUG-LOG para la pseudo terminal (debug.cgi los pide por fetch)
#   ?n=500           líneas del log que se leen (máximo 20000)
#   &veure=accions   solo órdenes que cambian cosas | tot (también consultas)
#   &format=text     descarga el log en texto plano

source ../../scripts/utils/web_comu

# Lleva todo lo que se ejecuta (y lo que se ha escrito): solo la cuenta admin
# (Apache también lo restringe: <LocationMatch ...debug/> Require user admin)
if [ "$REMOTE_USER" != admin ]; then
	echo "Status: 403 Forbidden"
	echo "Content-type: text/plain; charset=utf-8"
	echo ""
	echo "Solo la cuenta admin"
	exit 0
fi

n=$(fnc_web_get n)
[[ "$n" =~ ^[1-9][0-9]{0,4}$ ]] && [ "$n" -le 20000 ] || n=500
veure=$(fnc_web_get veure)
[ "$veure" = "tot" ] || veure="accions"

if [ "$(fnc_web_get format)" = "text" ]; then
	echo "Content-Type: text/plain; charset=utf-8"
	echo "Content-Disposition: attachment; filename=\"dvelazquez-debug-$(date +%Y%m%d-%H%M%S).log\""
	echo "Cache-Control: no-store"
	echo ""
	fnc_dvelazquez log mostrar "$n" "$veure"
	exit 0
fi

echo "Content-Type: text/html; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

# Cada orden (id) se muestra como un bloque, aunque sus líneas
# lleguen mezcladas con las de otras peticiones simultáneas
fnc_dvelazquez log mostrar "$n" "$veure" | awk -F'|' '
function esc(s) { gsub(/&/, "\\&amp;", s); gsub(/</, "\\&lt;", s); gsub(/>/, "\\&gt;", s); gsub(/"/, "\\&quot;", s); return s }
NF >= 6 {
	data = $1; tipus = $2; id = $3; classe = $4; extra = $5
	text = $0
	for (i = 1; i <= 5; i++) sub(/^[^|]*\|/, "", text)
	hora = substr(data, 12)
	ts = "<span class=\"t-ts\">" esc(hora) "</span>"
	if (!(id in vist) || tipus == "REQ" && (id in tancat)) {
		# Bloque nuevo (o el mismo PID reutilizado por otra orden)
		nb++; vist[id] = nb; delete tancat[id]
		blocs[nb] = ""; cls[nb] = classe; err[nb] = 0; dia[nb] = substr(data, 1, 10)
	}
	b = vist[id]
	if (tipus == "REQ") {
		linia = "<div class=\"t-req\">" ts " <span class=\"t-prompt\">dvelazquez&gt;</span> <span class=\"t-ordre\">" esc(text) "</span></div>"
	} else if (tipus == "CMD") {
		rc = (extra != "0") ? " <span class=\"t-rc\">código " esc(extra) "</span>" : ""
		linia = "<div class=\"t-cmd" (extra != "0" ? " t-ko" : "") "\">" ts " <span class=\"t-dolar\">#</span> " esc(text) rc "</div>"
	} else if (tipus == "OUT") {
		linia = "<div class=\"t-out\">" esc(text) "</div>"
	} else if (tipus == "ERR") {
		if (extra == "s") linia = "<div class=\"t-err t-sil\" title=\"Error esperado: el script lo descarta (2&gt;/dev/null)\">" esc(text) "</div>"
		else { linia = "<div class=\"t-err\">" esc(text) "</div>"; err[b] = 1 }
	} else if (tipus == "RES") {
		linia = "<div class=\"t-res\">" esc(text) "</div>"
		if (text ~ /^Error/) err[b] = 1
	} else if (tipus == "SER") {
		linia = "<div class=\"t-err t-ser\">bash: " esc(text) "</div>"; err[b] = 1
	} else if (tipus == "END") {
		ko = (extra != "0")
		linia = "<div class=\"t-end" (ko ? " t-ko" : "") "\">" ts " └ " (ko ? "terminado con código " esc(extra) : "correcto") " · " esc(text) " ms</div>"
		tancat[id] = 1
	} else next
	blocs[b] = blocs[b] linia "\n"
}
END {
	if (nb == 0) { print "<div class=\"t-buit\">El log está vacío. Haz alguna acción en la web (por ejemplo LAN → Reiniciar) y aparecerá aquí.</div>"; exit }
	for (i = 1; i <= nb; i++) {
		if (dia[i] != dia_ant) { print "<div class=\"t-dia\">── " esc(dia[i]) " ──</div>"; dia_ant = dia[i] }
		printf "<div class=\"t-bloc%s\" data-error=\"%d\">\n%s</div>\n", (cls[i] == "C" ? " t-consulta" : ""), err[i], blocs[i]
	}
}'
