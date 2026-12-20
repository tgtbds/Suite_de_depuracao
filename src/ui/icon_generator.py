"""Geração local de ícones nítidos em alta resolução (PNG supersampled + ICO multi-resolução) usando Pillow."""

from __future__ import annotations

import logging
import math
from pathlib import Path

from PIL import Image, ImageDraw

from src.core.paths import get_assets_dir, get_ico_path, get_icon_path, get_icons_dir

logger = logging.getLogger("SuiteDepuracao.IconGenerator")


def _new_canvas(base_size: int = 64, scale: int = 4) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    s = base_size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    return img, draw, s


def _finalize(img: Image.Image, target_size: int = 64) -> Image.Image:
    return img.resize((target_size, target_size), Image.Resampling.LANCZOS)


def generate_app_logo(size: int = 256) -> Image.Image:
    """Gera o logotipo principal da Suite de Depuração (estilo Android/Debug Bridge moderno)."""
    img, draw, s = _new_canvas(size, scale=2)
    pad = int(s * 0.04)
    radius = int(s * 0.22)

    # Fundo escuro azulado com borda verde-ciano neon
    draw.rounded_rectangle(
        (pad, pad, s - pad - 1, s - pad - 1),
        radius=radius,
        fill=(16, 22, 34, 255),
        outline=(16, 185, 129, 255),
        width=max(4, int(s * 0.045)),
    )

    # Brilho interno sutil no topo
    inner_pad = int(s * 0.11)
    draw.rounded_rectangle(
        (inner_pad, inner_pad, s - inner_pad - 1, s - inner_pad - 1),
        radius=int(radius * 0.72),
        fill=(22, 31, 48, 255),
    )

    green = (16, 225, 155, 255)
    blue_accent = (59, 130, 246, 255)
    dark = (16, 22, 34, 255)
    w_ant = max(4, int(s * 0.045))

    # Antenas Android
    draw.line((int(s * 0.31), int(s * 0.21), int(s * 0.39), int(s * 0.33)), fill=green, width=w_ant)
    draw.line((int(s * 0.69), int(s * 0.21), int(s * 0.61), int(s * 0.33)), fill=green, width=w_ant)

    # Domo superior Android
    draw.pieslice(
        (int(s * 0.24), int(s * 0.27), int(s * 0.76), int(s * 0.71)),
        start=180,
        end=360,
        fill=green,
    )

    # Corpo inferior (terminal de depuração)
    draw.rounded_rectangle(
        (int(s * 0.24), int(s * 0.51), int(s * 0.76), int(s * 0.79)),
        radius=int(s * 0.08),
        fill=green,
    )

    # Faixa azul inferior
    draw.rounded_rectangle(
        (int(s * 0.28), int(s * 0.73), int(s * 0.72), int(s * 0.79)),
        radius=int(s * 0.03),
        fill=blue_accent,
    )

    # Olhos
    eye_r = int(s * 0.032)
    for cx in (int(s * 0.38), int(s * 0.62)):
        cy = int(s * 0.40)
        draw.ellipse((cx - eye_r, cy - eye_r, cx + eye_r, cy + eye_r), fill=dark)

    # Símbolo ">_" de terminal no centro
    w_term = max(4, int(s * 0.038))
    draw.line((int(s * 0.35), int(s * 0.58), int(s * 0.44), int(s * 0.64)), fill=dark, width=w_term)
    draw.line((int(s * 0.44), int(s * 0.64), int(s * 0.35), int(s * 0.70)), fill=dark, width=w_term)
    draw.line((int(s * 0.50), int(s * 0.70), int(s * 0.65), int(s * 0.70)), fill=dark, width=w_term)

    return _finalize(img, size)


