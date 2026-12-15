#!/bin/bash

# Gestión interna → Alertas por Telegram: el router manda un mensaje cuando pasa
# algo importante (equipo nuevo, caída, sin Internet, servicio con error...).
# Todo se configura aquí: bot y destinatarios, qué avisa, cuándo (horas de
# silencio, límite por hora, juntar avisos, cola sin conexión, resumen diario)
# e historial de envíos

source ../../scripts/utils/web_lan

ERROR=""

# Texto para la URL o para el CLI (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 -v | tr -d ' \n' | sed 's/../%&/g'
}

fnc_al_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "gestio_alertes.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+#$2}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		# chat_id: un número (si no, «x» para que el servicio diga el error)
		chat() { local c; c=$(camp chat_id); [[ "$c" =~ ^-?[0-9]{1,21}$ ]] && echo "$c" || echo x; }
		check() { [ "$(camp "$1")" = 1 ] && echo 1 || echo 0; }
		case "$(fnc_web_camp accio)" in
		activar) fnc_al_resposta "$(fnc_dvelazquez gestio alertes activar)" estat ;;
		desactivar) fnc_al_resposta "$(fnc_dvelazquez gestio alertes desactivar)" estat ;;
		provar) fnc_al_resposta "$(fnc_dvelazquez gestio alertes provar)" estat ;;
		buidar) fnc_al_resposta "$(fnc_dvelazquez gestio alertes cua buidar)" estat ;;
		diari) fnc_al_resposta "$(fnc_dvelazquez gestio alertes diari)" quan ;;
		token)
			# Codificado %XX; el DEBUG-LOG no lo guarda
			token=$(fnc_web_camp token | tr -d '[:space:]')
			if [ -z "$token" ]; then
				fnc_al_resposta "Error: escribe el token del bot (te lo da @BotFather)" bot
			else
				fnc_al_resposta "$(fnc_dvelazquez gestio alertes token "$(fnc_url "$token")")" bot
			fi
			;;
		esborrar_token) fnc_al_resposta "$(fnc_dvelazquez gestio alertes token esborrar)" bot ;;
		afegir)
			id=$(chat)
			et=$(fnc_web_camp etiqueta | tr -d '\r\n\t')
			[ -n "$(tr -d '[:space:]' <<< "$et")" ] || et="Chat $id"
			fnc_al_resposta "$(fnc_dvelazquez gestio alertes destinatari afegir "$id" "$(fnc_url "$et")")" bot
			;;
		treure) fnc_al_resposta "$(fnc_dvelazquez gestio alertes destinatari esborrar "$(chat)")" bot ;;
		avisos)
			nom=$(fnc_web_camp nom | tr -d '\r\n\t')
			[ -n "$(tr -d '[:space:]' <<< "$nom")" ] || nom=""
			ordre=(gestio alertes guardar "repeticio=$(camp repeticio)" "nom=$(fnc_url "$nom")"
				"format_hora=$(check format_hora)" "format_nom=$(check format_nom)" "format_emoji=$(check format_emoji)")
			while IFS='|' read -r k t _; do
				[ "$k" = ev ] && [[ "$t" =~ ^[a-z_]+$ ]] || continue
				ordre+=("ev_$t=$(check "e_$t"),$(camp "n_$t"),$(camp "m_$t")")
			done < <(fnc_dvelazquez gestio alertes mostrar)
			fnc_al_resposta "$(fnc_dvelazquez "${ordre[@]}")" avisos
			;;
		quan)
			dies=""
			for d in 1 2 3 4 5 6 7; do [ "$(camp "d$d")" = 1 ] && dies+=$d; done
			ordre=(gestio alertes guardar "interval=$(camp interval)" "agrupa=$(camp agrupa)"
				"limit_hora=$(camp limit_hora)" "info_silenci=$(check info_silenci)"
				"silenci_actiu=$(check silenci_actiu)" "silenci_inici=$(camp silenci_inici)" "silenci_fi=$(camp silenci_fi)"
				"silenci_mode=$(camp silenci_mode)"
				"resum_actiu=$(check resum_actiu)" "resum_hora=$(camp resum_hora)"
				"cua_actiu=$(check cua_actiu)" "cua_hores=$(camp cua_hores)" "cua_max=$(camp cua_max)")
			# Sin días marcados y el silencio apagado: se dejan los que había
			[ -n "$dies" ] || [ "$(check silenci_actiu)" = 1 ] && ordre+=("silenci_dies=$dies")
			fnc_al_resposta "$(fnc_dvelazquez "${ordre[@]}")" quan
			;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A C=() E=()
