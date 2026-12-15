#!/usr/bin/env python3
"""Monitor -> Tráfico por equipo y por VLAN: ayudante de monitor_trafic.

Lee los contadores de la tabla nftables "inet dvelazquez_trafic" (salida de
"nft -j list table", por la entrada estándar), calcula cuánto ha pasado desde
la lectura anterior y lo guarda en SQLite. También contesta las consultas de la
web. Lo llama monitor_trafic con los argumentos ya validados; no usa librerías
fuera de las de Python 3.

  recollir <bd> <estat.json> <wan>        lee la entrada estándar (nft -j)
  base <estat.json>                       lee la entrada estándar: punto de partida (tabla nueva)
  ara <ara.json> <estat.json> <noms>      lee la entrada estándar: velocidad ahora
  serie <bd> <clau> <periode>
  top <bd> <n> <periode> <noms>
  dades <bd> <periode> <n> <noms>
  resum <bd> <estat.json>
  buidar <bd>

Claves de la base de datos (columna k):
  tot          Internet (lo que sale y entra por la WAN)
  if:<ifc>     una interfaz de la LAN (br0.1, br1.10, wg0...)
  ip:<ip>      un equipo de la LAN
Columnas: puja = bytes que ha enviado (subida), baixa = bytes que ha recibido (bajada).

Tablas: m1 (puntos de 1 minuto, 25 h), m15 (puntos de 15 minutos, 8 días),
mostres / mostres15 (minutos en los que hubo recogida: lo que no está es un
hueco, no un cero) y equips (interfaz y última vez de cada IP).
"""

import json
import os
import re
import sqlite3
import sys
import time

