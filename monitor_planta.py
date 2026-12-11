#!/usr/bin/env python3
"""Monitor de consola de la planta de demostracion (solo lectura).

Se suscribe por MQTT al mismo topic que la pantalla web y muestra los tags en vivo.

    pip install paho-mqtt
    python monitor_planta.py                 (sala por defecto)
    python monitor_planta.py --sala MI_SALA

Salir: Ctrl+C
"""
import argparse, json, os, sys, time, threading
import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

ap = argparse.ArgumentParser()
ap.add_argument("--sala", default="tunel-demo-4821")
ap.add_argument("--host", default="broker.hivemq.com")
ap.add_argument("--port", type=int, default=8884)
ap.add_argument("--sin-tls", action="store_true", help="solo para pruebas con un broker local")
a = ap.parse_args()
TOPIC = f"demo-planta/{a.sala}/estado"

os.system("")  # activa los colores ANSI en el cmd de Windows
R, B, DIM = "\x1b[0m", "\x1b[1m", "\x1b[2m"
GRN, YEL, RED, CYA, WHT, GRY = "\x1b[92m", "\x1b[93m", "\x1b[91m", "\x1b[96m", "\x1b[97m", "\x1b[90m"
W = 78
ALARMAS = {101: "Mezcladora: sobrecarga del motor", 201: "Fermentacion: humedad baja",
           301: "Horno: falla de llama, quemador zona 2", 302: "Horno: temperatura baja en zona 2",
           401: "Tunel: ventilador zona 2, rele termico", 402: "Tunel: puerta de inspeccion abierta",
           403: "Tunel: temperatura de salida sobre el limite", 501: "Envasadora: atasco, linea bloqueada",
           601: "Tunel: deshielo en curso (aviso)"}
ST = {"run": (GRN, "MARCHA"), "wait": (YEL, "ESPERA"), "alarm": (RED, "FALLA ")}

S = dict(conn="CONECTANDO", n=0, bytes=0, last=0.0, d=None, log=[], t0=time.time(), rate=[])
lock = threading.Lock()


def log(txt, col=GRY):
    S["log"].append(f"{GRY}{time.strftime('%H:%M:%S')}{R} {col}{txt}{R}")
    del S["log"][:-6]


def bar(v, lo, hi, n=16, col=CYA):
    k = max(0.0, min(1.0, (v - lo) / (hi - lo)))
    f = int(round(k * n))
    return f"{col}{'█' * f}{GRY}{'░' * (n - f)}{R}"


def tag(name, val, unit, bad=False):
    return f"{GRY}{name:<7}{R}{RED if bad else CYA}{val:>7}{R} {DIM}{unit:<6}{R}"


def area(num, nombre, st):
    c, t = ST.get(st, (GRY, "------"))
    return f" {B}{WHT}{num} {nombre:<13}{R}{c}● {t}{R}  "