DEST=(); EVS=()
while IFS='|' read -r k a b; do
	case "$k" in
	desti) DEST+=("$a|$b") ;;
	ev) EVS+=("$a|$b") ;;
	?*) C[$k]="$a" ;;
	esac
done < <(fnc_dvelazquez gestio alertes mostrar)
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]="$v"; done < <(fnc_dvelazquez gestio alertes estat)
mapfile -t HIST < <(fnc_dvelazquez gestio alertes historial 50 | grep '|')

# Botones de solo consulta (GET): comprobar el bot y buscar chats
BOT_RES=""; CHATS=(); BUSCA_RES=""
[ "$REQUEST_METHOD" != POST ] && [ "$(fnc_web_get comprovar)" = 1 ] && BOT_RES=$(fnc_dvelazquez gestio alertes comprovar)
if [ "$REQUEST_METHOD" != POST ] && [ "$(fnc_web_get buscar)" = 1 ]; then
	BUSCA_RES=$(fnc_dvelazquez gestio alertes buscar)
	mapfile -t CHATS < <(grep '^chat|' <<< "$BUSCA_RES")
fi

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M:%S' || echo "—"; }
fnc_durada() {
	local s=$1
	if [ "$s" -lt 60 ]; then echo "$s s"; elif [ "$s" -lt 3600 ]; then echo "$((s / 60)) min"
	elif [ "$s" -lt 86400 ]; then echo "$((s / 3600)) h $((s % 3600 / 60)) min"; else echo "$((s / 86400)) d $((s % 86400 / 3600)) h"; fi
}
fnc_boto() {
	echo "<form method=\"post\" action=\"gestio_alertes.cgi\" class=\"form-inline\"${4:+ data-confirm=\"$4\"}><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}
fnc_chk() { [ "$1" = 1 ] && echo " checked"; }
fnc_sel() { [ "$1" = "$2" ] && echo " selected"; }
# Mensaje de una orden: líneas OK / Error / otras
fnc_resultat() {
	local ok err
	ok=$(grep -v '^Error' <<< "$1" | grep -v '^\(bot\|chat\)|' | grep -v '^\s*$' | sed 's/^OK //')
	err=$(grep '^Error' <<< "$1" | sed 's/^Error: //')
	[ -n "$ok" ] && echo "<div class=\"msg-ok\">$(h "$ok" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
	[ -n "$err" ] && echo "<div class=\"msg-error\">$(h "$err" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
}

ARA=$(date +%s)
IFS='|' read -r d_t d_tit d_chat d_et d_res d_det <<< "${E[darrer]}"

if [ "${C[actiu]}" = 1 ] && { [ -n "${E[error]}" ] || [ -n "${E[falta]}" ] || [ "${E[actiu]}" != 1 ]; }; then badge="<span class=\"badge badge-err\">Error</span>"
elif [ "${E[actiu]}" = 1 ]; then badge=$(fnc_web_badge ACTIVAT)
else badge=$(fnc_web_badge DESACTIVAT); fi

fnc_web_capcalera "Alertas por Telegram"
fnc_web_titol "Gestión interna · Alertas por Telegram" "El router te manda un mensaje de Telegram cuando pasa algo importante: un equipo nuevo en la red, un objetivo de la vigilancia caído, sin Internet, un servicio con error..."
fnc_resultat "$MISSATGE"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>Estado</h3>$badge</div>"
if [ "${C[actiu]}" = 1 ] && [ -n "${E[falta]}" ]; then
	echo "<div class=\"msg-error\">Activadas pero no pueden funcionar: $(h "${E[falta]}"). Complétalo en <a href=\"#bot\">Bot y destinatarios</a>.</div>"
elif [ -n "${E[error]}" ]; then
	echo "<div class=\"msg-error\">$(h "${E[error]}")</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[actiu]}" != 1 ]; then
	echo "<div class=\"msg-error\">Activadas, pero el temporizador no está en marcha: desactívalas y actívalas otra vez.</div>"
