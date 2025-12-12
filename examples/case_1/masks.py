"""Caso 1: Máscaras y permisos con << y >>."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntFlag
from typing import Iterable

import typer


def divider(title: str) -> None:
    typer.secho(f"\n══ {title} ══", fg=typer.colors.CYAN, bold=True)


def bullet(icon: str, text: str, *, color: typer.colors.Color | None = None) -> None:
    typer.secho(f"{icon} {text}", fg=color)


def color_label(label: str, *, color: typer.colors.Color, enabled: bool) -> str:
    """Aplica color y atenuación si la bandera está apagada."""

    return typer.style(label, fg=color, dim=not enabled, bold=enabled)


class Permission(IntFlag):
    """Permisos clásicos; se colocan en los bits 0-2 mediante «<<».

    - READ ocupa el bit 0 (1 << 0 == 0b001)
    - WRITE ocupa el bit 1 (1 << 1 == 0b010)
    - EXECUTE ocupa el bit 2 (1 << 2 == 0b100)
    """
    READ = 1 << 0
    WRITE = 1 << 1
    EXECUTE = 1 << 2


class Status(IntFlag):
    """Estado adicional; se ubican en bits superiores.

    Los colocamos a partir del bit 3 para que no choquen con los permisos.
    """
    ACTIVE = 1 << 3
    ADMIN = 1 << 4


ACTIVE_BIT = 3
ADMIN_BIT = 4

PERMISSION_COLORS = {
    Permission.READ: typer.colors.GREEN,
    Permission.WRITE: typer.colors.YELLOW,
    Permission.EXECUTE: typer.colors.BLUE,
}
ACTIVE_COLOR = typer.colors.CYAN
ADMIN_COLOR = typer.colors.RED
BIT_COLORS = {
    0: PERMISSION_COLORS[Permission.READ],
    1: PERMISSION_COLORS[Permission.WRITE],
    2: PERMISSION_COLORS[Permission.EXECUTE],
    ACTIVE_BIT: ACTIVE_COLOR,
    ADMIN_BIT: ADMIN_COLOR,
}


@dataclass
class UserProfile:
    """Modelo mínimo de usuario con su máscara de permisos/estado."""

    name: str
    mask: int

    def serialize_mask(self) -> int:
        """Devuelve la máscara lista para persistir o enviar por red."""

        return self.mask

    @classmethod
    def deserialize_mask(cls, name: str, raw_mask: int) -> "UserProfile":
        """Reconstruye la máscara leyendo cada bloque con >> y máscaras.

        Esto es lo que haría un backend al recibir un entero de una DB o token.
        """

        permissions_mask = raw_mask & int(
            Permission.READ | Permission.WRITE | Permission.EXECUTE
        )
        permissions = [perm for perm in Permission if permissions_mask & perm]
        active_flag = bool((raw_mask >> ACTIVE_BIT) & 0b1)
        admin_flag = bool((raw_mask >> ADMIN_BIT) & 0b1)

        rebuilt_mask = build_user_mask(
            permissions=permissions,
            is_active=active_flag,
            is_admin=admin_flag,
        )
        return cls(name=name, mask=rebuilt_mask)

    def describe(self) -> str:
        perms = format_permissions(self.mask)
        active_flag = is_active(self.mask)
        admin_flag = is_admin(self.mask)
        active_text = color_label(f"activo{'✓' if active_flag else '✗'}", color=ACTIVE_COLOR, enabled=active_flag)
        admin_text = color_label(f"admin{'✓' if admin_flag else '✗'}", color=ADMIN_COLOR, enabled=admin_flag)
        raw_text = color_raw(self.mask)
        return (
            f"usuario={self.name} permisos=[{perms}] {active_text} "
            f"{admin_text} raw={raw_text}"
        )


def build_user_mask(
    permissions: Iterable[Permission], *, is_active: bool, is_admin: bool
) -> int:
    """Combina permisos y estado en un único entero.

    - «|=» agrega banderas.
    - «<<» ya se usó para definir dónde va cada bit.
    - Devolver un entero permite guardarlo en una columna tinyint, un token
      de sesión o enviarlo por red.
    """
    mask = 0
    for perm in permissions:
        mask |= perm

    if is_active:
        mask |= Status.ACTIVE

    if is_admin:
        mask |= Status.ADMIN

    return mask


def has_permission(mask: int, permission: Permission) -> bool:
    return bool(mask & permission)


def is_active(mask: int) -> bool:
    return bool(mask & Status.ACTIVE)


def is_admin(mask: int) -> bool:
    return bool(mask & Status.ADMIN)


def format_permissions(mask: int) -> str:
    labels = []
    for perm in Permission:
        enabled = bool(mask & perm)
        labels.append(
            color_label(
                f"{perm.name.lower()}{'✓' if enabled else '✗'}",
                color=PERMISSION_COLORS[perm],
                enabled=enabled,
            )
        )
    return ", ".join(labels)


def color_mask_bits(mask: int, width: int = 8) -> str:
    """Colorea cada bit usando la misma paleta de la leyenda."""

    bits = f"{mask:0{width}b}"
    colored = []
    for i, bit in enumerate(bits):
        bit_index = width - 1 - i
        color = BIT_COLORS.get(bit_index, typer.colors.BRIGHT_BLACK)
        colored.append(typer.style(bit, fg=color, dim=bit == "0"))
    return "".join(colored)


def color_raw(mask: int, width: int = 8) -> str:
    return f"0b{color_mask_bits(mask, width)}"


def demo() -> None:
    """Muestra la construcción y lectura de la máscara con Typer estilizado."""

    divider("Construcción de máscaras")
    alice_mask = build_user_mask(
        permissions=[Permission.READ, Permission.WRITE],
        is_active=True,
        is_admin=False,
    )
    root_mask = build_user_mask(
        permissions=[Permission.READ, Permission.EXECUTE],
        is_active=True,
        is_admin=True,
    )

    alice = UserProfile("alice", alice_mask)
    root = UserProfile("root", root_mask)

    bullet("👤", "Máscara combinada (bits 0-2 permisos, 3 activo, 4 admin)", color=typer.colors.WHITE)
    for user in (alice, root):
        bullet("   ↳", user.describe(), color=typer.colors.BRIGHT_WHITE)
        bullet(
            "     •",
            f"read? {has_permission(user.mask, Permission.READ)} | "
            f"write? {has_permission(user.mask, Permission.WRITE)} | "
            f"execute? {has_permission(user.mask, Permission.EXECUTE)}",
            color=typer.colors.BRIGHT_BLACK,
        )

    divider("Serializer / Deserializer")
    serialized = root.serialize_mask()
    bullet("💾", f"valor almacenado: {serialized} ({color_raw(serialized)})", color=typer.colors.GREEN)
    restored = UserProfile.deserialize_mask("root_deserializado", serialized)
    bullet("📦", "recuperado con >> y máscaras:", color=typer.colors.BLUE)
    bullet("   ↳", restored.describe(), color=typer.colors.BRIGHT_WHITE)
    bullet(
        "   🧩",
        "idea clave: << fija la posición de cada flag y >> la normaliza para leer",
        color=typer.colors.BRIGHT_BLACK,
    )


if __name__ == "__main__":
    typer.run(demo)
