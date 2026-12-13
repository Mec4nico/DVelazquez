#!/bin/bash

# Dades del DEBUG-LOG per a la pseudo terminal (debug.cgi les demana per fetch)
#   ?n=500           línies del log que es llegeixen (màxim 20000)
#   &veure=accions   només ordres que canvien coses | tot (també consultes)
#   &format=text     descarrega el log en text pla

source ../../scripts/utils/web_comu

n=$(fnc_web_get n)
[[ "$n" =~ ^[1-9][0-9]{0,4}$ ]] && [ "$n" -le 20000 ] || n=500
veure=$(fnc_web_get veure)
[ "$veure" = "tot" ] || veure="accions"

if [ "$(fnc_web_get format)" = "text" ]; then
	echo "Content-Type: text/plain; charset=utf-8"
	echo "Content-Disposition: attachment; filename=\"jsbach-debug-$(date +%Y%m%d-%H%M%S).log\""
	echo "Cache-Control: no-store"
	echo ""
	fnc_jsbach log mostrar "$n" "$veure"
	exit 0
fi

echo "Content-Type: text/html; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

# Cada ordre (id) es mostra com un bloc, encara que les seves línies
# arribin barrejades amb les d'altres peticions simultànies
fnc_jsbach log mostrar "$n" "$veure" | awk -F'|' '
function esc(s) { gsub(/&/, "\\&amp;", s); gsub(/</, "\\&lt;", s); gsub(/>/, "\\&gt;", s); gsub(/"/, "\\&quot;", s); return s }
NF >= 6 {
	data = $1; tipus = $2; id = $3; classe = $4; extra = $5
	text = $0
	for (i = 1; i <= 5; i++) sub(/^[^|]*\|/, "", text)
	hora = substr(data, 12)
	ts = "<span class=\"t-ts\">" esc(hora) "</span>"
	if (!(id in vist) || tipus == "REQ" && (id in tancat)) {
		# Bloc nou (o el mateix PID reutilitzat per una altra ordre)
		nb++; vist[id] = nb; delete tancat[id]
		blocs[nb] = ""; cls[nb] = classe; err[nb] = 0; dia[nb] = substr(data, 1, 10)
	}
	b = vist[id]
	if (tipus == "REQ") {
		linia = "<div class=\"t-req\">" ts " <span class=\"t-prompt\">jsbach&gt;</span> <span class=\"t-ordre\">" esc(text) "</span></div>"
	} else if (tipus == "CMD") {
		rc = (extra != "0") ? " <span class=\"t-rc\">codi " esc(extra) "</span>" : ""
		linia = "<div class=\"t-cmd" (extra != "0" ? " t-ko" : "") "\">" ts " <span class=\"t-dolar\">#</span> " esc(text) rc "</div>"
	} else if (tipus == "OUT") {
		linia = "<div class=\"t-out\">" esc(text) "</div>"
	} else if (tipus == "ERR") {
		if (extra == "s") linia = "<div class=\"t-err t-sil\" title=\"Error esperat: l&apos;script el descarta (2&gt;/dev/null)\">" esc(text) "</div>"
		else { linia = "<div class=\"t-err\">" esc(text) "</div>"; err[b] = 1 }
	} else if (tipus == "RES") {
		linia = "<div class=\"t-res\">" esc(text) "</div>"
		if (text ~ /^Error/) err[b] = 1
	} else if (tipus == "SER") {
		linia = "<div class=\"t-err t-ser\">bash: " esc(text) "</div>"; err[b] = 1
	} else if (tipus == "END") {
		ko = (extra != "0")
		linia = "<div class=\"t-end" (ko ? " t-ko" : "") "\">" ts " └ " (ko ? "acabat amb codi " esc(extra) : "correcte") " · " esc(text) " ms</div>"
		tancat[id] = 1
	} else next
	blocs[b] = blocs[b] linia "\n"
}
END {
	if (nb == 0) { print "<div class=\"t-buit\">El log és buit. Fes alguna acció a la web (per exemple LAN → Reiniciar) i apareixerà aquí.</div>"; exit }
	for (i = 1; i <= nb; i++) {
		if (dia[i] != dia_ant) { print "<div class=\"t-dia\">── " esc(dia[i]) " ──</div>"; dia_ant = dia[i] }
		printf "<div class=\"t-bloc%s\" data-error=\"%d\">\n%s</div>\n", (cls[i] == "C" ? " t-consulta" : ""), err[i], blocs[i]
	}
}'
