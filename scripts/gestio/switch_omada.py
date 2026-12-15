#!/usr/bin/env python3
"""Copia de la configuración de un switch TP-Link Omada (SG2210MP y similares).

Entra en el CLI del switch por SSH o Telnet y le ordena subir su
configuración al TFTP del router:

    enable
    [copy running-config startup-config]      (si DVZ_DESA=1)
    copy startup-config tftp ip-address <servidor> filename <archivo>

Lo lanza "gestio tftp switch baixar". Los datos llegan por variables de
entorno (las contraseñas no se ven en la lista de procesos):

    DVZ_METODE    ssh | telnet
    DVZ_IP        IP del switch          DVZ_PORT     puerto (22 / 23)
    DVZ_USUARI    usuario                DVZ_CLAU     contraseña
    DVZ_ENABLE    contraseña de enable (vacía si el switch no pide)
    DVZ_SERVIDOR  IP del TFTP del router DVZ_FITXER   nombre del archivo
    DVZ_DESA      1 = guardar antes la configuración en uso del switch

Códigos de salida: 0 bien, 2 no conecta, 3 usuario o contraseña,
4 el switch no responde, 5 el switch da un error, 6 datos no válidos.
"""

import os
import pty
import re
import select
import signal
import socket
import sys
import time

E = os.environ
TEMPS_ORDRE = 90          # la copia por TFTP puede tardar
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][A-Za-z0-9]")
PROMPT = re.compile(r"(?:^|\n)[^\n]{0,60}[>#]\s*$")
PAGINA = re.compile(r"(?i)(--more--|press any key|q to quit)[^\n]*$")
ERR_AUTH = re.compile(r"(?i)(permission denied|authentication failed|login (invalid|incorrect|failed)|"
                      r"incorrect|invalid (user|password|login)|wrong (user|password)|access denied|"
                      r"user ?name or password)")
ERR_CONNEXIO = re.compile(r"(?i)(connection refused|no route to host|connection timed out|"
                          r"network is unreachable|could not resolve|connection closed by|"
                          r"connection reset|no matching (key exchange|host key|cipher|mac)|"
                          r"unable to negotiate|kex_exchange_identification)")
ERR_SWITCH = re.compile(r"(?i)(error|fail|invalid|unrecogni[sz]ed|incomplete|bad command|"
                        r"not exist|timeout|timed out|denied)")
USUARI = re.compile(r"(?i)(user ?name|user|login)\s*:\s*$")
CLAU = re.compile(r"(?i)password\s*:\s*$")


def surt(codi, text):
    print(text)
    sys.exit(codi)


def net(b):
    """Texto legible: sin colores, sin \r ni caracteres de control."""
    t = ANSI.sub(b"", b).decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    t = t.replace("\x08", "")
    return "".join(c for c in t if c == "\n" or c == "\t" or ord(c) >= 32)


class Ssh:
    def __init__(self, ip, port, usuari):
        args = ["ssh", "-tt", "-p", str(port), "-l", usuari,
                "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                "-o", "GlobalKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
                "-o", "PubkeyAuthentication=no", "-o", "GSSAPIAuthentication=no",
                "-o", "PreferredAuthentications=password,keyboard-interactive",
                "-o", "NumberOfPasswordPrompts=1", "-o", "ConnectTimeout=10",
                "-o", "ServerAliveInterval=15",
                # Switches con firmware antiguo: algoritmos que OpenSSH ya no ofrece
                "-o", "HostKeyAlgorithms=+ssh-rsa",
                "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1",
                "-o", "Ciphers=+aes128-cbc,aes256-cbc",
                ip]
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.environ["LC_ALL"] = "C"
            try:
                os.execvp("ssh", args)
            finally:
                os._exit(127)

    def llegir(self, temps):
        r, _, _ = select.select([self.fd], [], [], temps)
        if not r:
            return b""
        try:
            d = os.read(self.fd, 4096)
        except OSError:
            d = b""
        if not d:
            raise EOFError
        return d

    def escriu(self, text):
        os.write(self.fd, text.encode() + b"\r")

    def tanca(self):
        try:
            os.kill(self.pid, signal.SIGTERM)
            os.waitpid(self.pid, 0)
        except OSError:
            pass


