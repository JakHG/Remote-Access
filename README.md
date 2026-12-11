# Demo: supervisión remota de una planta de bebidas

Demostración de cómo se vería una planta desde el celular o el PC, por internet y en solo lectura.
Interfaz en español y japonés (botón arriba a la derecha).

Cinco áreas de proceso: tanques de materias primas, mezcla por lotes con agitador, pasteurizador de placas,
tanque pulmón y llenadora de botellas. En PC se ven en fila; en tablet, 3+2; en celular, en columna.

Los datos viajan como diccionario de tags (`LT-101`, `TT-301`, `P-201`...), igual que en un SCADA real.

| Archivo | Qué es | Quién lo abre |
|---|---|---|
| `index.html` | Pantalla SCADA de la planta | El jefe o el cliente, en su celular o PC |
| `plc.html` | Panel del PLC simulado (hace el papel de las máquinas) | Quien presenta la demo, en su PC |
| `sim.js` | Modelo de la planta, compartido por las dos páginas | — |

## Cómo se usa

1. Abre `plc.html` en tu PC y déjalo abierto. Arriba debe decir **ENVIANDO**.
2. Comparte el enlace de `index.html` (el panel lo muestra abajo, con el código de sala).
3. En el otro equipo, la pantalla pasa a **EN VIVO (MQTT)**.
4. Cambia la velocidad o las consignas, o provoca una falla en el panel: aparece en la pantalla en un par de segundos.

Si el panel no está abierto, la pantalla funciona sola con una simulación local.

## Cómo viajan los datos

```
plc.html ──MQTT sobre WebSocket──► broker público de prueba ──► index.html
(PC del presentador)               (broker.hivemq.com)          (cualquier celular o PC)
```

En una planta real, `plc.html` se reemplaza por los PLC con un módulo de comunicación o un mini PC,
y el broker público por uno privado con usuario, contraseña y cifrado.

## Importante

- El broker de prueba es público: cualquiera que conozca el código de sala puede leer o enviar datos. Solo datos de demostración.
- Es un sitio estático: sirve en GitHub Pages o Cloudflare Pages, sin compilación.

## Monitor de consola (opcional)

`monitor_planta.py` muestra la planta en vivo en una ventana de comandos, solo lectura.

```
py -m pip install paho-mqtt
py monitor_planta.py
```
