# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/personalities.py – Personalidad de cada Bot según su dificultad.
"""Nombres, estilo y frases de cada Bot.

Todas las frases son plantillas instantáneas (sin API externas).
``{rival}`` y ``{pct}`` se rellenan con datos reales de la partida
calculados por el motor.
"""
from __future__ import annotations

from dataclasses import dataclass

BOT_PREFIX = "Alien "
_RESERVED = ("alien ", "bot ")   # «Bot …»: nombres de versiones anteriores


@dataclass(frozen=True)
class Personality:
    difficulty: str
    label: str
    names: tuple[str, ...]
    style: str
    lines: dict
    replies: tuple[str, ...]


NORMAL = Personality(
    difficulty="normal", label="Normal",
    names=("Juan", "Carlos", "Lucía"),
    style=("oportunista, relajado y bromista; habla como un amigo colombiano "
           "en una tarde de parqués, celebra la suerte y se ríe de sí mismo."),
    lines={
        "greet": ("¡Quiubo! Listo para el parqués, a ver cómo me va hoy.",
                  "¡Llegué yo! Suerte para todos… pero más para mí."),
        "my_capture": ("¡Tome pa' que lleve, {rival}! A la cárcel.",
                       "Uy, {rival}, qué pena… pero estaba regalada."),
        "captured_me": ("¡Ay no, {rival}! Con lo que me costó salir.",
                        "Bueno, {rival}, esa me dolió. Ya nos veremos."),
        "saw_capture": ("¡Uff, qué golpe le dieron a {rival}!",),
        "my_pair": ("¡Pares! Hoy sí estoy de buenas.",
                    "¡Eso! Otro tirito para mí."),
        "rival_pair": ("Qué suerte la de {rival}, hombre.",),
        "my_exit": ("¡Por fin salí de la cárcel! Cuídense.",),
        "rival_exit": ("Salió {rival}… a correr se dijo.",),
        "my_jail_fail": ("Tres intentos y nada. Estos dados están salados.",),
        "my_safe": ("Aquí en el seguro nadie me toca.",),
        "my_hallway": ("Ya voy entrando al pasillo, ¡casi casi!",),
        "my_goal": ("¡Una ficha coronada! Vamos que vamos.",),
        "rival_goal": ("Bien jugado, {rival}, pero esto no se acaba.",),
        "rival_risky": ("{rival}, esa ficha quedó muy solita… {pct} % de que "
                        "me la lleve.",),
        "crown": ("¡Tres pares! Ficha directo a la Meta, qué belleza.",),
        "win": ("¡Gané! Buena partida, gracias por jugar.",),
        "lose": ("Bien jugado. La próxima es la mía.",),
    },
    replies=("Jajaja, menos charla y más dados.",
             "Tranquilo, que esto apenas empieza.",
             "Ahí vamos, con fe en los dados.",
             "Eso dicen todos antes de ir a la cárcel."),
)

HARD = Personality(
    difficulty="hard", label="Difícil",
    names=("Javier", "Valentina", "Andrés"),
    style=("fría, analítica y muy competitiva; habla con seguridad de sus "
           "cálculos y planes (sin dar cifras) y respeta al rival sin dejar "
           "de retarlo."),
    lines={
        "greet": ("Calculé las 36 combinaciones de los dados. Empecemos.",
                  "Buena suerte: la van a necesitar contra las probabilidades."),
        "my_capture": ("Captura calculada, {rival}. Esa casilla no era segura.",
                       "{rival}, dejaste la ficha al alcance. Vuelve a la cárcel."),
        "captured_me": ("Buen tiro, {rival}. Era un riesgo asumido; no se repetirá.",
                        "Anotado, {rival}. Recalculando la partida."),
        "saw_capture": ("{rival} pagó caro esa casilla descubierta.",),
        "my_pair": ("Pares. Otro tiro que pienso aprovechar.",),
        "rival_pair": ("Suerte, {rival}. La estrategia pesa más que un par.",),
        "my_exit": ("Fichas fuera de la cárcel. Empieza mi plan.",),
        "rival_exit": ("{rival} sale de la cárcel. Ya ajusté mis cálculos.",),
        "my_jail_fail": ("Varianza. A largo plazo los números me favorecen.",),
        "my_safe": ("Posición asegurada: riesgo de captura, cero.",),
        "my_hallway": ("En el pasillo ya nadie puede capturarme.",),
        "my_goal": ("Ficha coronada, según lo previsto.",),
        "rival_goal": ("Bien, {rival}. Aún controlo el resto del tablero.",),
        "rival_risky": ("{rival}, esa jugada me deja {pct} % de capturarte. "
                        "Arriesgado.",),
        "crown": ("Tres pares seguidos: corono la ficha más conveniente.",),
        "win": ("Victoria. Las probabilidades no mienten. Buena partida.",),
        "lose": ("Bien jugado. Analizaré esta partida para la revancha.",),
    },
    replies=("Hablar no cambia las probabilidades.",
             "Interesante. Ya lo tenía previsto.",
             "Concéntrate en tus fichas; yo vigilo las mías.",
             "Veremos qué dicen los dados y los números."),
)

PERSONALITIES = {"normal": NORMAL, "hard": HARD}


def bot_name(difficulty: str, taken, exists=None) -> str:
    """Primer nombre libre para un Bot: «Alien» + nombre de persona
    (p. ej. «Alien Carlos»).  *exists(name)*: ¿ya es una cuenta?"""
    used = {str(n).casefold() for n in taken}
    pool = PERSONALITIES[difficulty].names + tuple(
        n for d, pers in PERSONALITIES.items() if d != difficulty for n in pers.names)
    free = [BOT_PREFIX + n for n in pool if (BOT_PREFIX + n).casefold() not in used]
    for name in free:
        if exists is None or not exists(name):
            return name
    return f"{(free or [BOT_PREFIX + pool[0]])[0]} {len(used) + 1}"


def is_reserved_name(username: str) -> bool:
    """Los humanos no pueden registrarse con nombres de Bot."""
    return str(username).casefold().startswith(_RESERVED)