class Telnet:
    IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
    ECHO, SGA = 1, 3

    def __init__(self, ip, port):
        try:
            self.s = socket.create_connection((ip, port), timeout=10)
        except socket.timeout:
            surt(2, f"Error: el switch {ip} no responde en el puerto {port} (Telnet)")
        except OSError as e:
            surt(2, f"Error: no se puede conectar con {ip}:{port} (Telnet): {e.strerror or e}")
        self.s.setblocking(False)
        self.resta = b""

    def negocia(self, d):
        """Quita las órdenes de Telnet (IAC) y contesta: solo eco y SGA."""
        d = self.resta + d
        self.resta = b""
        out, i = bytearray(), 0
        while i < len(d):
            c = d[i]
            if c != self.IAC:
                out.append(c)
                i += 1
                continue
            if i + 1 >= len(d):
                self.resta = d[i:]
                break
            o = d[i + 1]
            if o == self.IAC:
                out.append(self.IAC)
                i += 2
            elif o in (self.DO, self.DONT, self.WILL, self.WONT):
                if i + 2 >= len(d):
                    self.resta = d[i:]
                    break
                opc = d[i + 2]
                if o == self.DO:
                    resp = self.WILL if opc == self.SGA else self.WONT
                    self.s.sendall(bytes([self.IAC, resp, opc]))
                elif o == self.WILL:
                    resp = self.DO if opc in (self.ECHO, self.SGA) else self.DONT
                    self.s.sendall(bytes([self.IAC, resp, opc]))
                i += 3
            elif o == self.SB:
                fi = d.find(bytes([self.IAC, self.SE]), i + 2)
                if fi < 0:
                    self.resta = d[i:]
                    break
                i = fi + 2
            else:
                i += 2
        return bytes(out)

    def llegir(self, temps):
        r, _, _ = select.select([self.s], [], [], temps)
        if not r:
            return b""
        try:
            d = self.s.recv(4096)
        except (BlockingIOError, InterruptedError):
            return b""
        except OSError:
            d = b""
        if not d:
            raise EOFError
        return self.negocia(d)

    def escriu(self, text):
        self.s.sendall(text.encode() + b"\r\n")

    def tanca(self):
        try:
            self.s.close()
        except OSError:
            pass


class Sessio:
    def __init__(self, con):
        self.con = con
        self.buf = ""      # lo recibido desde la última espera

    def espera(self, patrons, temps):
        """Espera hasta que el final de lo recibido coincide con un patrón.
        patrons: [(regex, nom)]. Devuelve (nom, text). nom = "eof" | "temps"."""
        limit = time.monotonic() + temps
        while True:
            for rx, nom in patrons:
                if rx.search(self.buf):
                    # Un momento más por si llega más texto (un banner con # o >)
                    try:
                        d = self.con.llegir(0.4)
                    except EOFError:
                        d = b""
                    if d:
                        self.buf += net(d)
                        break
                    text, self.buf = self.buf, ""
                    return nom, text
            else:
                resta = limit - time.monotonic()
                if resta <= 0:
                    text, self.buf = self.buf, ""
                    return "temps", text
                try:
                    d = self.con.llegir(min(resta, 1.0))
                except EOFError:
                    text, self.buf = self.buf, ""
                    return "eof", text
                if d:
                    self.buf += net(d)
                    if PAGINA.search(self.buf):
                        self.con.escriu(" ")

    def ordre(self, text, temps=TEMPS_ORDRE):
        self.con.escriu(text)
        nom, sortida = self.espera([(PROMPT, "prompt")], temps)
        # Sin el eco de la orden ni el prompt final
        linies = [l.rstrip() for l in sortida.split("\n")]
        if linies and text in linies[0]:
            linies = linies[1:]
        if linies and PROMPT.search("\n" + linies[-1]):
            linies = linies[:-1]
        return nom, "\n".join(l for l in linies if l.strip())


def darrera(text, n=4):
    l = [x.strip() for x in text.split("\n") if x.strip()]
    return " · ".join(l[-n:])[:300]


