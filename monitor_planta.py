#!/usr/bin/env python3
"""Monitor de consola de la planta de demostracion (solo lectura).

Se suscribe por MQTT al mismo topic que la pantalla web y muestra los tags en vivo.

    py -m pip install paho-mqtt
    py monitor_planta.py                 (sala por defecto)
    py monitor_planta.py --sala MI_SALA

Salir: Ctrl+C
"""
import argparse, json, os, socket, ssl, sys, time, threading, urllib.request
import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

ap = argparse.ArgumentParser()
ap.add_argument("--sala", default="tunel-demo-4821")
ap.add_argument("--host", default="broker.hivemq.com")
ap.add_argument("--port", type=int, default=8884)
ap.add_argument("--proxy", default="", help="proxy HTTP de la empresa, host:puerto (si no se indica, se usa el de Windows)")
ap.add_argument("--sin-tls", action="store_true", help="solo para pruebas con un broker local")
a = ap.parse_args()
TOPIC = f"demo-planta3/{a.sala}/estado"

os.system("")  # activa los colores ANSI en el cmd de Windows
R, B, DIM = "\x1b[0m", "\x1b[1m", "\x1b[2m"
GRN, YEL, RED, CYA, WHT, GRY, BLU, ORA = "\x1b[92m", "\x1b[93m", "\x1b[91m", "\x1b[96m", "\x1b[97m", "\x1b[90m", "\x1b[94m", "\x1b[33m"
W = 78
ALARMAS = {101: "P-101 bomba de agua: rele termico", 102: "XV-102 valvula de jarabe no abre", 103: "T-102 nivel bajo de jarabe",
           201: "M-201 agitador: sobrecarga", 301: "TT-301 temperatura de pasteurizacion baja, desvio activo",
           302: "TT-302 temperatura de salida alta", 401: "T-401 nivel bajo, llenadora en espera", 501: "M-501 llenadora: atasco de botellas"}
ST = {"run": (GRN, "MARCHA"), "wait": (YEL, "ESPERA"), "alarm": (RED, "FALLA ")}
FASE = {"fill": "LLENANDO", "mix": "MEZCLANDO", "xfer": "TRANSFIRIENDO", "stop": "DETENIDO"}
UNI = {"LT": "%", "FT": "L/min", "TT": "°C", "AT": "°Bx", "KT": "s", "TV": "%", "ST": "bpm", "QT": "", "JT": "kW"}

S = dict(conn="CONECTANDO", n=0, bytes=0, last=0.0, d=None, log=[], rate=[])
lock = threading.Lock()


def log(txt, col=GRY):
    S["log"].append(f"{GRY}{time.strftime('%H:%M:%S')}{R} {col}{txt}{R}")
    del S["log"][:-8]


def bar(v, n=22, col=CYA):
    f = int(round(max(0.0, min(1.0, v / 100)) * n))
    return f"{col}{'█' * f}{GRY}{'░' * (n - f)}{R}"


def tag(d, k, bad=False):
    u = "kg/h" if k == "FT-901" else UNI.get(k[:2], "")
    return f"{GRY}{k:<7}{R}{RED if bad else CYA}{d['tags'][k]:>7}{R} {DIM}{u:<6}{R}"


def eq(d, k):
    s = d["eq"][k]
    c, t = {"run": (GRN, "ON "), "stop": (GRY, "OFF"), "fault": (RED, "FLT"), "div": (YEL, "DIV")}[s]
    return f"{GRY}{k}{R} {c}{t}{R}  "


def area(d, i, nombre):
    c, t = ST[d["st"][i]]
    return f" {B}{WHT}{(i + 1) * 100} {nombre:<16}{R}{c}● {t}{R}  "


