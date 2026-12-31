#!/usr/bin/env python3
"""Corrige o ícone launcher no projeto Android gerado pelo Capacitor.

Uso: fix_android_launcher_icon.py <android/app/src/main/res>

Contexto (TomPlay 1.2.0, mantido na 1.2.1): o `cap add android` cria o template padrão do
Android (vetores `drawable/ic_launcher_background.xml` e
`drawable-v24/ic_launcher_foreground.xml`, o robozinho) e o
`capacitor-assets generate --android` em modo fácil (só `assets/icon.png`)
gera os PNGs novos legacy/round/foreground, mas com fundo branco
(`--iconBackgroundColor` padrão #ffffff), inset de 16.7% também no fundo e
sem camada monochrome (ícone temático do Android 13+). Os vetores padrão
ficam órfãos no APK. Resultado: launcher pode mostrar moldura branca /
ícone temático errado e qualquer caminho que use os recursos padrão volta
ao ícone antigo.

Este script roda depois do capacitor-assets (chamado pelo
configure_android_release.py, que o workflow executa antes do Gradle nos
caminhos debug e assinado) e, de forma idempotente:

1. valida legacy/round/foreground/background PNG em todas as densidades
   (falha o build se faltar, em vez de embarcar ícone padrão em silêncio);
2. troca o fundo branco por fundo sólido escuro amostrado do canto do
   foreground novo, full-bleed (sem inset no background);
3. gera `ic_launcher_monochrome.png` por densidade a partir do verde do
   foreground (silhueta branca em transparência, p/ ícone temático);
4. reescreve `mipmap-anydpi-v26/ic_launcher.xml` e `ic_launcher_round.xml`
   apontando background/foreground/monochrome para os PNGs novos;
5. apaga os vetores padrão órfãos e acerta a cor
   `@color/ic_launcher_background` para o mesmo tom escuro;
6. confere que o AndroidManifest usa `@mipmap/ic_launcher` (+ roundIcon).

Só biblioteca padrão (zlib/struct): o runner do GitHub não garante Pillow.
"""
import re
import struct
import sys
import zlib
from pathlib import Path

