#!/bin/bash

# Canvi de la contrasenya pròpia (qualsevol usuari autenticat)

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Canviar contrasenya"

fnc_web_titol "Canviar contrasenya" "Contrasenya d'accés a la web d'administració"

if [ -z "$USUARI_ACTUAL" ]; then
	fnc_web_error "No hi ha cap usuari autenticat."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Processar el formulari
######################################################################

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	actual=$(fnc_web_camp actual)
	nova=$(fnc_web_camp nova)
	repeteix=$(fnc_web_camp repeteix)

	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petició rebutjada: origen no vàlid."
	elif ! fnc_usuari_verifica "$USUARI_ACTUAL" "$actual"; then
		fnc_web_error "La contrasenya actual no és correcta."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Les contrasenyes noves no coincideixen."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contrasenya nova ha de tenir com a mínim $CONTRASENYA_MIN caràcters."
	elif [ "$nova" = "$actual" ]; then
		fnc_web_error "La contrasenya nova ha de ser diferent de l'actual."
	elif fnc_usuari_posar "$USUARI_ACTUAL" "$nova"; then
		fnc_web_ok "Contrasenya canviada. En la pròxima pàgina hauràs de tornar a iniciar sessió amb la nova contrasenya."
	else
		fnc_web_error "No s'ha pogut desar la contrasenya (revisa els permisos de $HTPASSWD_FILE)."
	fi
fi

######################################################################
###  Formulari
######################################################################

if [ "$USUARI_ACTUAL" = "$USUARI_ADMIN" ] && fnc_usuari_verifica "$USUARI_ADMIN" "admin"; then
	fnc_web_avis "Encara s'està fent servir la contrasenya per defecte (admin). Canvia-la."
fi

cat << EOM
<form method="POST" action="usuaris-contrasenya.cgi" autocomplete="off">
<div class="card">
  <h3>Usuari $(fnc_web_html "$USUARI_ACTUAL")</h3>
  <div class="form-grid">
    <label for="actual">Contrasenya actual</label>
    <input type="password" id="actual" name="actual" required autocomplete="current-password">
    <label for="nova">Contrasenya nova</label>
    <input type="password" id="nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
    <span class="hint">Mínim $CONTRASENYA_MIN caràcters</span>
    <label for="repeteix">Repeteix la contrasenya nova</label>
    <input type="password" id="repeteix" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  </div>
  <div class="form-actions"><button type="submit">Canviar contrasenya</button></div>
</div>
</form>
EOM

fnc_web_peu