fi
if [[ "${E[sense_connexio]}" =~ ^[0-9]+$ ]]; then
	echo "<div class=\"msg-avis\">Sin conexión con Telegram desde el $(fnc_data "${E[sense_connexio]}") ($(fnc_durada $((ARA - E[sense_connexio])))): los mensajes esperan en la cola$([ "${C[cua_actiu]}" = 1 ] && echo " (como mucho ${C[cua_hores]} h)" || echo ", pero la cola está desactivada: se pierden") y saldrán juntos al volver la conexión.</div>"
fi
[[ "${E[espera]}" =~ ^[0-9]+$ ]] && [ "${E[espera]}" -gt "$ARA" ] && echo "<div class=\"msg-avis\">Telegram ha pedido esperar (429 Too Many Requests): se vuelve a enviar a las $(date -d "@${E[espera]}" +%H:%M:%S).</div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Bot</span><b>$([ "${C[token]}" = 1 ] && echo "Token guardado · <a href=\"gestio_alertes.cgi?comprovar=1#bot\">Comprobar</a>" || echo "<span class=\"muted\">sin token</span> · <a href=\"#bot\">configúralo</a>")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Destinatarios</span><b>${#DEST[@]}$([ ${#DEST[@]} -gt 0 ] && echo " · $(for d in "${DEST[@]}"; do h "${d#*|}"; echo; done | paste -sd, - | sed 's/,/, /g')")</b></div>"
if [ -n "$d_t" ]; then
	case "$d_res" in ok) rr="<span class=\"badge badge-ok\">OK</span>" ;; descartat) rr="<span class=\"badge badge-warn\">Descartado</span>" ;; *) rr="<span class=\"badge badge-err\">Error</span>" ;; esac
	echo "<div class=\"stat-row\"><span class=\"muted\">Último envío</span><b>$(fnc_data "$d_t") $rr <span class=\"muted\">$(h "$d_tit")$([ -n "$d_et" ] && echo " → $(h "$d_et")")$([ -n "$d_det" ] && echo " · $(h "$d_det")")</span></b></div>"
fi
cua=${E[cua]:-0}
echo "<div class=\"stat-row\"><span class=\"muted\">Cola de envío</span><b>$cua mensaje(s)$([[ "${E[cua_primer]}" =~ ^[0-9]+$ ]] && echo " <span class=\"muted\">· el más antiguo de hace $(fnc_durada $((ARA - E[cua_primer])))</span>")</b></div>"
esp="${E[pendents]:-0} para juntar · ${E[retinguts]:-0} por las horas de silencio · ${E[excedits]:-0} por encima del límite"
echo "<div class=\"stat-row\"><span class=\"muted\">Avisos esperando</span><b>$esp</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Mensajes en la última hora</span><b>${E[enviats_hora]:-0} de ${C[limit_hora]} como máximo</b></div>"
[ "${C[silenci_actiu]}" = 1 ] && echo "<div class=\"stat-row\"><span class=\"muted\">Horas de silencio</span><b>$(h "${C[silenci_inici]}")–$(h "${C[silenci_fi]}")$([ "${E[silenci]}" = 1 ] && echo " <span class=\"badge badge-warn\">ahora</span>")</b></div>"
[ -n "${E[proper]}" ] && echo "<div class=\"stat-row\"><span class=\"muted\">Próxima comprobación</span><b>$(fnc_data "${E[proper]}") <span class=\"muted\">(cada ${C[interval]} s)</span></b></div>"
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" btn-danger
else
	fnc_boto activar "Activar alertas" btn-primary
