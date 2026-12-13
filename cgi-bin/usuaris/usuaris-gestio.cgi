#!/bin/bash

# Gestió d'usuaris: només el compte admin.
# Apache ja ho restringeix (<Location .../usuaris-gestio.cgi> Require user admin),
# però ho tornem a comprovar aquí per si es desplega sense aquesta regla.

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Gestió d'usuaris"

fnc_web_titol "Gestió d'usuaris" "Comptes amb accés a la web d'administració"

if [ "$USUARI_ACTUAL" != "$USUARI_ADMIN" ]; then
	fnc_web_error "Només el compte $USUARI_ADMIN pot gestionar usuaris."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Accions
######################################################################

fnc_gestio_crear() {
	local usuari="$1" nova="$2" repeteix="$3"

	if ! fnc_usuari_valid "$usuari"; then
		fnc_web_error "Nom d'usuari no vàlid: lletres, xifres, _ . - (màxim 32 caràcters)."
	elif fnc_usuari_existeix "$usuari"; then
		fnc_web_error "L'usuari $usuari ja existeix."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Les contrasenyes no coincideixen."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contrasenya ha de tenir com a mínim $CONTRASENYA_MIN caràcters."
	elif fnc_usuari_posar "$usuari" "$nova"; then
		fnc_web_ok "Usuari $usuari creat."
	else
		fnc_web_error "No s'ha pogut crear l'usuari (revisa els permisos de $HTPASSWD_FILE)."
	fi
}

fnc_gestio_contrasenya() {
	local usuari="$1" nova="$2" repeteix="$3"

	if ! fnc_usuari_valid "$usuari" || ! fnc_usuari_existeix "$usuari"; then
		fnc_web_error "L'usuari no existeix."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Les contrasenyes no coincideixen."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contrasenya ha de tenir com a mínim $CONTRASENYA_MIN caràcters."
	elif fnc_usuari_posar "$usuari" "$nova"; then
		fnc_web_ok "Contrasenya de $usuari canviada."
	else
		fnc_web_error "No s'ha pogut canviar la contrasenya (revisa els permisos de $HTPASSWD_FILE)."
	fi
}

fnc_gestio_esborrar() {
	local usuari="$1"

	if ! fnc_usuari_valid "$usuari" || ! fnc_usuari_existeix "$usuari"; then
		fnc_web_error "L'usuari no existeix."
	elif [ "$usuari" = "$USUARI_ADMIN" ]; then
		fnc_web_error "No es pot esborrar el compte $USUARI_ADMIN."
	elif fnc_usuari_esborrar "$usuari"; then
		fnc_web_ok "Usuari $usuari esborrat."
	else
		fnc_web_error "No s'ha pogut esborrar l'usuari (revisa els permisos de $HTPASSWD_FILE)."
	fi
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post

	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petició rebutjada: origen no vàlid."
	else
		usuari=$(fnc_web_camp usuari)
		nova=$(fnc_web_camp nova)
		repeteix=$(fnc_web_camp repeteix)

		case "$(fnc_web_camp accio)" in
		crear)
			fnc_gestio_crear "$usuari" "$nova" "$repeteix"
			;;
		contrasenya)
			fnc_gestio_contrasenya "$usuari" "$nova" "$repeteix"
			;;
		esborrar)
			fnc_gestio_esborrar "$usuari"
			;;
		*)
			fnc_web_error "Acció desconeguda."
			;;
		esac
	fi
fi

######################################################################
###  Llistat d'usuaris
######################################################################

mapfile -t USUARIS < <(fnc_usuaris_llista)

echo "<div class=\"card\"><h3>Usuaris</h3>"
echo "<table>"
echo "<tr><th>Usuari</th><th>Rol</th><th></th></tr>"
for u in "${USUARIS[@]}"; do
	u_html=$(fnc_web_html "$u")
	echo "<tr><td><b>$u_html</b></td>"
	if [ "$u" = "$USUARI_ADMIN" ]; then
		echo "<td><span class=\"chip chip-u\">Administrador</span></td><td></td>"
	else
		echo "<td><span class=\"chip\">Usuari</span></td><td class=\"accions\">"
		cat << EOM
<form class="inline" method="POST" action="usuaris-gestio.cgi" data-confirm="Segur que vols esborrar aquest usuari?">
<input type="hidden" name="accio" value="esborrar">
<input type="hidden" name="usuari" value="$u_html">
<button class="btn-sm btn-danger">Esborrar</button>
</form>
EOM
		echo "</td>"
	fi
	echo "</tr>"
done
echo "</table></div>"

######################################################################
###  Formularis
######################################################################

cat << EOM
<div class="card">
<h3>Crear usuari</h3>
<form method="POST" action="usuaris-gestio.cgi" autocomplete="off">
<input type="hidden" name="accio" value="crear">
<div class="form-grid">
  <label for="c_usuari">Usuari</label>
  <input type="text" id="c_usuari" name="usuari" required maxlength="32" pattern="[A-Za-z0-9_][A-Za-z0-9_.\-]{0,31}">
  <label for="c_nova">Contrasenya</label>
  <input type="password" id="c_nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  <span class="hint">Mínim $CONTRASENYA_MIN caràcters</span>
  <label for="c_rep">Repeteix la contrasenya</label>
  <input type="password" id="c_rep" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
</div>
<div class="form-actions"><button type="submit">Crear usuari</button></div>
</form>
</div>

<div class="card">
<h3>Canviar la contrasenya d'un usuari</h3>
<form method="POST" action="usuaris-gestio.cgi" autocomplete="off">
<input type="hidden" name="accio" value="contrasenya">
<div class="form-grid">
  <label for="p_usuari">Usuari</label>
  <select id="p_usuari" name="usuari" required>
EOM
for u in "${USUARIS[@]}"; do
	u_html=$(fnc_web_html "$u")
	echo "<option value=\"$u_html\">$u_html</option>"
done
cat << EOM
  </select>
  <label for="p_nova">Contrasenya nova</label>
  <input type="password" id="p_nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  <label for="p_rep">Repeteix la contrasenya nova</label>
  <input type="password" id="p_rep" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
</div>
<div class="form-actions"><button type="submit">Canviar contrasenya</button></div>
</form>
</div>
EOM

fnc_web_peu
