#!/bin/bash

# Cambio de la contraseña propia (cualquier usuario autenticado)

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Cambiar contraseña"

fnc_web_titol "Cambiar contraseña" "Contraseña de acceso a la web de administración"

if [ -z "$USUARI_ACTUAL" ]; then
	fnc_web_error "No hay ningún usuario autenticado."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Procesar el formulario
######################################################################

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	actual=$(fnc_web_camp actual)
	nova=$(fnc_web_camp nova)
	repeteix=$(fnc_web_camp repeteix)

	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petición rechazada: origen no válido."
	elif ! fnc_usuari_verifica "$USUARI_ACTUAL" "$actual"; then
		fnc_web_error "La contraseña actual no es correcta."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Las contraseñas nuevas no coinciden."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contraseña nueva debe tener como mínimo $CONTRASENYA_MIN caracteres."
	elif [ "$nova" = "$actual" ]; then
		fnc_web_error "La contraseña nueva debe ser diferente de la actual."
	elif fnc_usuari_posar "$USUARI_ACTUAL" "$nova"; then
		fnc_web_ok "Contraseña cambiada. En la próxima página tendrás que volver a iniciar sesión con la nueva contraseña."
	else
		fnc_web_error "No se ha podido guardar la contraseña (revisa los permisos de $HTPASSWD_FILE)."
	fi
fi

######################################################################
###  Formulario
######################################################################

if [ "$USUARI_ACTUAL" = "$USUARI_ADMIN" ] && fnc_usuari_verifica "$USUARI_ADMIN" "admin"; then
	fnc_web_avis "Todavía se está usando la contraseña por defecto (admin). Cámbiala."
fi

cat << EOM
<form method="POST" action="usuaris-contrasenya.cgi" autocomplete="off">
<div class="card">
  <h3>Usuario $(fnc_web_html "$USUARI_ACTUAL")</h3>
  <div class="form-grid">
    <label for="actual">Contraseña actual</label>
    <input type="password" id="actual" name="actual" required autocomplete="current-password">
    <label for="nova">Contraseña nueva</label>
    <input type="password" id="nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
    <span class="hint">Mínimo $CONTRASENYA_MIN caracteres</span>
    <label for="repeteix">Repite la contraseña nueva</label>
    <input type="password" id="repeteix" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  </div>
  <div class="form-actions"><button type="submit">Cambiar contraseña</button></div>
</div>
</form>
EOM

fnc_web_peu