fi
[ "${C[token]}" = 1 ] && [ ${#DEST[@]} -gt 0 ] && fnc_boto provar "Enviar mensaje de prueba"
[ "$cua" -gt 0 ] && fnc_boto buidar "Vaciar la cola" btn-danger "¿Borrar los $cua mensaje(s) de la cola sin enviarlos?"
echo "</div></div>"

######################################################################
###  Bot y destinatarios
######################################################################
[ "${C[token]}" = 1 ] && ph_tok="guardado · déjalo vacío para no cambiarlo" || ph_tok="123456789:AAH..."
cat <<EOM
<div class="card" id="bot"><h3>Bot y destinatarios</h3>
<ol class="passos">
  <li>En Telegram abre <a href="https://t.me/BotFather" target="_blank" rel="noopener noreferrer">@BotFather</a>, escribe <span class="mono">/newbot</span> y elige un nombre y un usuario acabado en <span class="mono">bot</span> (p. ej. <span class="mono">mirouter_bot</span>). Te da el <b>token</b> (algo como <span class="mono">123456789:AAH...</span>): pégalo abajo y pulsa <b>Guardar token</b>.</li>
  <li>Abre tu bot en Telegram (el enlace <span class="mono">t.me/&lt;usuario&gt;</span> que te da @BotFather) y pulsa <b>Iniciar</b>: un bot no puede escribir a quien no le ha escrito antes. Para un grupo: añade el bot al grupo y escribe <span class="mono">/start</span>.</li>
  <li>Pulsa <b>Buscar mi chat_id</b>: salen los chats que han escrito al bot; pulsa <b>Añadir</b> en el tuyo. Después, <b>Enviar mensaje de prueba</b> y <b>Activar alertas</b>.</li>
</ol>
<form method="post" action="gestio_alertes.cgi">
<input type="hidden" name="accio" value="token">
<div class="form-grid">
  <label for="token">Token del bot</label>
  <input type="password" id="token" name="token" class="mono" maxlength="80" autocomplete="new-password" placeholder="$(h "$ph_tok")">
  <div class="hint">Se guarda solo en el router (<span class="mono">/etc/dvelazquez/alertes</span>, solo root): no sale en esta página, ni en el DEBUG-LOG, ni en el paquete de configuración.</div>
</div>
<div class="form-actions"><button type="submit">Guardar token</button>
EOM
if [ "${C[token]}" = 1 ]; then
	echo "<a class=\"btn\" href=\"gestio_alertes.cgi?comprovar=1#bot\">Comprobar el bot</a>"
	echo "<button type=\"submit\" form=\"form-esborra-token\" class=\"btn-danger\">Borrar el token</button>"
fi
echo "</div></form>"
[ "${C[token]}" = 1 ] && echo "<form method=\"post\" action=\"gestio_alertes.cgi\" id=\"form-esborra-token\" data-confirm=\"¿Borrar el token? Las alertas se desactivan.\"><input type=\"hidden\" name=\"accio\" value=\"esborrar_token\"></form>"
[ -n "$BOT_RES" ] && { echo "<div style=\"margin-top:12px\">"; fnc_resultat "$BOT_RES"; echo "</div>"; }

echo "<h3 style=\"margin-top:20px\">Destinatarios <span class=\"muted\">(hasta 5)</span></h3>"
if [ ${#DEST[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía no hay ninguno: añádelo con <b>Buscar mi chat_id</b> o escribiendo su chat_id.</p>"
else
	echo "<table><thead><tr><th>Etiqueta</th><th>chat_id</th><th></th></tr></thead><tbody>"
	for d in "${DEST[@]}"; do
		id=${d%%|*}; et=${d#*|}
		echo "<tr><td>$(h "$et")</td><td class=\"mono\">$(h "$id")$([[ "$id" == -* ]] && echo " <span class=\"muted\">(grupo)</span>")</td><td class=\"accions\"><form method=\"post\" action=\"gestio_alertes.cgi\" class=\"form-inline\" data-confirm=\"¿Quitar $(h "$et")?\"><input type=\"hidden\" name=\"accio\" value=\"treure\"><input type=\"hidden\" name=\"chat_id\" value=\"$(h "$id")\"><button type=\"submit\" class=\"btn-sm btn-danger\">Quitar</button></form></td></tr>"
	done
	echo "</tbody></table>"
fi
if [ ${#DEST[@]} -lt 5 ]; then
	cat <<EOM
<form method="post" action="gestio_alertes.cgi" class="al-afegir">
<input type="hidden" name="accio" value="afegir">
<input type="text" name="chat_id" class="mono al-id" required pattern="-?[0-9]{1,20}" maxlength="21" placeholder="chat_id (123456789)" aria-label="chat_id">
<input type="text" name="etiqueta" maxlength="40" placeholder="Etiqueta (p. ej. Móvil de Ana)" aria-label="Etiqueta">
<button type="submit" class="btn-sm">Añadir</button>
</form>
<form method="get" action="gestio_alertes.cgi#bot" class="al-afegir">
<input type="hidden" name="buscar" value="1">
<button type="submit" class="btn-sm btn-primary"$([ "${C[token]}" = 1 ] || echo " disabled")>Buscar mi chat_id</button>
<span class="muted">Antes, abre el bot en Telegram y pulsa <b>Iniciar</b> (o escríbele algo). Los grupos tienen el chat_id negativo.</span>
</form>
EOM
fi
if [ -n "$BUSCA_RES" ]; then
	fnc_resultat "$BUSCA_RES"
	if [ ${#CHATS[@]} -gt 0 ]; then
		echo "<table><thead><tr><th>chat_id</th><th>Nombre</th><th>Tipo</th><th></th></tr></thead><tbody>"
		for c in "${CHATS[@]}"; do
			IFS='|' read -r _ id tipus nom usu <<< "$c"
			case "$tipus" in private) tt="persona" ;; group | supergroup) tt="grupo" ;; channel) tt="canal" ;; *) tt=$tipus ;; esac
			ja=0; for d in "${DEST[@]}"; do [ "${d%%|*}" = "$id" ] && ja=1; done
			if [ "$ja" = 1 ]; then acc="<span class=\"muted\">ya está</span>"
			else acc="<form method=\"post\" action=\"gestio_alertes.cgi\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"afegir\"><input type=\"hidden\" name=\"chat_id\" value=\"$(h "$id")\"><input type=\"hidden\" name=\"etiqueta\" value=\"$(h "${nom:0:40}")\"><button type=\"submit\" class=\"btn-sm btn-primary\">Añadir</button></form>"; fi
			echo "<tr><td class=\"mono\">$(h "$id")</td><td>$(h "$nom")$([ -n "$usu" ] && echo " <span class=\"muted\">@$(h "$usu")</span>")</td><td>$(h "$tt")</td><td class=\"accions\">$acc</td></tr>"
		done
		echo "</tbody></table>"
	fi
fi
echo "</div>"

######################################################################
###  Qué avisa
######################################################################
cat <<EOM
<div class="card" id="avisos"><h3>Qué avisa</h3>
<form method="post" action="gestio_alertes.cgi">
<input type="hidden" name="accio" value="avisos">
<div class="taula-scroll"><table class="al-ev"><thead><tr><th>Avisar</th><th>Evento</th><th>Nivel</th><th>Sin repetir (min)</th></tr></thead><tbody>
EOM
grup_ant=""
for l in "${EVS[@]}"; do
	IFS='|' read -r t on niv min titol grup <<< "$l"
	[[ "$t" =~ ^[a-z_]+$ ]] || continue
	if [ "$grup" != "$grup_ant" ]; then
		echo "<tr class=\"al-grup\"><th colspan=\"4\">$(h "$grup")</th></tr>"
		grup_ant=$grup
	fi
	echo "<tr><td><input type=\"checkbox\" id=\"e_$t\" name=\"e_$t\" value=\"1\"$(fnc_chk "$on") aria-label=\"Avisar: $(h "$titol")\"></td><td><label for=\"e_$t\">$(h "$titol")</label></td><td><select name=\"n_$t\" aria-label=\"Nivel: $(h "$titol")\"><option value=\"info\"$(fnc_sel "$niv" info)>Info</option><option value=\"avis\"$(fnc_sel "$niv" avis)>Aviso</option><option value=\"critic\"$(fnc_sel "$niv" critic)>Crítico</option></select></td><td><input type=\"number\" name=\"m_$t\" min=\"0\" max=\"1440\" value=\"$(h "$min")\" placeholder=\"$(h "${C[repeticio]}")\" aria-label=\"Minutos sin repetir: $(h "$titol")\"></td></tr>"
done
cat <<EOM
</tbody></table></div>
<p class="muted">«Sin repetir»: el mismo aviso del mismo equipo / objetivo / IP no se vuelve a mandar durante esos minutos (vacío = el general). Los avisos de equipos y de la vigilancia salen de <a href="../monitor/monitor_equips.cgi">Monitor → Equipos</a> y <a href="../monitor/monitor_vigila.cgi">Vigilancia</a>; «Sin Internet» necesita la vigilancia con objetivos de Internet.</p>
<div class="form-grid">
  <label for="repeticio">Sin repetir (general)</label>
  <input type="number" id="repeticio" name="repeticio" min="0" max="1440" required value="$(h "${C[repeticio]}")">
  <div class="hint">Minutos (0 = repetir siempre). Cuenta por tipo de aviso y equipo, objetivo o IP.</div>
  <label for="nom">Nombre del router</label>
  <input type="text" id="nom" name="nom" maxlength="40" value="$(h "${C[nom]}")" placeholder="$(h "${C[nom_efectiu]}")">
  <div class="hint">Sale en cada mensaje (vacío: «DVelázquez» y el nombre del PC).</div>
</div>
<details class="al-avancat"><summary>Formato de los mensajes</summary>
<div class="form-grid">
  <label>Incluir</label>
  <div class="checks checks-vpn">
    <label class="al-check"><input type="checkbox" name="format_hora" value="1"$(fnc_chk "${C[format_hora]}")> Fecha y hora del evento</label>
    <label class="al-check"><input type="checkbox" name="format_nom" value="1"$(fnc_chk "${C[format_nom]}")> Nombre del router</label>
    <label class="al-check"><input type="checkbox" name="format_emoji" value="1"$(fnc_chk "${C[format_emoji]}")> Emoji según el nivel (ℹ️ info, ⚠️ aviso, 🚨 crítico)</label>
  </div>
</div>
</details>
<div class="form-actions"><button type="submit">Guardar</button></div>
</form>
</div>
EOM

######################################################################
###  Cuándo
######################################################################
dies_html=""
i=0
for d in L M X J V S D; do
	i=$((i + 1))
	dies_html+="<label title=\"$(case $i in 1) echo lunes ;; 2) echo martes ;; 3) echo miércoles ;; 4) echo jueves ;; 5) echo viernes ;; 6) echo sábado ;; 7) echo domingo ;; esac)\"><input type=\"checkbox\" name=\"d$i\" value=\"1\"$([[ "${C[silenci_dies]}" == *$i* ]] && echo " checked")>$d</label>"
done
modes=""
for m in "silenci|Sin sonido" "guardar|Guardar para el final" "critics|Solo los críticos"; do
	v=${m%%|*}
	modes+="<input type=\"radio\" id=\"sm-$v\" name=\"silenci_mode\" value=\"$v\"$([ "${C[silenci_mode]}" = "$v" ] && echo " checked")><label class=\"seg-on\" for=\"sm-$v\">$(h "${m#*|}")</label>"
done
cat <<EOM
<div class="card" id="quan"><h3>Cuándo</h3>
<form method="post" action="gestio_alertes.cgi" id="form-quan" class="form-depen">
<input type="hidden" name="accio" value="quan">
<div class="form-grid">
  <label for="agrupa">Juntar avisos</label>
  <input type="number" id="agrupa" name="agrupa" min="0" max="600" required value="$(h "${C[agrupa]}")">
  <div class="hint">Segundos: los avisos que llegan en ese rato van en un solo mensaje (0 = cada uno en el suyo).</div>
  <label for="limit_hora">Máximo por hora</label>
  <input type="number" id="limit_hora" name="limit_hora" min="1" max="200" required value="$(h "${C[limit_hora]}")">
  <div class="hint">Mensajes. Por encima, los avisos se juntan en un resumen que sale cuando vuelve a haber hueco.</div>
  <label>Nivel info</label>
  <label class="al-check"><input type="checkbox" name="info_silenci" value="1"$(fnc_chk "${C[info_silenci]}")> Sin sonido (notificación silenciosa)</label>
  <h4>Horas de silencio</h4>
  <label>Silencio</label>
  <label class="al-check"><input type="checkbox" name="silenci_actiu" value="1"$(fnc_chk "${C[silenci_actiu]}")> Activadas</label>
  <label data-si="silenci_actiu=1">De</label>
  <div class="al-hores" data-si="silenci_actiu=1"><input type="time" name="silenci_inici" required value="$(h "${C[silenci_inici]}")" aria-label="Desde"> a <input type="time" name="silenci_fi" required value="$(h "${C[silenci_fi]}")" aria-label="Hasta"></div>
  <label data-si="silenci_actiu=1">Días</label>
  <div class="al-dies" data-si="silenci_actiu=1">$dies_html</div>
  <div class="hint" data-si="silenci_actiu=1">El día en que empiezan (de 23:00 a 07:00 el viernes = la noche del viernes al sábado).</div>
  <label data-si="silenci_actiu=1">Durante el silencio</label>
  <div class="seg" data-si="silenci_actiu=1">$modes</div>
  <div class="hint" data-si="silenci_actiu=1">«Sin sonido»: llegan igual, pero sin sonar. «Guardar para el final»: se juntan y salen al acabar el silencio. «Solo los críticos»: los críticos suenan en el momento y el resto sale al acabar.</div>
  <h4>Resumen diario</h4>
  <label>Resumen</label>
  <label class="al-check"><input type="checkbox" name="resum_actiu" value="1"$(fnc_chk "${C[resum_actiu]}")> Activado</label>
  <label for="resum_hora" data-si="resum_actiu=1">A las</label>
  <div class="al-hores" data-si="resum_actiu=1"><input type="time" id="resum_hora" name="resum_hora" required value="$(h "${C[resum_hora]}")"> <button type="submit" form="form-diari" class="btn-sm"$([ "${C[token]}" = 1 ] && [ ${#DEST[@]} -gt 0 ] || echo " disabled")>Enviar uno ahora</button></div>
  <div class="hint" data-si="resum_actiu=1">Eventos de las últimas 24 h por tipo, % del tiempo con Internet, equipos en línea y nuevos, servicios con error.</div>
</div>
<details class="al-avancat"><summary>Avanzado: sin conexión y comprobación</summary>
<div class="form-grid">
  <label>Sin conexión</label>
  <label class="al-check"><input type="checkbox" name="cua_actiu" value="1"$(fnc_chk "${C[cua_actiu]}")> Guardar los mensajes en una cola y mandarlos al volver</label>
  <label for="cua_hores">Antigüedad máxima</label>
  <input type="number" id="cua_hores" name="cua_hores" min="1" max="168" required value="$(h "${C[cua_hores]}")">
  <div class="hint">Horas: los mensajes más viejos se descartan (y los eventos de antes, al arrancar, tampoco se avisan).</div>
  <label for="cua_max">Mensajes en la cola</label>
  <input type="number" id="cua_max" name="cua_max" min="10" max="1000" required value="$(h "${C[cua_max]}")">
  <div class="hint">Como mucho; si se llena, se descartan los más antiguos. Al volver la conexión salen juntos, con su hora y cuánto ha durado el corte.</div>
  <label for="interval">Comprobar cada</label>
  <input type="number" id="interval" name="interval" min="10" max="300" required value="$(h "${C[interval]}")">
  <div class="hint">Segundos (10-300) entre comprobaciones del registro de eventos y envíos.</div>
</div>
</details>
<div class="form-actions"><button type="submit">Guardar</button></div>
</form>
<form method="post" action="gestio_alertes.cgi" id="form-diari"><input type="hidden" name="accio" value="diari"></form>
</div>
EOM

######################################################################
###  Historial
######################################################################
echo "<div class=\"card\" id=\"historial\"><div class=\"card-head\"><h3>Historial <span class=\"muted\">(últimos 50 envíos)</span></h3><a class=\"btn btn-sm\" href=\"gestio_alertes.cgi#historial\">Actualizar</a></div>"
if [ ${#HIST[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía no se ha enviado nada.</p>"
else
	echo "<div class=\"taula-scroll\"><table><thead><tr><th>Fecha</th><th>Aviso</th><th>Destinatario</th><th>Resultado</th><th>Detalle</th></tr></thead><tbody>"
	for l in "${HIST[@]}"; do
		IFS='|' read -r t tit chat et res det <<< "$l"
		case "$res" in ok) rr="<span class=\"badge badge-ok\">OK</span>" ;; descartat) rr="<span class=\"badge badge-warn\">Descartado</span>" ;; *) rr="<span class=\"badge badge-err\">Error</span>" ;; esac
		dd="—"; [ -n "$chat" ] && dd="$(h "${et:-$chat}") <span class=\"muted mono\">$(h "$chat")</span>"
		echo "<tr><td class=\"al-data\">$(fnc_data "$t")</td><td>$(h "$tit")</td><td>$dd</td><td>$rr</td><td class=\"al-msg\">$(h "$det")</td></tr>"
	done
	echo "</tbody></table></div>"
fi
echo "<p class=\"muted\">El token nunca sale aquí. Errores típicos: <span class=\"mono\">401 Unauthorized</span> = token incorrecto; <span class=\"mono\">400 chat not found</span> = el chat_id no existe o no ha pulsado Iniciar; <span class=\"mono\">429</span> = demasiados mensajes (se espera lo que pide Telegram).</p></div>"

fnc_web_peu
