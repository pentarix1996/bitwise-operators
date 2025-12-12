"""Caso 2: serializar/deserializar un color RGB con << y >>.

Cada canal ocupa 8 bits. Con desplazamientos colocamos el rojo en el byte
superior, el verde en el medio y el azul en el inferior, generando un entero
de 24 bits que puede almacenarse en una base de datos, enviarse a un LED o
viajar por un socket de red.
"""

from __future__ import annotations

import typer


def divider(title: str) -> None:
    typer.secho(f"\n══ {title} ══", fg=typer.colors.MAGENTA, bold=True)


def bullet(icon: str, text: str, *, color: typer.colors.Color | None = None) -> None:
    typer.secho(f"{icon} {text}", fg=color)


def swatch(rgb: tuple[int, int, int]) -> str:
    """Devuelve un bloque coloreado (fg truecolor) compatible con Click/Typer."""
    r, g, b = rgb
    return typer.style("██", fg=(r, g, b), bold=True)


def pack_rgb(red: int, green: int, blue: int) -> int:
    """Empaqueta los 3 canales en un entero.

    Layout: [rrrrrrrr][gggggggg][bbbbbbbb]
    """
    for name, value in ("red", red), ("green", green), ("blue", blue):
        if not 0 <= value <= 255:
            raise ValueError(f"canal {name} fuera de rango 0-255: {value}")

    return (red << 16) | (green << 8) | blue


def unpack_rgb(packed: int) -> tuple[int, int, int]:
    """Extrae cada canal usando >> para moverlo a los bits bajos y 0xFF como máscara."""
    red = (packed >> 16) & 0xFF
    green = (packed >> 8) & 0xFF
    blue = packed & 0xFF
    return red, green, blue


def to_hex(packed: int) -> str:
    """Representación estilo CSS (#RRGGBB)."""
    return f"#{packed:06X}"


def lerp_channel(start: int, end: int, t: float) -> int:
    """Interpolación lineal de un canal (0-255)."""
    return int(start + (end - start) * t)


def make_gradient_line(
    start: tuple[int, int, int], end: tuple[int, int, int], length: int
) -> list[int]:
    """Crea una línea 1D de píxeles interpolados, serializados en 24 bits.

    Cada píxel usa pack_rgb (<<) y queda listo para enviarse como lista de enteros
    a un display o para guardarse en un buffer binario.
    """
    if length < 2:
        raise ValueError("La línea necesita al menos 2 puntos para interpolar")

    pixels: list[int] = []
    for i in range(length):
        t = i / (length - 1)
        r = lerp_channel(start[0], end[0], t)
        g = lerp_channel(start[1], end[1], t)
        b = lerp_channel(start[2], end[2], t)
        pixels.append(pack_rgb(r, g, b))
    return pixels


def demo() -> None:
    """Muestra el flujo pack/unpack con salidas estilizadas usando Typer."""
    original = (0, 255, 0)
    packed = pack_rgb(*original)
    recovered = unpack_rgb(packed)

    divider("Empaquetado con <<")
    bullet(
        "🎨",
        f"original={original} -> entero=0x{packed:06X} (0b{packed:024b})",
        color=typer.colors.BRIGHT_WHITE,
    )
    bullet(
        "#️⃣ ",
        f"hex: {to_hex(packed)} color {swatch(original)}",
    )

    divider("Desempaquetado con >> y 0xFF")
    bullet(
        "🔍",
        f"recuperado={recovered} (rojo >>16, verde >>8, azul sin desplazar)",
        color=typer.colors.GREEN,
    )

    divider("Oscurecer con >> 1 (divide entre 2)")
    dimmed = tuple(channel >> 1 for channel in original)
    packed_dimmed = pack_rgb(*dimmed)
    bullet(
        "🌙",
        f"antes={original} después={dimmed} entero=0x{packed_dimmed:06X}",
        color=typer.colors.BLUE,
    )
    bullet(
        "#️⃣ ",
        f"hex original={to_hex(packed)} {swatch(original)} | hex oscurecido={to_hex(packed_dimmed)} {swatch(dimmed)}",
        color=typer.colors.YELLOW,
    )
    bullet(
        "💡",
        "Útil para enviar colores compactos o guardar un INT en DB y "
        "recuperar cada canal de inmediato.",
        color=typer.colors.BRIGHT_BLACK,
    )

    divider("Gradiente 1D serializado (línea de píxeles)")
    start_color = (255, 255, 255)
    end_color = (0, 0, 0)
    length = 8
    gradient = make_gradient_line(start_color, end_color, length)
    bullet(
        "🟠",
        f"inicio={start_color} ({to_hex(pack_rgb(*start_color))}) -> fin={end_color} ({to_hex(pack_rgb(*end_color))})",
        color=typer.colors.BRIGHT_WHITE,
    )
    bullet(
        "🌈",
        "línea hex: " + " ".join(to_hex(px) for px in gradient),
        color=typer.colors.MAGENTA,
    )
    bullet(
        "🟥",
        "swatch: "
        + " ".join(swatch(unpack_rgb(px)) for px in gradient),
        color=typer.colors.WHITE,
    )
    bullet(
        "🧮",
        "enteros 24-bit listos para enviar: " + ", ".join(f"0x{px:06X}" for px in gradient),
        color=typer.colors.BRIGHT_BLACK,
    )
    bullet(
        "📬",
        "Cada valor representa un píxel; un receptor aplica >> para obtener los canales y dibujar la línea.",
        color=typer.colors.BLUE,
    )


if __name__ == "__main__":
    typer.run(demo)
