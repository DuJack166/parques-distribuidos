# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/__init__.py – Capa de IA generativa (Gemini / OpenAI), solo justificación.
"""Integración opcional con modelos de lenguaje.

La IA generativa **no decide jugadas ni calcula probabilidades**: recibe
la jugada que eligió el motor (``server/ai``) y las que descartó, y
redacta por qué es la mejor (los Bots no la usan).  Las claves se leen de variables de entorno en el
servidor y nunca se envían al cliente.  Sin clave, sin red o ante
cualquier error, el juego usa textos deterministas de respaldo.
"""