def draw():
    d, now = S["d"], time.time()
    edad = now - S["last"] if S["last"] else None
    vivo = edad is not None and edad < 6
    out = ["\x1b[H"]
    p = lambda s="": out.append(s + "\x1b[K\n")
    p(f"{B}{WHT} PLANTA DE BEBIDAS · LINEA 1 · MONITOR MQTT{R}{GRY}   {time.strftime('%Y-%m-%d %H:%M:%S')}{R}")
    p(f"{GRY}{'─' * W}{R}")
    cc = GRN if S["conn"] == "CONECTADO" else YEL
    p(f" broker {WHT}{a.host}:{a.port}{R}  {cc}● {S['conn']}{R}   datos " + (f"{GRN}● EN VIVO{R}" if vivo else f"{YEL}● ESPERANDO AL PLC{R}"))
    hz = len([t for t in S["rate"] if now - t < 10]) / 10
    p(f" topic  {WHT}{TOPIC}{R}")
    p(f" mensajes {CYA}{S['n']:>6}{R}   {CYA}{S['bytes'] / 1024:>8.1f}{R} kB   {CYA}{hz:.2f}{R} msg/s   ultimo hace {CYA}{'--' if edad is None else f'{edad:4.1f}'}{R} s")
    p(f"{GRY}{'─' * W}{R}")
    if not d:
        p()
        p(f"   {YEL}Sin datos todavia. Abre el panel del PLC simulado (plc.html) con la misma sala.{R}")
        for _ in range(15):
            p()
    else:
        T, c, al = d["tags"], d["cmd"], d["alarmas"]
        p(f" PLANTA {(GRN + 'EN MARCHA') if d['run'] else (YEL + 'DETENIDA')}{R}   llenadora {CYA}{c['bpm']}{R} bpm   SP past. {CYA}{c['spP']}{R} °C   SP frio {CYA}{c['spC']}{R} °C   {tag(d, 'JT-901')}")
        p()
        p(area(d, 0, "MATERIAS PRIMAS") + eq(d, "XV-101") + eq(d, "XV-102") + eq(d, "P-101") + eq(d, "P-102"))
        p(f"     T-101 agua    {bar(T['LT-101'], col=BLU)} {CYA}{T['LT-101']:>5}{R} %")
        p(f"     T-102 jarabe  {bar(T['LT-102'], col=ORA)} {(RED if 103 in al else CYA)}{T['LT-102']:>5}{R} %")
        p(area(d, 1, "MEZCLA") + eq(d, "M-201") + eq(d, "P-201") + f"lote {WHT}#{d['lote']}{R} {YEL}{FASE.get(d['fase'], '')}{R}")
        p(f"     T-201 mezcla  {bar(T['LT-201'], col=YEL)} {CYA}{T['LT-201']:>5}{R} %   " + tag(d, "AT-201"))
        p(area(d, 2, "PASTEURIZACION") + tag(d, "TT-301", 301 in al) + tag(d, "TT-302", 302 in al) + eq(d, "FDV-301"))
        p("     " + tag(d, "FT-301") + tag(d, "TV-301") + tag(d, "FT-901"))
        p(area(d, 3, "TANQUE PULMON") + eq(d, "P-401") + tag(d, "TT-401"))
        p(f"     T-401 pulmon  {bar(T['LT-401'], col=YEL)} {(RED if 401 in al else CYA)}{T['LT-401']:>5}{R} %")
        p(area(d, 4, "LLENADO") + tag(d, "ST-501") + tag(d, "QT-501") + tag(d, "QT-502"))
        p(f"{GRY}{'─' * W}{R}")
        if al:
            for x in al[:4]:
                p(f" {RED}{B}▲ {x}{R} {RED}{ALARMAS.get(x, 'alarma')}{R}")
        else:
            p(f" {GRN}✔ Sin alarmas activas{R}")
        for _ in range(4 - min(4, max(1, len(al)))):
            p()
    p(f"{GRY}{'─' * W}{R}")
    p(f" {DIM}EVENTOS{R}")
    for l in S["log"]:
        p(" " + l)
    for _ in range(8 - len(S["log"])):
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
            if d.get("v") != 3 or not all(k in d for k in ("tags", "eq", "st", "cmd", "alarmas")):
                return
        except Exception:
            log("mensaje descartado (no es JSON valido)", YEL); return
        prev = S["d"]
        S.update(d=d, n=S["n"] + 1, bytes=S["bytes"] + len(msg.payload), last=time.time())
        S["rate"].append(time.time()); del S["rate"][:-40]
        if prev:
            old, new = set(prev["alarmas"]), set(d["alarmas"])
            for x in sorted(new - old):
                log(f"ALARMA {x}: {ALARMAS.get(x, '')}", RED)
            for x in sorted(old - new):
                log(f"normalizada {x}: {ALARMAS.get(x, '')}", GRN)
            for k, n in (("bpm", "velocidad llenadora"), ("spP", "consigna pasteurizacion"), ("spC", "consigna enfriado"), ("run", "marcha de planta")):
                if prev["cmd"][k] != d["cmd"][k]:
                    log(f"{n}: {prev['cmd'][k]} -> {d['cmd'][k]}", CYA)
            if prev["fase"] != d["fase"]:
                log(f"lote #{d['lote']}: {FASE.get(d['fase'], d['fase'])}", GRY)


cli = mqtt.Client(CallbackAPIVersion.VERSION2, transport="websockets")
cli.ws_set_options(path="/mqtt")
if not a.sin_tls:
    cli.tls_set()
cli.on_connect, cli.on_disconnect, cli.on_message = on_connect, on_disconnect, on_message
cli.reconnect_delay_set(2, 20)
cli.on_connect_fail = lambda c, ud: log("no se pudo abrir la conexion, reintentando...", YEL)


def diagnostico():
    """Prueba la salida a internet y decide si hay que pasar por el proxy. Deja el motivo a la vista."""
    directo = False
    try:
        sk = socket.create_connection((a.host, a.port), timeout=5)
        directo = True
        log(f"salida directa a {a.host}:{a.port}: OK", GRN)
        if not a.sin_tls:
            try:
                ssl.create_default_context().wrap_socket(sk, server_hostname=a.host).close()
                log("certificado TLS: OK", GRN)
            except Exception as e:
                log(f"TLS rechazado: {e}"[:150], RED)
        else:
            sk.close()
    except Exception as e:
        log(f"salida directa bloqueada: {e}"[:150], YEL)
    px = a.proxy
    if not px and not directo:
        g = urllib.request.getproxies()
        px = (g.get("https") or g.get("http") or "").split("//")[-1].strip("/")
    if px and (a.proxy or not directo):
        try:
            import socks
        except ImportError:
            log(f"hay proxy ({px}) pero falta un paquete:  py -m pip install pysocks", RED)
            return
        h, _, pt = px.rpartition(":")
        cli.proxy_set(proxy_type=socks.HTTP, proxy_addr=h, proxy_port=int(pt or 8080))
        log(f"usando el proxy {px}", CYA)
    elif not directo:
        log("Windows no tiene proxy manual configurado; prueba con --proxy host:puerto", RED)


sys.stdout.write("\x1b[2J\x1b[?25l")
log(f"conectando a {a.host}:{a.port} ...")
diagnostico()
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
