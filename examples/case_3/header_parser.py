"""Caso 3: construir y parsear una cabecera binaria con << y >>.

Diseñamos un encabezado compacto de 20 bits con este layout:

    [version:3][type:5][flags:2][payload_length:10]

Este patrón es común en protocolos binarios (IoT, multimedia, mensajería) para
ahorrar espacio y mantener el parseo muy rápido.
"""

from __future__ import annotations

from dataclasses import dataclass

import typer


def divider(title: str) -> None:
    typer.secho(f"\n══ {title} ══", fg=typer.colors.BLUE, bold=True)


def bullet(icon: str, text: str, *, color: typer.colors.Color | None = None) -> None:
    typer.secho(f"{icon} {text}", fg=color)


VERSION_BITS = 3
TYPE_BITS = 5
FLAGS_BITS = 2
PAYLOAD_BITS = 10

PAYLOAD_SHIFT = 0
FLAGS_SHIFT = PAYLOAD_SHIFT + PAYLOAD_BITS
TYPE_SHIFT = FLAGS_SHIFT + FLAGS_BITS
VERSION_SHIFT = TYPE_SHIFT + TYPE_BITS

VERSION_MASK = (1 << VERSION_BITS) - 1
TYPE_MASK = (1 << TYPE_BITS) - 1
FLAGS_MASK = (1 << FLAGS_BITS) - 1
PAYLOAD_MASK = (1 << PAYLOAD_BITS) - 1


@dataclass
class Header:
    version: int
    message_type: int
    payload_length: int
    encrypted: bool
    compressed: bool


def _validate_range(name: str, value: int, max_value: int) -> None:
    if not 0 <= value <= max_value:
        raise ValueError(f"{name} fuera de rango (0-{max_value}): {value}")


def build_header(
    *,
    version: int,
    message_type: int,
    payload_length: int,
    encrypted: bool = False,
    compressed: bool = False,
) -> int:
    """Construye el entero de cabecera ubicando cada campo con «<<».

    - version ocupa 3 bits altos del campo
    - message_type ocupa 5 bits
    - flags usa 2 bits (bit0=encrypted, bit1=compressed)
    - payload_length usa 10 bits (hasta 1023 bytes de cuerpo)
    """
    _validate_range("version", version, VERSION_MASK)
    _validate_range("message_type", message_type, TYPE_MASK)
    _validate_range("payload_length", payload_length, PAYLOAD_MASK)

    flags = int(encrypted) | (int(compressed) << 1)

    header = (
        (version << VERSION_SHIFT)
        | (message_type << TYPE_SHIFT)
        | (flags << FLAGS_SHIFT)
        | payload_length
    )
    return header


def parse_header(raw_header: int) -> Header:
    """Extrae cada parte desplazando con «>>» y enmascarando.

    Mover los bits a la derecha los coloca en la posición 0, donde una máscara
    simple (0b111, 0b11111, etc.) permite leer el valor original.
    """
    payload_length = raw_header & PAYLOAD_MASK
    flags = (raw_header >> FLAGS_SHIFT) & FLAGS_MASK
    message_type = (raw_header >> TYPE_SHIFT) & TYPE_MASK
    version = (raw_header >> VERSION_SHIFT) & VERSION_MASK

    encrypted = bool(flags & 0b01)
    compressed = bool(flags & 0b10)

    return Header(
        version=version,
        message_type=message_type,
        payload_length=payload_length,
        encrypted=encrypted,
        compressed=compressed,
    )


def pretty_binary(raw_header: int) -> str:
    """Representación con separación visual de los campos."""
    bits = f"{raw_header:020b}"
    return f"{bits[:3]}|{bits[3:8]}|{bits[8:10]}|{bits[10:]}"  # vvv|ttttt|ff|llllllllll


def demo() -> None:
    """Construye y parsea cabeceras con salida estilizada mediante Typer."""
    data_header = build_header(
        version=3,
        message_type=2,
        payload_length=512,
        encrypted=True,
        compressed=False,
    )
    parsed = parse_header(data_header)

    divider("Cabecera construida con <<")
    bullet(
        "📦",
        f"valor={data_header} binario={pretty_binary(data_header)} (vvv|ttttt|ff|llllllllll)",
        color=typer.colors.BRIGHT_WHITE,
    )

    divider("Parseo con >> y máscaras")
    bullet(
        "🔍",
        f"version={parsed.version}, type={parsed.message_type}, payload_length={parsed.payload_length}, "
        f"encrypted={parsed.encrypted}, compressed={parsed.compressed}",
        color=typer.colors.GREEN,
    )

    handshake = build_header(
        version=1,
        message_type=1,
        payload_length=0,
        encrypted=False,
        compressed=False,
    )
    keepalive = build_header(
        version=1,
        message_type=2,
        payload_length=8,
        encrypted=False,
        compressed=True,
    )

    divider("Cabeceras típicas en un protocolo binario")
    for name, value in ("handshake", handshake), ("keepalive", keepalive):
        header = parse_header(value)
        bullet(
            "🛰️",
            f"{name:9s}: raw=0b{value:020b} version={header.version} "
            f"type={header.message_type} len={header.payload_length} "
            f"enc={header.encrypted} comp={header.compressed}",
            color=typer.colors.BRIGHT_BLACK,
        )

    bullet(
        "💡",
        "Así se modelan cabeceras en redes, streaming o firmware: << posiciona cada "
        "campo y >> permite reconstruirlos sin estructuras adicionales. De esta manera" \
        ", se puede saber rápidamente qué tipo de mensaje se recibe y cómo procesarlo.",
        color=typer.colors.YELLOW,
    )


if __name__ == "__main__":
    typer.run(demo)
