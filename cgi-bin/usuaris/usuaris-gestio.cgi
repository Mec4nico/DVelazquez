#!/bin/bash

# Gestión de usuarios: solo la cuenta admin.
# Apache ya lo restringe (<Location .../usuaris-gestio.cgi> Require user admin),
# pero lo volvemos a comprobar aquí por si se despliega sin esta regla.

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Gestión de usuarios"

fnc_web_titol "Gestión de usuarios" "Cuentas con acceso a la web de administración"

if [ "$USUARI_ACTUAL" != "$USUARI_ADMIN" ]; then
	fnc_web_error "Solo la cuenta $USUARI_ADMIN puede gestionar usuarios."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Acciones
######################################################################

fnc_gestio_crear() {
	local usuari="$1" nova="$2" repeteix="$3"

	if ! fnc_usuari_valid "$usuari"; then
		fnc_web_error "Nombre de usuario no válido: letras, cifras, _ . - (máximo 32 caracteres)."
	elif fnc_usuari_existeix "$usuari"; then
		fnc_web_error "El usuario $usuari ya existe."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Las contraseñas no coinciden."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contraseña debe tener como mínimo $CONTRASENYA_MIN caracteres."
	elif fnc_usuari_posar "$usuari" "$nova"; then
		fnc_web_ok "Usuario $usuari creado."
	else
		fnc_web_error "No se ha podido crear el usuario (revisa los permisos de $HTPASSWD_FILE)."
	fi
}

fnc_gestio_contrasenya() {
	local usuari="$1" nova="$2" repeteix="$3"

	if ! fnc_usuari_valid "$usuari" || ! fnc_usuari_existeix "$usuari"; then
		fnc_web_error "El usuario no existe."
	elif [ "$nova" != "$repeteix" ]; then
		fnc_web_error "Las contraseñas no coinciden."
	elif ! fnc_contrasenya_valida "$nova"; then
		fnc_web_error "La contraseña debe tener como mínimo $CONTRASENYA_MIN caracteres."
	elif fnc_usuari_posar "$usuari" "$nova"; then
		fnc_web_ok "Contraseña de $usuari cambiada."
	else
		fnc_web_error "No se ha podido cambiar la contraseña (revisa los permisos de $HTPASSWD_FILE)."
	fi
}

fnc_gestio_esborrar() {
	local usuari="$1"

	if ! fnc_usuari_valid "$usuari" || ! fnc_usuari_existeix "$usuari"; then
		fnc_web_error "El usuario no existe."
	elif [ "$usuari" = "$USUARI_ADMIN" ]; then
		fnc_web_error "No se puede borrar la cuenta $USUARI_ADMIN."
	elif fnc_usuari_esborrar "$usuari"; then
		fnc_web_ok "Usuario $usuari borrado."
	else
		fnc_web_error "No se ha podido borrar el usuario (revisa los permisos de $HTPASSWD_FILE)."
	fi
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post

	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petición rechazada: origen no válido."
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
			fnc_web_error "Acción desconocida."
			;;
		esac
	fi
fi

######################################################################
###  Lista de usuarios
######################################################################

mapfile -t USUARIS < <(fnc_usuaris_llista)

echo "<div class=\"card\"><h3>Usuarios</h3>"
echo "<table>"
echo "<tr><th>Usuario</th><th>Rol</th><th></th></tr>"
for u in "${USUARIS[@]}"; do
	u_html=$(fnc_web_html "$u")
	echo "<tr><td><b>$u_html</b></td>"
	if [ "$u" = "$USUARI_ADMIN" ]; then
		echo "<td><span class=\"chip chip-u\">Administrador</span></td><td></td>"
	else
		echo "<td><span class=\"chip\">Usuario</span></td><td class=\"accions\">"
		cat << EOM
<form class="inline" method="POST" action="usuaris-gestio.cgi" data-confirm="¿Seguro que quieres borrar este usuario?">
<input type="hidden" name="accio" value="esborrar">
<input type="hidden" name="usuari" value="$u_html">
<button class="btn-sm btn-danger">Borrar</button>
</form>
EOM
		echo "</td>"
	fi
	echo "</tr>"
done
echo "</table></div>"

######################################################################
###  Formularios
######################################################################

cat << EOM
<div class="card">
<h3>Crear usuario</h3>
<form method="POST" action="usuaris-gestio.cgi" autocomplete="off">
<input type="hidden" name="accio" value="crear">
<div class="form-grid">
  <label for="c_usuari">Usuario</label>
  <input type="text" id="c_usuari" name="usuari" required maxlength="32" pattern="[A-Za-z0-9_][A-Za-z0-9_.\-]{0,31}">
  <label for="c_nova">Contraseña</label>
  <input type="password" id="c_nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  <span class="hint">Mínimo $CONTRASENYA_MIN caracteres</span>
  <label for="c_rep">Repite la contraseña</label>
  <input type="password" id="c_rep" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
</div>
<div class="form-actions"><button type="submit">Crear usuario</button></div>
</form>
</div>

<div class="card">
<h3>Cambiar la contraseña de un usuario</h3>
<form method="POST" action="usuaris-gestio.cgi" autocomplete="off">
<input type="hidden" name="accio" value="contrasenya">
<div class="form-grid">
  <label for="p_usuari">Usuario</label>
  <select id="p_usuari" name="usuari" required>
EOM
for u in "${USUARIS[@]}"; do
	u_html=$(fnc_web_html "$u")
	echo "<option value=\"$u_html\">$u_html</option>"
done
cat << EOM
  </select>
  <label for="p_nova">Contraseña nueva</label>
  <input type="password" id="p_nova" name="nova" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
  <label for="p_rep">Repite la contraseña nueva</label>
  <input type="password" id="p_rep" name="repeteix" required minlength="$CONTRASENYA_MIN" autocomplete="new-password">
</div>
<div class="form-actions"><button type="submit">Cambiar contraseña</button></div>
</form>
</div>
EOM

fnc_web_peu
