#!/bin/bash

source ../../scripts/utils/web_usuaris

NOM_HOST=$(hostname 2>/dev/null)
INICIAL=$(fnc_web_html "${USUARI_ACTUAL:0:1}")

ENLLAC_GESTIO=""
ENLLAC_DESINSTALAR=""
if [ "$USUARI_ACTUAL" = "$USUARI_ADMIN" ]; then
	ENLLAC_GESTIO="<a href=\"#\" onclick=\"return obreCompte('usuaris-gestio.cgi')\">Gestionar usuarios</a>"
	ENLLAC_DESINSTALAR="<a href=\"#\" class=\"compte-perill\" onclick=\"return obreCompte('usuaris-desinstalar.cgi')\">Desinstalar JSBach</a>"
fi

echo "Content-type: text/html; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

/bin/cat <<EOM
<!DOCTYPE html>
<html lang="es" class="main-layout">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>JSBach · $(fnc_web_html "$NOM_HOST")</title>
EOM

cat ../utils/styles.css

/bin/cat <<EOM
</head>
<body>
    <div class="container">
        <iframe src="/jsbach/main/index-admin.cgi" name="menu-general" class="header" scrolling="no"></iframe>
        <div class="main-content">
            <iframe src="/jsbach/main/blanc.cgi" name="menu" class="sidebar"></iframe>
            <iframe src="/jsbach/main/estat.cgi" name="body" class="body-content" onload="refrescaConfig()"></iframe>
        </div>
    </div>

    <!-- Menú de la cuenta (hamburguesa): fuera de los iframes para que no quede recortado -->
    <div class="compte-fons" onclick="tancaCompte()"></div>
    <div class="compte-menu" role="menu">
        <div class="compte-cap">
            <span class="avatar">$INICIAL</span>
            <div><b>$(fnc_web_html "$USUARI_ACTUAL")</b><br><span class="muted">Sesión iniciada</span></div>
        </div>
        <a href="#" onclick="return obreCompte('usuaris-contrasenya.cgi')">Cambiar contraseña</a>
        $ENLLAC_GESTIO
        $ENLLAC_DESINSTALAR
        <div class="compte-sep"></div>
        <a href="/jsbach/sortir" class="compte-sortir">Cerrar sesión</a>
    </div>

    <script>
    // Cada vez que cambia la página del centro se actualiza el aviso de "Guardar Config"
    function refrescaConfig(){
        try { var h = window.frames['menu-general']; if (h && h.estatConfig) h.estatConfig(); } catch (e) {}
    }
    function toggleCompte(){ document.documentElement.classList.toggle('compte-obert'); }
    function tancaCompte(){ document.documentElement.classList.remove('compte-obert'); }
    function obreCompte(pagina){
        window.frames['menu'].location.href='/jsbach/usuaris/usuaris-menu.cgi';
        window.frames['body'].location.href='/jsbach/usuaris/'+pagina;
        tancaCompte();
        return false;
    }
    document.addEventListener('keydown', function(e){ if (e.key === 'Escape') tancaCompte(); });
    </script>
</body>
</html>
EOM
