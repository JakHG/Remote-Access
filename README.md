# Demo: supervisión remota de un túnel de enfriamiento

Demostración de cómo se vería una máquina desde el celular o el PC, por internet y en solo lectura.
Interfaz en español y japonés (botón arriba a la derecha).

| Archivo | Qué es | Quién lo abre |
|---|---|---|
| `index.html` | Pantalla SCADA del túnel | El jefe o el cliente, en su celular o PC |
| `plc.html` | Panel del PLC simulado (hace el papel de la máquina) | Quien presenta la demo, en su PC |
| `sim.js` | Modelo del túnel, compartido por las dos páginas | — |

## Cómo se usa

1. Abre `plc.html` en tu PC y déjalo abierto. Arriba debe decir **ENVIANDO**.
2. Comparte el enlace de `index.html` (el panel lo muestra abajo, con el código de sala).
3. En el otro equipo, la pantalla pasa a **EN VIVO (MQTT)**.
4. Cambia la velocidad, abre la puerta o provoca una falla en el panel: aparece en la pantalla en un par de segundos.

Si el panel no está abierto, la pantalla funciona sola con una simulación local.

## Cómo viajan los datos

```
plc.html ──MQTT sobre WebSocket──► broker público de prueba ──► index.html
(PC del presentador)               (broker.hivemq.com)          (cualquier celular o PC)
```

En una máquina real, `plc.html` se reemplaza por el PLC con un módulo de comunicación o un mini PC,
y el broker público por uno privado con usuario, contraseña y cifrado.

## Importante

- El broker de prueba es público: cualquiera que conozca el código de sala puede leer o enviar datos. Solo datos de demostración.
- Es un sitio estático: sirve en GitHub Pages o Cloudflare Pages, sin compilación (carpeta raíz, sin comando de build).
