#!/bin/bash

# Desinstalar DVelázquez desde la web: solo la cuenta admin.
# Apache ya lo restringe (<Location .../usuaris-desinstalar.cgi> Require user admin)
# y aquí se vuelve a comprobar. Hay que escribir la frase de confirmación, que también
# comprueba el desinstalador (install/uninstall_dvz --web).

source ../../scripts/utils/web_usuaris

FRASE=$(sed -n 's/^FRASE_DESINSTALAR="\(.*\)"$/\1/p' ../../install/install_variables.conf 2>/dev/null)
FRASE="${FRASE:-Si estoy seguro de que deseo borrarlo}"

fnc_web_capcalera "Desinstalar DVelázquez"

fnc_web_titol "Desinstalar DVelázquez" "Borra el programa del PC y vuelve a la configuración por defecto de Ubuntu"

if [ "$USUARI_ACTUAL" != "$USUARI_ADMIN" ]; then
	fnc_web_error "Solo la cuenta $USUARI_ADMIN puede desinstalar DVelázquez."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Acción: desinstalar
######################################################################

fnc_web_llegir_post
if [ "$REQUEST_METHOD" = "POST" ]; then
	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petición rechazada: origen no válido."
	elif [ "$(fnc_web_camp accio)" != "desinstalar" ]; then
		fnc_web_error "Acción desconocida."
	elif [ "$(fnc_web_camp confirmacio)" != "$FRASE" ]; then
		fnc_web_error "La frase de confirmación no es correcta: no se ha desinstalado nada."
	elif ! fnc_usuari_verifica "$USUARI_ADMIN" "$(fnc_web_camp contrasenya)"; then
		# Se vuelve a pedir la contraseña: una sesión robada o abierta no basta
		fnc_web_error "La contraseña de $USUARI_ADMIN no es correcta: no se ha desinstalado nada."
	else
		# El desinstalador vuelve a comprobar la frase (install/uninstall_dvz --web).
		# Solo se manda tal cual si son palabras sencillas (letras y cifras separadas
		# por un espacio: el servicio separa por espacios y el desinstalador las vuelve
		# a juntar igual). Si no, va codificada %XX como el resto de texto libre
		# (el desinstalador tendría que decodificarla)
		if [[ "$FRASE" =~ ^[A-Za-z0-9]+( [A-Za-z0-9]+)*$ ]]; then
			frase_ordre="$FRASE"
		else
			frase_ordre=$(fnc_url "$FRASE")
		fi
		resposta=$(fnc_dvelazquez desinstalar confirmar "$frase_ordre")
		if [[ "$resposta" == OK* ]]; then
			# La página final sustituye toda la ventana (el menú y los marcos
			# dejarán de funcionar cuando se borre Apache)
			cat << 'EOM'
<div class="msg-ok">Desinstalación en marcha.</div>
<template id="final">
  <main class="login-caixa desinstal-final">
    <div class="login-marca">
      <span class="brand-logo login-logo">D</span>
      <div><div class="login-nom">DVelázquez</div><div class="muted">Desinstalación</div></div>
    </div>
    <div class="card login-card">
      <h3 id="d-titol">Desinstalando...</h3>
      <div id="d-estat" class="desinstal-estat"><span class="spinner"></span>Deteniendo el router y borrando los archivos</div>
      <ul class="desinstal-passos muted">
        <li>Router detenido: sin NAT ni bridge, IPv6 y NetworkManager vuelven a funcionar</li>
        <li>Servicio dvelazquez_srv, web, certificado y archivos borrados</li>
        <li>Paquetes que instaló DVelázquez desinstalados</li>
      </ul>
      <p class="muted">Registro: <code>/var/log/dvelazquez-desinstalacio.log</code></p>
    </div>
  </main>
</template>
<script>
(function () {
  var estils = document.querySelector("style").outerHTML;
  var html = document.getElementById("final").innerHTML;
  var comprova = "(" + function () {
    var fet = false;
    function acaba() {
      if (fet) return; fet = true;
      document.getElementById("d-titol").textContent = "DVelázquez se ha desinstalado";
      document.getElementById("d-estat").innerHTML = "<span class=\"ok-gran\">&#10004;</span>El PC vuelve a tener la configuración por defecto de Ubuntu. Ya puedes cerrar esta pestaña.";
    }
    setInterval(function () {
      fetch("/dvelazquez/login/login.cgi", { cache: "no-store", redirect: "manual" })
        .then(function (r) { if (r.status === 404 || r.status >= 500) acaba(); })
        .catch(acaba);
    }, 2000);
  } + ")();";
  var doc = window.top.document;
  doc.open();
  doc.write("<!DOCTYPE html><html lang=\"es\"><head><meta charset=\"utf-8\"><title>DVelázquez · Desinstalación</title>" +
    estils + "</head><body class=\"login\">" + html + "<scr" + "ipt>" + comprova + "</scr" + "ipt></body></html>");
  doc.close();
})();
</script>
EOM
			fnc_web_peu
			exit 0
		else
			fnc_web_error "No se ha podido iniciar la desinstalación: ${resposta:-$MSG_SENSE_RESPOSTA}"
		fi
	fi