DENSITIES = ("ldpi", "mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
REQUIRED = ("ic_launcher.png", "ic_launcher_round.png",
            "ic_launcher_foreground.png", "ic_launcher_background.png")

ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground>
        <inset android:drawable="@mipmap/ic_launcher_foreground" android:inset="16.7%" />
    </foreground>
    <monochrome>
        <inset android:drawable="@mipmap/ic_launcher_monochrome" android:inset="16.7%" />
    </monochrome>
</adaptive-icon>
"""


def fail(msg):
    raise SystemExit(f"ÍCONE LAUNCHER: {msg}")


# --- PNG mínimo (8 bits, tipos 0/2/3/4/6, sem interlace) -------------------

def read_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path} não é PNG")
    pos = 8
    width = height = bit_depth = color_type = None
    palette = []
    idat = b""
    while pos + 8 <= len(data):
        length, ctype = struct.unpack_from(">I4s", data, pos)
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = \
                struct.unpack(">IIBBBBB", chunk)
            if bit_depth != 8 or interlace != 0:
                fail(f"{path}: PNG bit_depth={bit_depth} interlace={interlace} não suportado")
        elif ctype == b"PLTE":
            palette = [tuple(chunk[i:i + 3]) for i in range(0, len(chunk), 3)]
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
        pos += 12 + length
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None or width is None:
        fail(f"{path}: color_type={color_type} não suportado")
    raw = zlib.decompress(idat)
    stride = width * channels
    rows = []
    prev = bytearray(stride)
    off = 0
    for _y in range(height):
        ftype = raw[off]
        off += 1
        line = bytearray(raw[off:off + stride])
        off += stride
        if ftype == 1:  # Sub
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            fail(f"{path}: filtro PNG {ftype} desconhecido")
        rows.append(bytes(line))
        prev = line
    # Normaliza para linhas RGBA (fatiamento com passo: rápido sem Pillow).
    rgba = []
    for line in rows:
        if color_type == 6:
            rgba.append(bytes(line))
            continue
        out = bytearray(width * 4)
        if color_type == 2:
            out[0::4] = line[0::3]
            out[1::4] = line[1::3]
            out[2::4] = line[2::3]
            out[3::4] = b"\xff" * width
        elif color_type == 4:
            out[0::4] = out[1::4] = out[2::4] = line[0::2]
            out[3::4] = line[1::2]
        elif color_type == 0:
            out[0::4] = out[1::4] = out[2::4] = line
            out[3::4] = b"\xff" * width
        else:  # paleta
            for x in range(width):
                r, g, b = palette[line[x]]
                out[x * 4:x * 4 + 4] = bytes((r, g, b, 255))
        rgba.append(bytes(out))
    return width, height, rgba


def png_size(path):
    with open(path, "rb") as fh:
        header = fh.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path} não é PNG")
    return struct.unpack_from(">II", header, 16)


def write_png(path, width, height, rgba_rows):
    def chunk(ctype, payload):
        return (struct.pack(">I", len(payload)) + ctype + payload
                + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    Path(path).write_bytes(png)


# --- Correção ----------------------------------------------------------------

def fix_launcher_icon(res_dir):
    res = Path(res_dir)
    if not res.is_dir():
        fail(f"pasta res não encontrada: {res}")

    # 1) PNGs novos precisam existir em todas as densidades.
    for density in DENSITIES:
        folder = res / f"mipmap-{density}"
        for name in REQUIRED:
            target = folder / name
            if not target.is_file() or target.stat().st_size == 0:
                fail(f"faltando {target} (capacitor-assets não gerou o ícone novo?)")

    # Cor de fundo: canto do foreground novo (fundo escuro aprovado),
    # nunca o branco padrão do modo fácil do capacitor-assets.
    fg_w, fg_h, fg_rows = read_png(res / "mipmap-xxxhdpi" / "ic_launcher_foreground.png")
    corner = fg_rows[min(2, fg_h - 1)][8:12]
    bg_rgb = tuple(corner[:3])
    if bg_rgb == (255, 255, 255):
        fail("foreground com canto branco: ícone novo não foi gerado")
    bg_hex = "#{:02X}{:02X}{:02X}".format(*bg_rgb)

    for density in DENSITIES:
        folder = res / f"mipmap-{density}"
        # 2) Background sólido escuro, mesmo tamanho do gerado.
        bg_w, bg_h = png_size(folder / "ic_launcher_background.png")
        solid = bytes((*bg_rgb, 255)) * bg_w
        write_png(folder / "ic_launcher_background.png", bg_w, bg_h, [solid] * bg_h)

        # 3) Monochrome: silhueta do verde (T equalizador + play).
        w, h, rows = read_png(folder / "ic_launcher_foreground.png")
        mono_rows = []
        for row in rows:
            out = bytearray(w * 4)
            for x in range(w):
                r, g, b, _a = row[x * 4:x * 4 + 4]
                green = g - max(r, b)
                alpha = 0 if green <= 0 else min(255, green * 255 // 120)
                out[x * 4:x * 4 + 4] = bytes((255, 255, 255, alpha))
            mono_rows.append(bytes(out))
        write_png(folder / "ic_launcher_monochrome.png", w, h, mono_rows)

    # 4) Adaptive (normal + round) apontando para os PNGs novos.
    adaptive_dir = res / "mipmap-anydpi-v26"
    adaptive_dir.mkdir(parents=True, exist_ok=True)
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        (adaptive_dir / name).write_text(ADAPTIVE_XML, encoding="utf-8")

    # 5) Vetores padrão do template (robozinho/grade) fora do APK e
    #    cor de fundo coerente onde ela estiver definida.
    removed = []
    for vector in sorted(res.glob("drawable*/ic_launcher_*.xml")):
        vector.unlink()
        removed.append(str(vector.relative_to(res)))
    for values in sorted(res.glob("values*/*.xml")):
        text = values.read_text(encoding="utf-8")
        new_text, n = re.subn(
            r'(<color\s+name="ic_launcher_background">)[^<]*(</color>)',
            rf"\g<1>{bg_hex}\g<2>", text)
        if n:
            values.write_text(new_text, encoding="utf-8")

    # Nenhum XML pode continuar apontando para os vetores padrão apagados.
    for xml in sorted(res.rglob("*.xml")):
        if "@drawable/ic_launcher" in xml.read_text(encoding="utf-8", errors="ignore"):
            fail(f"{xml.relative_to(res)} ainda referencia @drawable/ic_launcher_* (vetor padrão)")

    # 6) Manifest precisa usar o launcher (e o round) corrigidos.
    manifest = res.parent / "AndroidManifest.xml"
    if manifest.is_file():
        text = manifest.read_text(encoding="utf-8")
        if "@mipmap/ic_launcher" not in text:
            fail("AndroidManifest.xml sem android:icon=@mipmap/ic_launcher")

    print(f"Ícone launcher corrigido: fundo {bg_hex} full-bleed, "
          f"foreground/monochrome PNG novos, vetores padrão removidos: "
          f"{removed if removed else 'nenhum'}")
    return bg_hex


if __name__ == "__main__":
    if len(sys.argv) != 2:
        fail("uso: fix_android_launcher_icon.py <android/app/src/main/res>")
    fix_launcher_icon(sys.argv[1])