def main():
    metode = E.get("DVZ_METODE", "ssh")
    ip = E.get("DVZ_IP", "")
    usuari = E.get("DVZ_USUARI", "")
    clau = E.get("DVZ_CLAU", "")
    enable = E.get("DVZ_ENABLE", "")
    servidor = E.get("DVZ_SERVIDOR", "")
    fitxer = E.get("DVZ_FITXER", "")
    try:
        port = int(E.get("DVZ_PORT") or (22 if metode == "ssh" else 23))
    except ValueError:
        port = 0
    if metode not in ("ssh", "telnet") or not ip or not usuari or not servidor or not fitxer \
            or not 0 < port < 65536:
        surt(6, "Error: faltan datos para conectar con el switch")

    if metode == "ssh":
        con = Ssh(ip, port, usuari)
    else:
        con = Telnet(ip, port)
    s = Sessio(con)
    try:
        # Inicio de sesión
        if metode == "telnet":
            nom, text = s.espera([(USUARI, "usuari"), (CLAU, "clau"), (PROMPT, "prompt")], 20)
            if nom == "usuari":
                con.escriu(usuari)
                nom, text = s.espera([(CLAU, "clau"), (PROMPT, "prompt")], 20)
        else:
            nom, text = s.espera([(CLAU, "clau"), (PROMPT, "prompt"), (ERR_CONNEXIO, "connexio")], 25)
        if nom in ("eof", "connexio"):
            if ERR_AUTH.search(text):
                surt(3, "Error: el switch rechaza el usuario o la contraseña")
            surt(2, f"Error: no se puede conectar con el switch {ip}:{port} ({metode.upper()}): {darrera(text, 2) or 'conexión cerrada'}")
        if nom == "temps":
            surt(4, f"Error: el switch {ip} no responde por {metode.upper()} (puerto {port}): ¿está activado {metode.upper()} en el switch?")
        if nom == "clau":
            con.escriu(clau)
            nom, text = s.espera([(PROMPT, "prompt"), (USUARI, "usuari"), (CLAU, "clau")], 25)
            if nom != "prompt" or ERR_AUTH.search(text):
                surt(3, "Error: el switch rechaza el usuario o la contraseña")
        print(f"Sesión iniciada en el switch {ip} ({metode.upper()})")

        # Modo privilegiado
        if text.rstrip().endswith(">"):
            con.escriu("enable")
            nom, text = s.espera([(PROMPT, "prompt"), (CLAU, "clau")], 20)
            if nom == "clau":
                con.escriu(enable)
                nom, text = s.espera([(PROMPT, "prompt"), (CLAU, "clau")], 20)
            if nom != "prompt" or not text.rstrip().endswith("#"):
                surt(3, "Error: el switch no deja pasar al modo privilegiado (enable): revisa la contraseña de enable")

        if E.get("DVZ_DESA") == "1":
            nom, sortida = s.ordre("copy running-config startup-config")
            if sortida:
                print(f"switch: {darrera(sortida)}")
            if nom != "prompt":
                surt(4, "Error: el switch no ha acabado de guardar su configuración")
            if ERR_SWITCH.search(sortida) and not re.search(r"(?i)\b(ok|succe)", sortida):
                surt(5, f"Error: el switch no ha podido guardar su configuración: {darrera(sortida)}")

        nom, sortida = s.ordre(f"copy startup-config tftp ip-address {servidor} filename {fitxer}")
        if sortida:
            print(f"switch: {darrera(sortida)}")
        if nom != "prompt":
            surt(4, "Error: el switch no ha acabado de enviar la configuración (tiempo agotado)")
        if ERR_SWITCH.search(sortida) and not re.search(r"(?i)\b(ok|succe)", sortida):
            surt(5, f"Error: el switch no ha podido enviar la configuración por TFTP: {darrera(sortida)}")
        try:
            con.escriu("exit")
            con.escriu("exit")
        except OSError:
            pass
        print("OK El switch ha enviado su configuración")
    finally:
        con.tanca()


if __name__ == "__main__":
    main()