RETENCIO_M1 = 25 * 3600          # 24 h y un margen
RETENCIO_M15 = 8 * 86400         # 7 días y un margen
MAX_IPS = 500                    # IPs que se guardan por recogida (las que más tráfico tienen)
MAX_FORAT = 3900                 # más tiempo sin recoger: lo acumulado no se reparte (se descarta)
PERIODES = {                     # segundos de la ventana, paso de cada punto, tabla
    "1h": (3600, 60, "m1"),
    "24h": (86400, 300, "m1"),
    "7d": (7 * 86400, 1800, "m15"),
}
RE_IP = re.compile(r"^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$")
RE_IFC = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")
RE_NOM = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS m1 (t INTEGER NOT NULL, k TEXT NOT NULL, puja INTEGER NOT NULL, baixa INTEGER NOT NULL, PRIMARY KEY (t, k)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS m1_k ON m1 (k, t);
CREATE TABLE IF NOT EXISTS m15 (t INTEGER NOT NULL, k TEXT NOT NULL, puja INTEGER NOT NULL, baixa INTEGER NOT NULL, PRIMARY KEY (t, k)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS m15_k ON m15 (k, t);
CREATE TABLE IF NOT EXISTS mostres (t INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS mostres15 (t INTEGER PRIMARY KEY, n INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS equips (ip TEXT PRIMARY KEY, ifc TEXT NOT NULL, vist INTEGER NOT NULL);
"""


def surt(text, codi=1):
    print(text)
    sys.exit(codi)


######################################################################
###  nftables
######################################################################

def llegir_nft(text):
    """(handle de la tabla, {"conjunt|clau": bytes}) de "nft -j list table" """
    try:
        dades = json.loads(text)
    except ValueError:
        surt("Error: la salida de nft no es JSON")
    handle = None
    valors = {}
    for o in dades.get("nftables", []):
        if not isinstance(o, dict):
            continue
        if "table" in o:
            handle = o["table"].get("handle")
        elif "set" in o:
            s = o["set"]
            nom = s.get("name", "")
            for it in s.get("elem") or []:
                if not isinstance(it, dict) or "elem" not in it:
                    continue
                e = it["elem"]
                clau = e.get("val")
                if isinstance(clau, dict) and "concat" in clau:
                    parts = [str(x) for x in clau["concat"]]
                elif isinstance(clau, str):
                    parts = [clau]
                else:
                    continue
                # Solo lo que esperamos: IPv4 e interfaces con nombre normal
                if nom in ("if_entra", "if_surt"):
                    if len(parts) != 1 or not RE_IFC.match(parts[0]):
                        continue
                elif nom in ("ip_puja", "ip_baixa"):
                    if len(parts) != 2 or not RE_IP.match(parts[0]) or not RE_IFC.match(parts[1]):
                        continue
                else:
                    continue
                comptador = e.get("counter")
                if not isinstance(comptador, dict):
                    # Por si otra versión de nft lo pone en una lista de sentencias
                    comptador = next((s["counter"] for s in e.get("stmt") or [] if isinstance(s, dict) and isinstance(s.get("counter"), dict)), {})
                try:
                    b = int(comptador.get("bytes", 0))
                except (TypeError, ValueError):
                    continue
                valors[nom + "|" + "|".join(parts)] = max(b, 0)
    if handle is None:
        surt("Error: no está la tabla de contadores")
    return handle, valors


def llegir_json(cami):
    try:
        with open(cami, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("v"), dict):
            return d
    except (OSError, ValueError):
        pass
    return None


def escriure_json(cami, d):
    tmp = cami + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"))
    os.chmod(tmp, 0o600)
    os.replace(tmp, cami)


def deltes(estat, handle, valors):
    """Bytes desde la lectura anterior por cada contador.
    Sin lectura anterior: punto de partida (nada). Tabla nueva (otro handle):
    todo lo contado es nuevo. Contador más pequeño que antes (se ha vuelto a
    crear el elemento): cuenta desde cero. Elemento nuevo: todo es nuevo."""
    if estat is None:
        return None
    if estat.get("handle") != handle:
        return dict(valors)
    ant = estat["v"]
    d = {}
    for k, v in valors.items():
        p = ant.get(k)
        if p is None or v < p:
            d[k] = v
        else:
            d[k] = v - p
    return d


def agrupa(d, wan):
    """{clau_bd: [puja, baixa]} y {ip: interfaz} a partir de los deltas"""
    sumes = {}
    ifc_ip = {}
    max_ip = {}

    def suma(k, i, n):
        if n > 0:
            sumes.setdefault(k, [0, 0])[i] += n

    for k, n in d.items():
        parts = k.split("|")
        conj = parts[0]
        if conj == "if_entra":
            # Lo que entra al router por una interfaz: subida de esa red (bajada si es la WAN)
            if parts[1] == wan:
                suma("tot", 1, n)
            else:
                suma("if:" + parts[1], 0, n)
        elif conj == "if_surt":
            if parts[1] == wan:
                suma("tot", 0, n)
            else:
                suma("if:" + parts[1], 1, n)
        elif conj in ("ip_puja", "ip_baixa"):
            ip, ifc = parts[1], parts[2]
            if ifc == wan:
                continue
            suma("ip:" + ip, 0 if conj == "ip_puja" else 1, n)
            if n > max_ip.get(ip, -1):
                max_ip[ip] = n
                ifc_ip[ip] = ifc
    # Como mucho MAX_IPS equipos por recogida (los que más han movido)
    ips = sorted((k for k in sumes if k.startswith("ip:")), key=lambda k: -(sumes[k][0] + sumes[k][1]))
    for k in ips[MAX_IPS:]:
        del sumes[k]
    return sumes, ifc_ip


######################################################################
###  Base de datos
######################################################################

def obre(bd):
    os.umask(0o077)               # la base de datos y su -wal / -shm, solo root
    if os.path.dirname(bd):
        os.makedirs(os.path.dirname(bd), mode=0o750, exist_ok=True)
    nova = not os.path.exists(bd)
    c = sqlite3.connect(bd, timeout=10)
    if nova:
        os.chmod(bd, 0o600)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.executescript(ESQUEMA)
    return c


def obre_lectura(bd):
    if not os.path.exists(bd):
        return None
    try:
        c = sqlite3.connect("file:" + bd + "?mode=ro", uri=True, timeout=10)
        c.execute("SELECT 1 FROM m1 LIMIT 1")
        return c
    except sqlite3.Error:
        return None


def guarda(c, ara, sumes, ifc_ip, dt):
    """Guarda los bytes en los minutos que ha durado (normalmente uno)"""
    m = int(ara // 60 * 60)
    n = 1
    if dt and dt > 90:
        n = min(int(round(dt / 60.0)), 65)
    minuts = [m - 60 * i for i in range(n - 1, -1, -1)]
    with c:
        for t in minuts:
            if c.execute("INSERT OR IGNORE INTO mostres (t) VALUES (?)", (t,)).rowcount == 1:
                c.execute("INSERT INTO mostres15 (t, n) VALUES (?, 1) ON CONFLICT (t) DO UPDATE SET n = n + 1", (t // 900 * 900,))
        for k, (p, b) in sumes.items():
            for i, t in enumerate(minuts):
                # Reparto entero: lo que sobra va al último minuto
                pp = p // n + (p % n if i == n - 1 else 0)
                bb = b // n + (b % n if i == n - 1 else 0)
                if pp == 0 and bb == 0:
                    continue
                for taula, tt in (("m1", t), ("m15", t // 900 * 900)):
                    c.execute(f"INSERT INTO {taula} (t, k, puja, baixa) VALUES (?, ?, ?, ?) "
                              "ON CONFLICT (t, k) DO UPDATE SET puja = puja + excluded.puja, baixa = baixa + excluded.baixa",
                              (tt, k, pp, bb))
        for ip, ifc in ifc_ip.items():
            if "ip:" + ip in sumes:
                c.execute("INSERT INTO equips (ip, ifc, vist) VALUES (?, ?, ?) "
                          "ON CONFLICT (ip) DO UPDATE SET ifc = excluded.ifc, vist = excluded.vist", (ip, ifc, int(ara)))
        # Se borra lo que ya no se enseña
        c.execute("DELETE FROM m1 WHERE t < ?", (m - RETENCIO_M1,))
        c.execute("DELETE FROM mostres WHERE t < ?", (m - RETENCIO_M1,))
        c.execute("DELETE FROM m15 WHERE t < ?", (m - RETENCIO_M15,))
        c.execute("DELETE FROM mostres15 WHERE t < ?", (m - RETENCIO_M15,))
        c.execute("DELETE FROM equips WHERE vist < ?", (m - RETENCIO_M15,))


######################################################################
###  Órdenes
######################################################################

def ordre_base(estat_cami):
    handle, valors = llegir_nft(sys.stdin.read())
    # Tabla recién creada: lo que cuente a partir de ahora es nuevo
    escriure_json(estat_cami, {"handle": handle, "t": time.time(), "v": {}})
    print("OK")


def ordre_recollir(bd, estat_cami, wan):
    if wan != "-" and not RE_IFC.match(wan):
        wan = "-"
    handle, valors = llegir_nft(sys.stdin.read())
    ara = time.time()
    estat = llegir_json(estat_cami)
    d = deltes(estat, handle, valors)
    escriure_json(estat_cami, {"handle": handle, "t": ara, "v": valors})
    if d is None:
        print("OK Punto de partida (la próxima recogida ya guardará datos)")
        return
    dt = None
    if estat.get("handle") == handle:
        dt = ara - float(estat.get("t") or ara)
        if dt > MAX_FORAT:
            print(f"OK Demasiado tiempo sin recoger ({int(dt)} s): se vuelve a empezar")
            return
    sumes, ifc_ip = agrupa(d, wan)
    c = obre(bd)
    guarda(c, ara, sumes, ifc_ip, dt)
    c.close()
    tot = sumes.get("tot", [0, 0])
    nips = sum(1 for k in sumes if k.startswith("ip:"))
    print(f"OK Recogido: {nips} equipo(s), Internet {tot[1]} B bajada / {tot[0]} B subida")


def llegir_noms(cami):
    """ip -> nombre: concesiones del DHCP (y clientes de la VPN)"""
    noms = {}
    if cami and cami != "-":
        try:
            with open(cami, encoding="utf-8", errors="replace") as f:
                for linia in f:
                    p = linia.split()
                    # expira mac ip nombre id
                    if len(p) >= 4 and RE_IP.match(p[2]) and p[3] != "*" and RE_NOM.match(p[3]):
                        noms[p[2]] = p[3]
        except OSError:
            pass
    vpn = os.environ.get("TRAFIC_VPN_CONF", "")
    if vpn:
        try:
            with open(vpn, encoding="utf-8", errors="replace") as f:
                for linia in f:
                    if linia.startswith("VPN_CLIENT="):
                        p = linia[11:].strip().split("|")
                        if len(p) >= 2:
                            ip = p[1].split("/")[0]
                            if RE_IP.match(ip) and RE_NOM.match(p[0]) and ip not in noms:
                                noms[ip] = p[0]
        except OSError:
            pass
    return noms


def ordre_ara(ara_cami, estat_cami, noms_cami):
    handle, valors = llegir_nft(sys.stdin.read())
    ara = time.time()
    ant = llegir_json(ara_cami)
    # Dos peticiones casi a la vez (dos pestañas): la misma respuesta
    if ant and ant.get("handle") == handle and 0 <= ara - float(ant.get("t", 0)) < 2 and isinstance(ant.get("sortida"), str):
        sys.stdout.write(ant["sortida"])
        return
    ref = None
    for cand in (ant, llegir_json(estat_cami)):
        if cand and cand.get("handle") == handle:
            dt = ara - float(cand.get("t", 0))
            if 1 <= dt <= 300:
                ref = cand
                break
    linies = [f"t|{int(ara)}"]
    if ref is None:
        dt = 0.0
        d = {}
    else:
        dt = ara - float(ref["t"])
        d = deltes(ref, handle, valors)
    wan = os.environ.get("TRAFIC_WAN", "-")
    if not RE_IFC.match(wan):
        wan = "-"
    sumes, ifc_ip = agrupa(d, wan)
    linies.append(f"dt|{dt:.1f}")

    def bps(n):
        return int(round(n * 8 / dt)) if dt > 0 else 0

    tot = sumes.get("tot", [0, 0])
    linies.append(f"tot|{bps(tot[0])}|{bps(tot[1])}")
    # Todas las interfaces de la LAN vistas, aunque ahora no muevan nada
    ifcs = set()
    for k in valors:
        conj, _, resta = k.partition("|")
        if conj in ("if_entra", "if_surt") and resta != wan:
            ifcs.add(resta)
    for ifc in sorted(ifcs):
        p, b = sumes.get("if:" + ifc, [0, 0])
        linies.append(f"if|{ifc}|{bps(p)}|{bps(b)}")
    noms = llegir_noms(noms_cami)
    ips = sorted((k for k in sumes if k.startswith("ip:")), key=lambda k: -(sumes[k][0] + sumes[k][1]))
    for k in ips[:50]:
        ip = k[3:]
        p, b = sumes[k]
        linies.append(f"ip|{ip}|{ifc_ip.get(ip, '')}|{bps(p)}|{bps(b)}|{noms.get(ip, '')}")
    sortida = "\n".join(linies) + "\n"
    escriure_json(ara_cami, {"handle": handle, "t": ara, "v": valors, "sortida": sortida})
    sys.stdout.write(sortida)


def finestra(periode, ara=None):
    segons, pas, taula = PERIODES[periode]
    ara = time.time() if ara is None else ara
    fins = int(ara // pas * pas)
    des = fins - segons + pas
    return segons, pas, taula, des, fins


def cobertura(c, taula, pas, des):
    """{inicio del punto: segundos con recogida}"""
    if taula == "m1":
        q = "SELECT (t / ?) * ? AS b, COUNT(*) FROM mostres WHERE t >= ? GROUP BY b"
    else:
        q = "SELECT (t / ?) * ? AS b, SUM(n) FROM mostres15 WHERE t >= ? GROUP BY b"
    return {b: n * 60 for b, n in c.execute(q, (pas, pas, des))}


def serie(c, taula, pas, des, k):
    q = f"SELECT (t / ?) * ? AS b, SUM(puja), SUM(baixa) FROM {taula} WHERE k = ? AND t >= ? GROUP BY b ORDER BY b"
    return c.execute(q, (pas, pas, k, des)).fetchall()


def capcalera(pas, des, fins):
    print(f"pas|{pas}")
    print(f"des|{des}")
    print(f"fins|{fins}")


def ordre_serie(bd, clau, periode):
    _, pas, taula, des, fins = finestra(periode)
    capcalera(pas, des, fins)
    c = obre_lectura(bd)
    if c is None:
        print("suma|0|0")
        return
    cob = cobertura(c, taula, pas, des)
    files = {b: (p, bb) for b, p, bb in serie(c, taula, pas, des, clau)}
    sp = sb = 0
    for b in sorted(set(cob) | set(files)):
        p, bb = files.get(b, (0, 0))
        sp += p
        sb += bb
        print(f"{b}|{cob.get(b, 0)}|{p}|{bb}")
    print(f"suma|{sp}|{sb}")


def top(c, taula, des, n):
    q = (f"SELECT substr(k, 4), SUM(puja), SUM(baixa) FROM {taula} WHERE t >= ? AND k LIKE 'ip:%' "
         "GROUP BY k ORDER BY SUM(puja) + SUM(baixa) DESC LIMIT ?")
    files = c.execute(q, (des, n)).fetchall()
    ifc = dict(c.execute("SELECT ip, ifc FROM equips").fetchall())
    return [(ip, ifc.get(ip, ""), p, b) for ip, p, b in files]


def ordre_top(bd, n, periode, noms_cami):
    _, pas, taula, des, fins = finestra(periode)
    c = obre_lectura(bd)
    if c is None:
        return
    noms = llegir_noms(noms_cami)
    for ip, ifc, p, b in top(c, taula, des, int(n)):
        print(f"{ip}|{ifc}|{p}|{b}|{noms.get(ip, '')}")


def ordre_dades(bd, periode, n, noms_cami):
    """Todo lo que necesita la gráfica de un periodo, de una vez"""
    _, pas, taula, des, fins = finestra(periode)
    capcalera(pas, des, fins)
    print(f"ara|{int(time.time())}")
    c = obre_lectura(bd)
    if c is None:
        return
    for b, s in sorted(cobertura(c, taula, pas, des).items()):
        print(f"c|{b}|{s}")
    claus = [r[0] for r in c.execute(f"SELECT DISTINCT k FROM {taula} WHERE t >= ? AND (k = 'tot' OR k LIKE 'if:%') ORDER BY k", (des,))]
    noms = llegir_noms(noms_cami)
    tops = top(c, taula, des, int(n))
    claus += ["ip:" + ip for ip, _, _, _ in tops]
    for k in claus:
        sp = sb = 0
        for b, p, bb in serie(c, taula, pas, des, k):
            sp += p
            sb += bb
            print(f"s|{k}|{b}|{p}|{bb}")
        if not k.startswith("ip:"):
            print(f"suma|{k}|{sp}|{sb}")
    for ip, ifc, p, b in tops:
        print(f"top|{ip}|{ifc}|{p}|{b}|{noms.get(ip, '')}")


def ordre_resum(bd, estat_cami):
    """Estado de la base de datos: clave|valor"""
    estat = llegir_json(estat_cami)
    print(f"darrera|{int(estat['t']) if estat else ''}")
    mida = 0
    for sufix in ("", "-wal"):
        try:
            mida += os.path.getsize(bd + sufix)
        except OSError:
            pass
    print(f"mida|{mida}")
    c = obre_lectura(bd)
    if c is None:
        print("primer|")
        print("equips_24h|0")
        print("minuts_24h|0")
        return
    ara = time.time()
    primer = c.execute("SELECT MIN(t) FROM mostres15").fetchone()[0]
    print(f"primer|{primer or ''}")
    print("equips_24h|%d" % c.execute("SELECT COUNT(DISTINCT k) FROM m1 WHERE t >= ? AND k LIKE 'ip:%'", (ara - 86400,)).fetchone()[0])
    print("minuts_24h|%d" % c.execute("SELECT COUNT(*) FROM mostres WHERE t >= ?", (ara - 86400,)).fetchone()[0])


def ordre_buidar(bd):
    if os.path.exists(bd):
        c = obre(bd)
        with c:
            for t in ("m1", "m15", "mostres", "mostres15", "equips"):
                c.execute(f"DELETE FROM {t}")
        c.execute("VACUUM")
        c.close()
    print("OK")


def main(a):
    if not a:
        surt("Error: falta la orden")
    o = a[0]
    if o == "recollir" and len(a) == 4:
        ordre_recollir(a[1], a[2], a[3])
    elif o == "base" and len(a) == 2:
        ordre_base(a[1])
    elif o == "ara" and len(a) == 4:
        ordre_ara(a[1], a[2], a[3])
    elif o == "serie" and len(a) == 4 and a[3] in PERIODES:
        ordre_serie(a[1], a[2], a[3])
    elif o == "top" and len(a) == 5 and a[2].isdigit() and a[3] in PERIODES:
        ordre_top(a[1], a[2], a[3], a[4])
    elif o == "dades" and len(a) == 5 and a[2] in PERIODES and a[3].isdigit():
        ordre_dades(a[1], a[2], a[3], a[4])
    elif o == "resum" and len(a) == 3:
        ordre_resum(a[1], a[2])
    elif o == "buidar" and len(a) == 2:
        ordre_buidar(a[1])
    else:
        surt("Error: orden no válida")


if __name__ == "__main__":
    main(sys.argv[1:])
