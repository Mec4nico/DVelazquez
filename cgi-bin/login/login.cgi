#!/bin/bash

# Página de login (accesible sin sesión). El formulario se envía a
# /dvelazquez/entrar, que Apache valida (mod_auth_form) contra el archivo de usuarios.

source ../../scripts/utils/web_comu

NOM_HOST=$(hostname 2>/dev/null)
VERSIO=$(sed -n 's/^VERSIO=//p' ../../scripts/utils/variables.conf 2>/dev/null)

missatge=""
case "$(fnc_web_get error)$(fnc_web_get sortit)" in
1) missatge="<div class=\"msg-error\">Usuario o contraseña incorrectos.</div>" ;;
*1) missatge="<div class=\"msg-ok\">Has cerrado la sesión.</div>" ;;
esac

echo "Content-type: text/html; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

/bin/cat <<EOM
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Iniciar sesión · DVelázquez</title>
<script>
// Si la sesión ha caducado dentro de un marco (menú o página), el login ocupa toda la ventana
if (window.top !== window.self) { window.top.location.href = window.location.href; }
</script>
EOM

cat ../utils/styles.css

/bin/cat <<EOM
</head>
<body class="login">
  <main class="login-caixa">
    <div class="login-marca">
      <span class="brand-logo login-logo">D</span>
      <div>
        <div class="login-nom">DVelázquez</div>
        <div class="muted">$(fnc_web_html "$NOM_HOST") · Router</div>
      </div>
    </div>

    <div class="card login-card">
      <h3>Iniciar sesión</h3>
      $missatge
      <form method="post" action="/dvelazquez/entrar" class="login-form">
        <label for="usuari">Usuario</label>
        <input type="text" id="usuari" name="httpd_username" autocomplete="username" autocapitalize="none" spellcheck="false" required autofocus>
        <label for="contrasenya">Contraseña</label>
        <input type="password" id="contrasenya" name="httpd_password" autocomplete="current-password" required>
        <button type="submit" class="login-boto">Entrar</button>
      </form>
    </div>

    <p class="login-peu muted"><span class="login-cadenat">&#128274;</span> Conexión cifrada (HTTPS) · DVelázquez v$(fnc_web_html "$VERSIO")</p>
  </main>
</body>
</html>
EOM
