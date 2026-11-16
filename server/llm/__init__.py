# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/__init__.py – Capa de IA generativa (Gemini / OpenAI), solo redacción.
"""Integración opcional con modelos de lenguaje.

La IA generativa **no decide jugadas ni calcula probabilidades**: recibe
los resultados del motor (``server/ai``) y reescribe el consejo del
recomendador (los Bots no la usan).  Las claves se leen de variables de entorno en el
servidor y nunca se envían al cliente.  Sin clave, sin red o ante
cualquier error, el juego usa textos deterministas de respaldo.
"""
