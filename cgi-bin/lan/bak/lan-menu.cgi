#!/bin/bash


/bin/cat << EOM

<html>
<head>
<meta http-equiv=Content-Type content="text/html; charset=windows-1252">
<meta content="MSHTML 6.00.2900.3660" name=GENERATOR> 

EOM
cat ../utils/styles.css
/bin/cat << EOM

</head>
<body>
<h2>LAN</h2>

<h4><a href="/dvelazquez/lan/lan.cgi?comand=iniciar&" target="body">iniciar</a></h4>
<h4><a href="/dvelazquez/lan/lan.cgi?comand=aturar&" target="body">aturar</a></h4>
<h4><a href="/dvelazquez/lan/lan.cgi?comand=estat&" target="body">estat</a></h4>
<h4><a href="/dvelazquez/lan/lan_configurar_vlan.cgi" target="body">configurar vlan</a></h4>
<h4><a href="/dvelazquez/lan/lan_configurar_bridge.cgi" target="body">configurar bridge</a></h4>
</body>
</html>

EOM