def generate_phone_illustration(variant: str = "purple", width: int = 88, height: int = 160) -> Image.Image:
    """Gera miniatura estilizada de smartphone (inspirada no Smart Connect das imagens de referência)."""
    scale = 3
    w, h = width * scale, height * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Moldura externa do celular
    draw.rounded_rectangle(
        (6, 6, w - 7, h - 7),
        radius=36,
        fill=(18, 22, 31, 255),
        outline=(68, 78, 98, 255),
        width=6,
    )

    # Tela interna
    sx0, sy0, sx1, sy1 = 15, 16, w - 16, h - 17
    if variant == "purple":
        bg_screen = (62, 34, 138, 255)
        accent1 = (118, 74, 212, 255)
        accent2 = (165, 145, 230, 210)
    elif variant == "amber":
        bg_screen = (19, 32, 52, 255)
        accent1 = (38, 67, 108, 255)
        accent2 = (217, 119, 6, 220)
    else:
        bg_screen = (20, 48, 82, 255)
        accent1 = (37, 99, 235, 255)
        accent2 = (16, 185, 129, 220)

    draw.rounded_rectangle((sx0, sy0, sx1, sy1), radius=28, fill=bg_screen)

    # Elementos gráficos modernos na tela do smartphone
    draw.pieslice(
        (sx0 - 40, sy0 + int(h * 0.18), sx1 + 50, sy1 + 20),
        start=190,
        end=350,
        fill=accent1,
    )
    draw.pieslice(
        (sx0 + 10, sy0 + int(h * 0.35), sx1 + 70, sy1 + 40),
        start=160,
        end=310,
        fill=accent2,
    )

    # Câmera punch-hole no topo central
    cam_r = 7
    cx = w // 2
    cy = sy0 + 18
    draw.ellipse((cx - cam_r, cy - cam_r, cx + cam_r, cy + cam_r), fill=(10, 12, 18, 255))

    return img.resize((width, height), Image.Resampling.LANCZOS)


