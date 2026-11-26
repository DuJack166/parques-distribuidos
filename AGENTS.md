# Reglas de Ingeniería para el Agente (Proyecto Parqués Distribuido)

## 1. Restricciones Obligatorias de Arquitectura
- **Lenguaje del Servidor:** Python 3.11+ estricto.
- **Comunicación de Red:** Uso obligatorio de las librerías estándar `socket` (TCP) y `threading` (un hilo por cliente conectado). Prohibido reemplazar los sockets nativos por HTTP REST puro para la lógica del juego.
- **Autoridad del Servidor:** Toda la lógica de validación de movimientos, dados, capturas y turnos reside en `server/board_engine.py`. El cliente (`client/`) solo pinta el estado recibido y envía intenciones de movimiento al arrastrar fichas.
- **Concurrencia y Bloqueos:** Usar `threading.Semaphore(1)` y `threading.Lock()` en `server/turn_manager.py` para garantizar que solo el jugador en turno pueda ejecutar jugadas mientras los demás están bloqueados.
- **Sincronización:** Implementar el Algoritmo de Berkeley en `server/sync_berkeley.py` al iniciar cada partida.

## 2. Metodología de Trabajo (ODD = SDD + IDD + TDD)
1. Antes de modificar cualquier archivo en `server/` o `client/`, lee `docs/SPEC.md` y `docs/PROTOCOL.md`.
2. Ningún módulo se considera terminado hasta que sus pruebas unitarias en `tests/` pasen en verde ejecutando `pytest`.
3. No implementes funciones no solicitadas. Mantén los archivos por debajo de 250 líneas para preservar la modularidad.
4. Añade un comentario de cabecera en cada archivo generado indicando su trazabilidad con IA para cumplir con el requisito de referenciación académica.

## 3. Bots e Inteligencia Artificial (Nota 2)
- **Bots solo a petición del jugador:** se añaden en la pre-sala (1 a 3, dificultad Normal o Difícil). Cada Bot es un **cliente TCP real** (`server/bots/bot_client.py`, un hilo y un `socket` propios) que usa el mismo protocolo, semáforo y validación del servidor que un humano. Un Bot nunca accede al motor ni al generador de dados del servidor.
- **Lógica determinista separada de la IA generativa:** las decisiones (Bots y recomendador) salen de `server/ai/` (Expecti-Maxⁿ con probabilidades exactas sobre los 36 tiros). Los modelos de lenguaje (`server/llm/`) solo redactan la justificación («¿Por qué?») de la jugada que eligió el motor, comparándola con las opciones que el motor descartó y usando solo sus datos; nunca eligen jugadas ni aportan cifras. Los Bots no usan IA generativa (juegan y chatean solo con el motor y sus frases de personalidad).
- **Claves:** `GEMINI_API_KEY` / `OPENAI_API_KEY` se leen de variables de entorno en el servidor; prohibido enviarlas al cliente, registrarlas en logs o subirlas al repositorio. Toda llamada a la IA es asíncrona, con tiempo máximo y respaldo determinista.
- **Pruebas sin red:** los tests usan proveedores simulados (`AI_PROVIDER=none` en `tests/conftest.py`).
