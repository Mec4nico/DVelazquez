#!/bin/bash

# Inicio → Servicios: estado de cada servicio o parte del router que puede
# estar activa, inactiva o haber fallado. Primero los del Panel General (en
# el mismo orden), después el resto. Se puede actualizar sola cada 15 s

source ../../scripts/utils/web_comu

h() { fnc_web_html "$1"; }

mapfile -t SERVEIS < <(fnc_dvelazquez config serveis | grep '|')

n_ok=0; n_off=0; n_err=0
for s in "${SERVEIS[@]}"; do
	IFS='|' read -r _ _ e _ <<< "$s"
	case "$e" in actiu) n_ok=$((n_ok + 1)) ;; error) n_err=$((n_err + 1)) ;; *) n_off=$((n_off + 1)) ;; esac
done

fnc_badge_srv() {
	case "$1" in
	actiu) echo "<span class=\"badge badge-ok\">Activo</span>" ;;
	error) echo "<span class=\"badge badge-err\">Error</span>" ;;
	*) echo "<span class=\"badge badge-off\">Inactivo</span>" ;;
	esac
}

# Hace cuánto: "hace 5 min", "desde el 15/12 09:40"
fnc_desde() {
	local t="$1" ara d
	[[ "$t" =~ ^[0-9]+$ ]] || return 0
	ara=$(date +%s); d=$((ara - t))
	if [ "$d" -lt 60 ]; then echo "hace $d s"
	elif [ "$d" -lt 3600 ]; then echo "hace $((d / 60)) min"
	elif [ "$d" -lt 86400 ]; then echo "hace $((d / 3600)) h $(((d % 3600) / 60)) min"
	else date -d "@$t" '+desde el %d/%m/%Y %H:%M'; fi
}

fnc_web_capcalera "Servicios"
fnc_web_titol "Servicios" "Estado de cada servicio del router: si está en marcha, parado o ha fallado"

if [ ${#SERVEIS[@]} -eq 0 ]; then
	fnc_web_error "No se ha podido leer el estado de los servicios: ¿está en marcha dvelazquez_srv?"
	fnc_web_peu
	exit 0
fi

cat <<EOM
<div class="srv-resum">
  <a class="srv-tile srv-tile-ok" href="#" data-filtre="actiu"><span class="srv-n">$n_ok</span><span>Activos</span></a>
  <a class="srv-tile srv-tile-off" href="#" data-filtre="inactiu"><span class="srv-n">$n_off</span><span>Inactivos</span></a>
  <a class="srv-tile srv-tile-err" href="#" data-filtre="error"><span class="srv-n">$n_err</span><span>Con error</span></a>
  <div class="srv-accions">
    <label class="srv-auto"><input type="checkbox" id="srv-auto"> Actualizar cada 15 s</label>
    <a class="btn btn-sm" href="serveis.cgi">Actualizar</a>
    <span class="muted" id="srv-hora">$(date '+%H:%M:%S')</span>
  </div>
</div>
EOM
[ "$n_err" -gt 0 ] && echo "<div class=\"msg-error\">$n_err servicio(s) con error: $(for s in "${SERVEIS[@]}"; do IFS='|' read -r id nom e _ <<< "$s"; [ "$e" = error ] && echo "<a href=\"#srv-$id\">$(h "$nom")</a>"; done | paste -sd, - | sed 's/,/, /g').</div>"

grup_actual=""
for s in "${SERVEIS[@]}"; do
	IFS='|' read -r id nom e detall unitat desde enllac grup <<< "$s"
	if [ "$grup" != "$grup_actual" ]; then
		[ -n "$grup_actual" ] && echo "</div></div>"
		case "$grup" in
		panel) t="Panel General" ; st="Los mismos que en las tarjetas del Panel General" ;;
		red) t="Red" ; st="Lo que reparte direcciones y nombres, y protege la red" ;;
		gestio) t="Gestión interna" ; st="TFTP y sus ayudantes, el DNS dinámico y las alertas por Telegram" ;;
		monitor) t="Monitor" ; st="Equipos de la red, tráfico y vigilancia" ;;
		sistema) t="Sistema" ; st="Servicios de Ubuntu de los que depende el router (o que pueden molestar)" ;;
		*) t="$grup" ; st="" ;;
		esac
		echo "<div class=\"card srv-grup\"><div class=\"card-head\"><h3>$(h "$t")</h3><span class=\"muted\">$(h "$st")</span></div><div class=\"srv-llista\">"
		grup_actual=$grup
	fi
	meta=""
	[ -n "$unitat" ] && meta="<span class=\"mono\">$(h "$unitat")</span>"
	d=$(fnc_desde "$desde")
	[ -n "$d" ] && meta+="${meta:+ · }$(h "$d")"
	echo "<div class=\"srv-item srv-$e\" id=\"srv-$(h "$id")\" data-estat=\"$e\"><span class=\"srv-punt\"></span><div class=\"srv-cos\"><div class=\"srv-nom\">$(h "$nom") $(fnc_badge_srv "$e")</div><div class=\"srv-detall\">$(h "$detall")</div>$([ -n "$meta" ] && echo "<div class=\"srv-meta muted\">$meta</div>")</div>$([ -n "$enllac" ] && echo "<a class=\"btn btn-sm\" href=\"$(h "$enllac")\">Abrir</a>")</div>"
done
[ -n "$grup_actual" ] && echo "</div></div>"

echo "<p class=\"muted\"><b>Activo</b>: en marcha. <b>Inactivo</b>: parado porque no hace falta (desactivado o sin configurar). <b>Error</b>: ha fallado, o debería estar en marcha y no lo está.</p>"

fnc_web_peu