def _draw_ui_icon(name: str, color: tuple[int, int, int, int] = (230, 236, 245, 255), size: int = 64) -> Image.Image:
    """Desenha ícones vetoriais limpos para botões, abas e cards."""
    img, draw, s = _new_canvas(size, scale=4)
    w = max(6, int(s * 0.085))

    if name == "smartphone":
        draw.rounded_rectangle((int(s * 0.26), int(s * 0.10), int(s * 0.74), int(s * 0.90)), radius=int(s * 0.10), outline=color, width=w)
        draw.line((int(s * 0.42), int(s * 0.18), int(s * 0.58), int(s * 0.18)), fill=color, width=max(4, w // 2))
        draw.ellipse((int(s * 0.46), int(s * 0.77), int(s * 0.54), int(s * 0.85)), fill=color)

    elif name == "wifi":
        cx, cy = int(s * 0.50), int(s * 0.74)
        for r_factor in (0.62, 0.42, 0.22):
            r = int(s * r_factor)
            draw.arc((cx - r, cy - r, cx + r, cy + r), start=220, end=320, fill=color, width=w)
        dot_r = int(s * 0.06)
        draw.ellipse((cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r), fill=color)

    elif name == "usb":
        cx = int(s * 0.50)
        draw.line((cx, int(s * 0.16), cx, int(s * 0.78)), fill=color, width=w)
        # Seta superior
        draw.polygon([(cx, int(s * 0.10)), (cx - int(s * 0.12), int(s * 0.24)), (cx + int(s * 0.12), int(s * 0.24))], fill=color)
        # Base circular
        r_base = int(s * 0.09)
        draw.ellipse((cx - r_base, int(s * 0.74), cx + r_base, int(s * 0.92)), fill=color)
        # Braço esquerdo e direito
        draw.line((cx, int(s * 0.58), int(s * 0.26), int(s * 0.44)), fill=color, width=w)
        draw.line((int(s * 0.26), int(s * 0.44), int(s * 0.26), int(s * 0.32)), fill=color, width=w)
        draw.ellipse((int(s * 0.20), int(s * 0.24), int(s * 0.32), int(s * 0.36)), fill=color)
        draw.line((cx, int(s * 0.50), int(s * 0.74), int(s * 0.36)), fill=color, width=w)
        draw.line((int(s * 0.74), int(s * 0.36), int(s * 0.74), int(s * 0.26)), fill=color, width=w)
        draw.rectangle((int(s * 0.68), int(s * 0.18), int(s * 0.80), int(s * 0.30)), fill=color)

    elif name == "camera":
        draw.rounded_rectangle((int(s * 0.12), int(s * 0.26), int(s * 0.88), int(s * 0.82)), radius=int(s * 0.10), outline=color, width=w)
        draw.polygon(
            [
                (int(s * 0.32), int(s * 0.26)),
                (int(s * 0.40), int(s * 0.15)),
                (int(s * 0.60), int(s * 0.15)),
                (int(s * 0.68), int(s * 0.26)),
            ],
            fill=color,
        )
        cx, cy, r = int(s * 0.50), int(s * 0.54), int(s * 0.17)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=w)

    elif name == "screen":
        draw.rounded_rectangle((int(s * 0.10), int(s * 0.16), int(s * 0.90), int(s * 0.70)), radius=int(s * 0.08), outline=color, width=w)
        draw.line((int(s * 0.50), int(s * 0.70), int(s * 0.50), int(s * 0.84)), fill=color, width=w)
        draw.line((int(s * 0.30), int(s * 0.84), int(s * 0.70), int(s * 0.84)), fill=color, width=w)

    elif name == "play":
        draw.polygon(
            [
                (int(s * 0.26), int(s * 0.16)),
                (int(s * 0.82), int(s * 0.50)),
                (int(s * 0.26), int(s * 0.84)),
            ],
            fill=color,
        )

    elif name == "terminal":
        draw.rounded_rectangle((int(s * 0.10), int(s * 0.16), int(s * 0.90), int(s * 0.84)), radius=int(s * 0.09), outline=color, width=w)
        draw.line((int(s * 0.26), int(s * 0.36), int(s * 0.42), int(s * 0.50)), fill=color, width=w)
        draw.line((int(s * 0.42), int(s * 0.50), int(s * 0.26), int(s * 0.64)), fill=color, width=w)
        draw.line((int(s * 0.48), int(s * 0.64), int(s * 0.72), int(s * 0.64)), fill=color, width=w)

    elif name == "refresh":
        bbox = (int(s * 0.18), int(s * 0.18), int(s * 0.82), int(s * 0.82))
        draw.arc(bbox, start=35, end=315, fill=color, width=w)
        # Ponta da seta
        draw.polygon(
            [
                (int(s * 0.78), int(s * 0.14)),
                (int(s * 0.86), int(s * 0.38)),
                (int(s * 0.62), int(s * 0.34)),
            ],
            fill=color,
        )

    elif name == "settings":
        cx, cy = int(s * 0.50), int(s * 0.50)
        r_outer = int(s * 0.32)
        r_inner = int(s * 0.15)
        for angle_deg in range(0, 360, 45):
            rad = math.radians(angle_deg)
            x1 = cx + int(math.cos(rad) * (r_outer - int(s * 0.05)))
            y1 = cy + int(math.sin(rad) * (r_outer - int(s * 0.05)))
            x2 = cx + int(math.cos(rad) * (r_outer + int(s * 0.08)))
            y2 = cy + int(math.sin(rad) * (r_outer + int(s * 0.08)))
            draw.line((x1, y1, x2, y2), fill=color, width=int(w * 1.25))
        draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), outline=color, width=w)
        draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), outline=color, width=w)

    elif name == "folder":
        draw.rounded_rectangle((int(s * 0.10), int(s * 0.26), int(s * 0.90), int(s * 0.82)), radius=int(s * 0.08), outline=color, width=w)
        draw.polygon(
            [
                (int(s * 0.12), int(s * 0.28)),
                (int(s * 0.18), int(s * 0.16)),
                (int(s * 0.44), int(s * 0.16)),
                (int(s * 0.52), int(s * 0.28)),
            ],
            fill=color,
        )

    elif name == "power":
        bbox = (int(s * 0.18), int(s * 0.22), int(s * 0.82), int(s * 0.84))
        draw.arc(bbox, start=300, end=240, fill=color, width=w)
        draw.line((int(s * 0.50), int(s * 0.12), int(s * 0.50), int(s * 0.50)), fill=color, width=w)

    elif name == "plus":
        draw.line((int(s * 0.50), int(s * 0.20), int(s * 0.50), int(s * 0.80)), fill=color, width=w)
        draw.line((int(s * 0.20), int(s * 0.50), int(s * 0.80), int(s * 0.50)), fill=color, width=w)

    elif name == "mic":
        draw.rounded_rectangle((int(s * 0.36), int(s * 0.14), int(s * 0.64), int(s * 0.56)), radius=int(s * 0.14), outline=color, width=w)
        draw.arc((int(s * 0.22), int(s * 0.26), int(s * 0.78), int(s * 0.72)), start=0, end=180, fill=color, width=w)
        draw.line((int(s * 0.50), int(s * 0.72), int(s * 0.50), int(s * 0.86)), fill=color, width=w)
        draw.line((int(s * 0.34), int(s * 0.86), int(s * 0.66), int(s * 0.86)), fill=color, width=w)

    return _finalize(img, size)