fi

######################################################################
###  Página
######################################################################

fnc_desc_pla() {
	local tipus valor
	while IFS='|' read -r tipus valor; do
		valor=$(fnc_web_html "$valor")
		case "$tipus" in
		router) echo "<li><b>Router</b>: $valor</li>" ;;
		servei) echo "<li><b>Servicio</b>: $valor</li>" ;;
		web) echo "<li><b>Web</b>: $valor</li>" ;;
		fitxers) echo "<li><b>Archivos</b>: <code>$valor</code></li>" ;;
		paquet) PAQUETS+="<span class=\"chip\">$valor</span> " ;;
		es-mante) MANTE+="<li>$valor</li>" ;;
		modul) MODULS+="<span class=\"chip\">$valor</span> " ;;
		lloc) LLOCS+="<span class=\"chip\">$valor</span> " ;;
		registre) REGISTRE="$valor" ;;
		esac
	done
}

PAQUETS="" MODULS="" LLOCS="" REGISTRE="" MANTE=""
echo "<div class=\"card zona-perill\"><h3>Zona peligrosa</h3>"
echo "<p>Desinstala DVelázquez por completo. <b>No se puede deshacer.</b> Se hará lo siguiente:</p>"
echo "<ul class=\"desinstal-passos\">"
fnc_desc_pla < <(fnc_dvelazquez desinstalar pla)
[ -n "$PAQUETS" ] && echo "<li><b>Paquetes que instaló DVelázquez</b> (se desinstalan, junto con las dependencias que instaló y que ya no usa nada): $PAQUETS</li>"
[ -n "$MANTE" ] && echo "<li><b>Paquetes que se mantienen</b> porque los usan otros programas:<ul>$MANTE</ul></li>"
[ -n "$MODULS" ] && echo "<li><b>Módulos de Apache</b> que activó (se desactivan): $MODULS</li>"
[ -n "$LLOCS" ] && echo "<li><b>Sitio por defecto de Apache</b> (se vuelve a activar): $LLOCS</li>"
echo "</ul>"
[ -n "$REGISTRE" ] && echo "<p class=\"muted\">Según el registro de la instalación: <code>$(fnc_web_html "$REGISTRE")</code>. La carpeta donde hiciste el <code>git clone</code> no se borra.</p>"
echo "<button type=\"button\" class=\"btn-perill\" id=\"obre-desinstal\">Desinstalar DVelázquez...</button>"
echo "</div>"

FRASE_HTML=$(fnc_web_html "$FRASE")
cat << EOM
<dialog id="dialeg-desinstal" class="dialeg">
  <form method="POST" action="usuaris-desinstalar.cgi" autocomplete="off">
    <h3>Desinstalar DVelázquez</h3>
    <p>Se borrará DVelázquez de este PC y se volverá a la configuración por defecto de Ubuntu. La web dejará de funcionar.</p>
    <label for="confirmacio">Para confirmar, escribe: <b class="frase">$FRASE_HTML</b></label>
    <input type="text" id="confirmacio" name="confirmacio" spellcheck="false" autocapitalize="off" data-frase="$FRASE_HTML">
    <label for="contrasenya-d">Contraseña de admin</label>
    <input type="password" id="contrasenya-d" name="contrasenya" autocomplete="current-password" required>
    <input type="hidden" name="accio" value="desinstalar">
    <div class="dialeg-botons">
      <button type="button" class="btn-sm" id="cancela-desinstal">Cancelar</button>
      <button type="submit" class="btn-perill" id="ok-desinstal" disabled>OK</button>
    </div>
  </form>
</dialog>
<script>
(function () {
  var d = document.getElementById("dialeg-desinstal");
  var camp = document.getElementById("confirmacio");
  var ok = document.getElementById("ok-desinstal");
  document.getElementById("obre-desinstal").addEventListener("click", function () {
    camp.value = ""; ok.disabled = true; d.showModal(); camp.focus();
  });
  document.getElementById("cancela-desinstal").addEventListener("click", function () { d.close(); });
  camp.addEventListener("input", function () { ok.disabled = camp.value !== camp.getAttribute("data-frase"); });
  d.querySelector("form").addEventListener("submit", function (e) {
    if (camp.value !== camp.getAttribute("data-frase")) { e.preventDefault(); return; }
    ok.disabled = true; ok.textContent = "Desinstalando...";
  });
})();
</script>
EOM

fnc_web_peu
