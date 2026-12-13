#!/bin/bash

# Desinstal·lar JSBach des de la web: només el compte admin.
# Apache ja ho restringeix (<Location .../usuaris-desinstalar.cgi> Require user admin)
# i aquí es torna a comprovar. Cal escriure la frase de confirmació, que també
# comprova el desinstal·lador (install/uninstall_jsb --web).

source ../../scripts/utils/web_usuaris

FRASE=$(sed -n 's/^FRASE_DESINSTALAR="\(.*\)"$/\1/p' ../../install/install_variables.conf 2>/dev/null)
FRASE="${FRASE:-Si estoy seguro de que deseo borrarlo}"

fnc_web_capcalera "Desinstal·lar JSBach"

fnc_web_titol "Desinstal·lar JSBach" "Esborra el programa del PC i torna a la configuració per defecte d'Ubuntu"

if [ "$USUARI_ACTUAL" != "$USUARI_ADMIN" ]; then
	fnc_web_error "Només el compte $USUARI_ADMIN pot desinstal·lar JSBach."
	fnc_web_peu
	exit 0
fi

######################################################################
###  Acció: desinstal·lar
######################################################################

fnc_web_llegir_post
if [ "$REQUEST_METHOD" = "POST" ]; then
	if ! fnc_web_mateix_origen; then
		fnc_web_error "Petició rebutjada: origen no vàlid."
	elif [ "$(fnc_web_camp accio)" != "desinstalar" ]; then
		fnc_web_error "Acció desconeguda."
	elif [ "$(fnc_web_camp confirmacio)" != "$FRASE" ]; then
		fnc_web_error "La frase de confirmació no és correcta: no s'ha desinstal·lat res."
	else
		resposta=$(fnc_jsbach desinstalar confirmar "$FRASE")
		if [[ "$resposta" == OK* ]]; then
			# La pàgina final substitueix tota la finestra (el menú i els marcs
			# deixaran de funcionar quan s'esborri Apache)
			cat << 'EOM'
<div class="msg-ok">Desinstal·lació en marxa.</div>
<template id="final">
  <main class="login-caixa desinstal-final">
    <div class="login-marca">
      <span class="brand-logo login-logo">J</span>
      <div><div class="login-nom">JSBach</div><div class="muted">Desinstal·lació</div></div>
    </div>
    <div class="card login-card">
      <h3 id="d-titol">S'està desinstal·lant...</h3>
      <div id="d-estat" class="desinstal-estat"><span class="spinner"></span>Aturant el router i esborrant els fitxers</div>
      <ul class="desinstal-passos muted">
        <li>Router aturat: sense NAT ni bridge, IPv6 i NetworkManager tornen a funcionar</li>
        <li>Servei jsbach_srv, web, certificat i fitxers esborrats</li>
        <li>Paquets que va instal·lar JSBach desinstal·lats</li>
      </ul>
      <p class="muted">Registre: <code>/var/log/jsbach-desinstalacio.log</code></p>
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
      document.getElementById("d-titol").textContent = "JSBach s'ha desinstal·lat";
      document.getElementById("d-estat").innerHTML = "<span class=\"ok-gran\">&#10004;</span>El PC torna a tenir la configuració per defecte d'Ubuntu. Ja pots tancar aquesta pestanya.";
    }
    setInterval(function () {
      fetch("/jsbach/login/login.cgi", { cache: "no-store", redirect: "manual" })
        .then(function (r) { if (r.status === 404 || r.status >= 500) acaba(); })
        .catch(acaba);
    }, 2000);
  } + ")();";
  var doc = window.top.document;
  doc.open();
  doc.write("<!DOCTYPE html><html lang=\"ca\"><head><meta charset=\"utf-8\"><title>JSBach · Desinstal·lació</title>" +
    estils + "</head><body class=\"login\">" + html + "<scr" + "ipt>" + comprova + "</scr" + "ipt></body></html>");
  doc.close();
})();
</script>
EOM
			fnc_web_peu
			exit 0
		else
			fnc_web_error "No s'ha pogut iniciar la desinstal·lació: $resposta"
		fi
	fi
fi

######################################################################
###  Pàgina
######################################################################

fnc_desc_pla() {
	local tipus valor
	while IFS='|' read -r tipus valor; do
		valor=$(fnc_web_html "$valor")
		case "$tipus" in
		router) echo "<li><b>Router</b>: $valor</li>" ;;
		servei) echo "<li><b>Servei</b>: $valor</li>" ;;
		web) echo "<li><b>Web</b>: $valor</li>" ;;
		fitxers) echo "<li><b>Fitxers</b>: <code>$valor</code></li>" ;;
		paquet) PAQUETS+="<span class=\"chip\">$valor</span> " ;;
		es-mante) MANTE+="<li>$valor</li>" ;;
		modul) MODULS+="<span class=\"chip\">$valor</span> " ;;
		lloc) LLOCS+="<span class=\"chip\">$valor</span> " ;;
		registre) REGISTRE="$valor" ;;
		esac
	done
}

PAQUETS="" MODULS="" LLOCS="" REGISTRE="" MANTE=""
echo "<div class=\"card zona-perill\"><h3>Zona perillosa</h3>"
echo "<p>Desinstal·la JSBach completament. <b>No es pot desfer.</b> Es farà això:</p>"
echo "<ul class=\"desinstal-passos\">"
fnc_desc_pla < <(fnc_jsbach desinstalar pla)
[ -n "$PAQUETS" ] && echo "<li><b>Paquets que va instal·lar JSBach</b> (es desinstal·len, amb les dependències que va instal·lar i ja no fa servir res): $PAQUETS</li>"
[ -n "$MANTE" ] && echo "<li><b>Paquets que es mantenen</b> perquè els fan servir altres programes:<ul>$MANTE</ul></li>"
[ -n "$MODULS" ] && echo "<li><b>Mòduls d'Apache</b> que va activar (es desactiven): $MODULS</li>"
[ -n "$LLOCS" ] && echo "<li><b>Lloc per defecte d'Apache</b> (es torna a activar): $LLOCS</li>"
echo "</ul>"
[ -n "$REGISTRE" ] && echo "<p class=\"muted\">Segons el registre de la instal·lació: <code>$(fnc_web_html "$REGISTRE")</code>. La carpeta on vas fer el <code>git clone</code> no s'esborra.</p>"
echo "<button type=\"button\" class=\"btn-perill\" id=\"obre-desinstal\">Desinstal·lar JSBach...</button>"
echo "</div>"

FRASE_HTML=$(fnc_web_html "$FRASE")
cat << EOM
<dialog id="dialeg-desinstal" class="dialeg">
  <form method="POST" action="usuaris-desinstalar.cgi" autocomplete="off">
    <h3>Desinstal·lar JSBach</h3>
    <p>S'esborrarà JSBach d'aquest PC i es tornarà a la configuració per defecte d'Ubuntu. La web deixarà de funcionar.</p>
    <label for="confirmacio">Per confirmar, escriu: <b class="frase">$FRASE_HTML</b></label>
    <input type="text" id="confirmacio" name="confirmacio" spellcheck="false" autocapitalize="off" data-frase="$FRASE_HTML">
    <input type="hidden" name="accio" value="desinstalar">
    <div class="dialeg-botons">
      <button type="button" class="btn-sm" id="cancela-desinstal">Cancel·lar</button>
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
    ok.disabled = true; ok.textContent = "Desinstal·lant...";
  });
})();
</script>
EOM

fnc_web_peu