REQUIRED_ICON_SPECS: dict[str, tuple[int, int, int, int]] = {
    "smartphone": (226, 232, 240, 255),
    "wifi": (96, 165, 250, 255),
    "usb": (52, 211, 153, 255),
    "camera": (192, 132, 252, 255),
    "screen": (96, 165, 250, 255),
    "play": (255, 255, 255, 255),
    "terminal": (148, 163, 184, 255),
    "refresh": (226, 232, 240, 255),
    "settings": (203, 213, 225, 255),
    "folder": (251, 191, 36, 255),
    "power": (248, 113, 113, 255),
    "plus": (226, 232, 240, 255),
    "mic": (244, 114, 182, 255),
}


def ensure_all_icons() -> Path:
    """Garante a geração de `assets/icon.png`, `assets/icon.ico` (16, 32, 48, 256) e todos os ícones em `assets/icons/`."""
    assets_dir = get_assets_dir()
    icons_dir = get_icons_dir()
    try:
        assets_dir.mkdir(parents=True, exist_ok=True)
        icons_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.debug("Diretório de assets não gravável (%s): %s", assets_dir, exc)

    logo_img = generate_app_logo(size=256)

    png_path = get_icon_path()
    if not png_path.exists():
        try:
            logo_img.resize((64, 64), Image.Resampling.LANCZOS).save(png_path, format="PNG")
        except Exception as exc:
            logger.warning("Falha ao salvar %s: %s", png_path, exc)

    ico_path = get_ico_path()
    if not ico_path.exists():
        try:
            logo_img.save(
                ico_path,
                format="ICO",
                sizes=[(16, 16), (32, 32), (48, 48), (256, 256)],
            )
        except Exception as exc:
            logger.warning("Falha ao salvar %s: %s", ico_path, exc)

    for icon_name, color in REQUIRED_ICON_SPECS.items():
        target = icons_dir / f"{icon_name}.png"
        if not target.exists():
            try:
                icon_img = _draw_ui_icon(icon_name, color=color, size=64)
                icon_img.save(target, format="PNG")
            except Exception as exc:
                logger.warning("Falha ao gerar ícone %s: %s", target, exc)

    # Miniaturas de smartphone para os cards laterais (estilo Smart Connect)
    for variant in ("purple", "amber", "blue"):
        phone_target = icons_dir / f"phone_{variant}.png"
        if not phone_target.exists():
            try:
                p_img = generate_phone_illustration(variant=variant, width=88, height=160)
                p_img.save(phone_target, format="PNG")
            except Exception as exc:
                logger.warning("Falha ao gerar ilustração %s: %s", phone_target, exc)

    return icons_dir