def draw():
    d, now = S["d"], time.time()
    edad = now - S["last"] if S["last"] else None
    vivo = edad is not None and edad < 6
    out = ["\x1b[H"]
    p = lambda s="": out.append(s + "\x1b[K\n")
    p(f"{B}{WHT} PLANTA DE PANIFICACION · LINEA 1 · MONITOR MQTT{R}{GRY}   {time.strftime('%Y-%m-%d %H:%M:%S')}{R}")
    p(f"{GRY}{'─' * W}{R}")
    cc = GRN if S["conn"] == "CONECTADO" else YEL
    p(f" broker {WHT}{a.host}:{a.port}{R}  {cc}● {S['conn']}{R}   datos "
      + (f"{GRN}● EN VIVO{R}" if vivo else f"{YEL}● ESPERANDO AL PLC{R}"))
    hz = len([t for t in S["rate"] if now - t < 10]) / 10
    p(f" topic  {WHT}{TOPIC}{R}")
    p(f" mensajes {CYA}{S['n']:>6}{R}   {CYA}{S['bytes'] / 1024:>8.1f}{R} kB   {CYA}{hz:.2f}{R} msg/s   "
      f"ultimo hace {CYA}{'--' if edad is None else f'{edad:4.1f}'}{R} s")
    p(f"{GRY}{'─' * W}{R}")
    if not d:
        p()
        p(f"   {YEL}Sin datos todavia. Abre el panel del PLC simulado (plc.html) con la misma sala.{R}")
        for _ in range(12):
            p()
    else:
        pr, sv = d["proc"], d["serv"]
        m, f, h, u, e = pr["mez"], pr["fer"], pr["hor"], pr["tun"], pr["env"]
        linea = f"{GRN}EN MARCHA{R}" if d.get("mueve") else (f"{RED}BLOQUEADA{R}" if d.get("run") else f"{YEL}DETENIDA{R}")
        p(f" LINEA {linea}   {tag('VFD', d['hz'], 'Hz')}{tag('PROD', sv['pzh'], 'pz/h')}{tag('POT', sv['kw'], 'kW')}{tag('AIRE', sv['aire'], 'bar')}")
        p()
        p(area(100, "MEZCLADO", m["st"]) + tag("ST-101", m["rpm"], "rpm") + tag("IT-101", m.get("amp", 0), "A") + tag("TT-102", m["tm"], "°C"))
        p(f"     lote #{m['lote']}  {bar(m['prog'], 0, 1, 30)} {int(m['prog'] * 100):>3} %   silo {m.get('silo', '--')} %")
        p(area(200, "FERMENTACION", f["st"]) + tag("TT-201", f["t"], "°C") + tag("MT-201", f["hr"], "%HR", f["st"] == "alarm") + tag("KT-201", f["min"], "min"))
        p(area(300, "HORNEADO", h["st"]) + "".join(tag(f"TT-30{i + 1}", z, "°C", h["st"] == "alarm" and i == 1) for i, z in enumerate(h["z"])))
        p("     " + "  ".join(f"Z{i + 1} {bar(z, 60, 240, 14, YEL)} {(GRN+'ON '+R) if q else (RED+'OFF'+R)}" for i, (z, q) in enumerate(zip(h["z"], h["q"])))
          + f"  gas {h['gas']} m3/h")
        hot = u["tout"] > u["lim"]
        p(area(400, "ENFRIAMIENTO", u["st"]) + "".join(tag(f"TT-40{i + 1}", z, "°C") for i, z in enumerate(u["z"])))
        p(f"     salida {bar(u['tout'], 0, 40, 20, RED if hot else CYA)} {RED if hot else CYA}{u['tout']:>5}{R} °C (lim {u['lim']})"
          f"   comp {'ON ' if u['comp'] else 'OFF'}  puerta {'ABIERTA' if u['puerta'] else 'cerrada'}")
        p(area(500, "ENVASADO", e["st"]) + tag("ST-501", e["ppm"], "p/min") + tag("QT-502", e["cajas"], "cajas") + tag("QT-501", e["rech"], "rech."))
        p(f"{GRY}{'─' * W}{R}")
        al = [c for c in d.get("alarmas", [])]
        if al:
            for c in al[:4]:
                col = YEL if c >= 600 else RED
                p(f" {col}{B}▲ {c}{R} {col}{ALARMAS.get(c, 'alarma')}{R}")
        else:
            p(f" {GRN}✔ Sin alarmas activas{R}")
        for _ in range(4 - min(4, max(1, len(al)))):
            p()
    p(f"{GRY}{'─' * W}{R}")
    p(f" {DIM}EVENTOS{R}")
    for l in S["log"]:
        p(" " + l)
    for _ in range(6 - len(S["log"])):
        p()
    p(f"{GRY} Solo lectura · Ctrl+C para salir{R}")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


def on_connect(c, ud, flags, rc, props):
    with lock:
        if rc.is_failure:
            S["conn"] = "RECHAZADO"; log(f"conexion rechazada: {rc}", RED)
        else:
            S["conn"] = "CONECTADO"; log(f"conectado al broker, suscrito a {TOPIC}", GRN)
            c.subscribe(TOPIC)


def on_disconnect(c, ud, flags, rc, props):
    with lock:
        S["conn"] = "RECONECTANDO"; log("conexion perdida, reintentando...", YEL)


def on_message(c, ud, msg):
    with lock:
        try:
            d = json.loads(msg.payload)
            if d.get("v") != 2 or "proc" not in d:
                return
        except Exception:
            log("mensaje descartado (no es JSON valido)", YEL); return
        prev = S["d"]
        S.update(d=d, n=S["n"] + 1, bytes=S["bytes"] + len(msg.payload), last=time.time())
        S["rate"].append(time.time()); del S["rate"][:-40]
        old, new = set(prev.get("alarmas", [])) if prev else set(), set(d.get("alarmas", []))
        for x in sorted(new - old):
            log(f"ALARMA {x}: {ALARMAS.get(x, '')}", YEL if x >= 600 else RED)
        for x in sorted(old - new):
            log(f"normalizada {x}: {ALARMAS.get(x, '')}", GRN)
        if prev and prev["hz"] != d["hz"]:
            log(f"velocidad de linea {prev['hz']} -> {d['hz']} Hz", CYA)


cli = mqtt.Client(CallbackAPIVersion.VERSION2, transport="websockets")
cli.ws_set_options(path="/mqtt")
if not a.sin_tls:
    cli.tls_set()
cli.on_connect, cli.on_disconnect, cli.on_message = on_connect, on_disconnect, on_message
cli.reconnect_delay_set(2, 20)
sys.stdout.write("\x1b[2J\x1b[?25l")
log(f"conectando a {a.host}:{a.port} ...")
try:
    cli.connect_async(a.host, a.port, keepalive=30)
    cli.loop_start()
    while True:
        with lock:
            draw()
        time.sleep(0.5)
except KeyboardInterrupt:
    pass
finally:
    cli.loop_stop()
    sys.stdout.write("\x1b[?25h\x1b[0m\n")
