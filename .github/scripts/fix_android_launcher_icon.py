#!/usr/bin/env python3
"""Corrige o ícone launcher no projeto Android gerado pelo Capacitor.

Uso: fix_android_launcher_icon.py <android/app/src/main/res>

Contexto (TomPlay 1.2.0-1.2.2; renomeação na 1.2.3): o `cap add android` cria o template padrão do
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
3. gera o monochrome por densidade a partir do verde do foreground
   (silhueta branca em transparência, p/ ícone temático);
4. RENOMEIA todo o recurso launcher `ic_launcher*` para
   `ic_launcher_kmz*` (legacy, `_round`, `_foreground`, `_background`,
   `_monochrome`, adaptive XMLs e a cor de fundo): nome de recurso novo
   força o launcher a reler o ícone em vez de reaproveitar o cache do
   nome antigo, que era o que mantinha o ícone velho na tela inicial;
5. reescreve `mipmap-anydpi-v26/ic_launcher_kmz.xml` e
   `ic_launcher_kmz_round.xml` apontando background/foreground/monochrome
   para os PNGs renomeados, e apaga os adaptive XMLs de nome antigo;
6. apaga os vetores padrão órfãos e qualquer recurso `ic_launcher*` de
   nome antigo que sobre, e acerta a cor
   `@color/ic_launcher_kmz_background` para o mesmo tom escuro;
7. reescreve o AndroidManifest para `android:icon=@mipmap/ic_launcher_kmz`
   e `android:roundIcon=@mipmap/ic_launcher_kmz_round` (falha o build se
   o manifesto não ficar exatamente assim).

Idempotente: rodar de novo sobre um `res/` já renomeado aceita os nomes
`ic_launcher_kmz*` como fonte e mantém o resultado.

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
# Nome antigo (template/capacitor-assets) -> nome KMZ (1.2.3+).
RENAMES = {
    "ic_launcher.png": "ic_launcher_kmz.png",
    "ic_launcher_round.png": "ic_launcher_kmz_round.png",
    "ic_launcher_foreground.png": "ic_launcher_kmz_foreground.png",
    "ic_launcher_background.png": "ic_launcher_kmz_background.png",
    "ic_launcher_monochrome.png": "ic_launcher_kmz_monochrome.png",
}

ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_kmz_background" />
    <foreground>
        <inset android:drawable="@mipmap/ic_launcher_kmz_foreground" android:inset="16.7%" />
    </foreground>
    <monochrome>
        <inset android:drawable="@mipmap/ic_launcher_kmz_monochrome" android:inset="16.7%" />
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

    def source(folder, old_name):
        """PNG fonte: nome antigo, ou o KMZ se já renomeado (idempotência)."""
        old = folder / old_name
        if old.is_file():
            return old
        return folder / RENAMES[old_name]

    # 1) PNGs novos precisam existir em todas as densidades.
    for density in DENSITIES:
        folder = res / f"mipmap-{density}"
        for name in REQUIRED:
            target = source(folder, name)
            if not target.is_file() or target.stat().st_size == 0:
                fail(f"faltando {target} (capacitor-assets não gerou o ícone novo?)")

    # Cor de fundo: canto do foreground novo (fundo escuro aprovado),
    # nunca o branco padrão do modo fácil do capacitor-assets.
    fg_w, fg_h, fg_rows = read_png(source(res / "mipmap-xxxhdpi", "ic_launcher_foreground.png"))
    corner = fg_rows[min(2, fg_h - 1)][8:12]
    bg_rgb = tuple(corner[:3])
    if bg_rgb == (255, 255, 255):
        fail("foreground com canto branco: ícone novo não foi gerado")
    bg_hex = "#{:02X}{:02X}{:02X}".format(*bg_rgb)

    for density in DENSITIES:
        folder = res / f"mipmap-{density}"
        # 2) Background sólido escuro, mesmo tamanho do gerado, já no
        #    nome KMZ; o de nome antigo sai.
        bg_src = source(folder, "ic_launcher_background.png")
        bg_w, bg_h = png_size(bg_src)
        solid = bytes((*bg_rgb, 255)) * bg_w
        write_png(folder / RENAMES["ic_launcher_background.png"],
                  bg_w, bg_h, [solid] * bg_h)
        if bg_src.name != RENAMES["ic_launcher_background.png"]:
            bg_src.unlink()

        # 3) Monochrome: silhueta do verde (T equalizador + play).
        w, h, rows = read_png(source(folder, "ic_launcher_foreground.png"))
        mono_rows = []
        for row in rows:
            out = bytearray(w * 4)
            for x in range(w):
                r, g, b, _a = row[x * 4:x * 4 + 4]
                green = g - max(r, b)
                alpha = 0 if green <= 0 else min(255, green * 255 // 120)
                out[x * 4:x * 4 + 4] = bytes((255, 255, 255, alpha))
            mono_rows.append(bytes(out))
        write_png(folder / RENAMES["ic_launcher_monochrome.png"], w, h, mono_rows)

        # 4) Renomeia legacy/round/foreground p/ ic_launcher_kmz*.
        for old_name in ("ic_launcher.png", "ic_launcher_round.png",
                         "ic_launcher_foreground.png"):
            old = folder / old_name
            if old.is_file():
                old.replace(folder / RENAMES[old_name])

    # 5) Adaptive (normal + round) com nome KMZ, apontando para os PNGs
    #    renomeados; os adaptive de nome antigo saem.
    adaptive_dir = res / "mipmap-anydpi-v26"
    adaptive_dir.mkdir(parents=True, exist_ok=True)
    for name in ("ic_launcher_kmz.xml", "ic_launcher_kmz_round.xml"):
        (adaptive_dir / name).write_text(ADAPTIVE_XML, encoding="utf-8")
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        (adaptive_dir / name).unlink(missing_ok=True)

    # 6) Vetores padrão do template (robozinho/grade) fora do APK e
    #    cor de fundo renomeada/coerente onde ela estiver definida.
    removed = []
    for vector in sorted(res.glob("drawable*/ic_launcher_*.xml")):
        if vector.name.startswith("ic_launcher_kmz"):
            continue
        vector.unlink()
        removed.append(str(vector.relative_to(res)))
    for values in sorted(res.glob("values*/*.xml")):
        text = values.read_text(encoding="utf-8")
        new_text, n = re.subn(
            r'<color\s+name="ic_launcher(?:_kmz)?_background">[^<]*</color>',
            f'<color name="ic_launcher_kmz_background">{bg_hex}</color>', text)
        new_text = new_text.replace("@color/ic_launcher_background",
                                    "@color/ic_launcher_kmz_background")
        target = values
        if values.name == "ic_launcher_background.xml":
            target = values.with_name("ic_launcher_kmz_background.xml")
        if n or new_text != text or target != values:
            target.write_text(new_text, encoding="utf-8")
            if target != values:
                values.unlink()
                removed.append(str(values.relative_to(res)))

    # Referências XML restantes ao nome antigo viram KMZ (ordem: o mais
    # longo primeiro, para _round/_foreground não casarem com o base).
    for xml in sorted(res.rglob("*.xml")):
        text = xml.read_text(encoding="utf-8", errors="ignore")
        new_text = text
        for old_ref, new_ref in (
                ("@mipmap/ic_launcher_round", "@mipmap/ic_launcher_kmz_round"),
                ("@mipmap/ic_launcher_foreground",
                 "@mipmap/ic_launcher_kmz_foreground"),
                ("@mipmap/ic_launcher_background",
                 "@mipmap/ic_launcher_kmz_background"),
                ("@mipmap/ic_launcher_monochrome",
                 "@mipmap/ic_launcher_kmz_monochrome")):
            new_text = new_text.replace(old_ref, new_ref)
        new_text = re.sub(r"@mipmap/ic_launcher(?![\w])",
                          "@mipmap/ic_launcher_kmz", new_text)
        if new_text != text:
            xml.write_text(new_text, encoding="utf-8")

    # Nenhum recurso de nome antigo pode sobrar no APK.
    for leftover in sorted(res.rglob("ic_launcher*")):
        if leftover.is_file() and not leftover.name.startswith("ic_launcher_kmz"):
            leftover.unlink()
            removed.append(str(leftover.relative_to(res)))

    # Nenhum XML pode continuar apontando para os vetores padrão apagados
    # nem para qualquer recurso launcher de nome antigo.
    for xml in sorted(res.rglob("*.xml")):
        text = xml.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"@drawable/ic_launcher(?!_kmz)", text):
            fail(f"{xml.relative_to(res)} ainda referencia @drawable/ic_launcher_* (vetor padrão)")
        if re.search(r"@(?:mipmap|color)/ic_launcher(?!_kmz)", text):
            fail(f"{xml.relative_to(res)} ainda referencia recurso ic_launcher de nome antigo")

    # 7) Manifest: android:icon/roundIcon no recurso renomeado.
    manifest = res.parent / "AndroidManifest.xml"
    if not manifest.is_file():
        fail(f"AndroidManifest.xml não encontrado: {manifest}")
    text = manifest.read_text(encoding="utf-8")
    text, n_icon = re.subn(
        r'(android:icon\s*=\s*")@mipmap/ic_launcher(?:_kmz)?(")',
        r"\g<1>@mipmap/ic_launcher_kmz\g<2>", text)
    text, n_round = re.subn(
        r'(android:roundIcon\s*=\s*")@mipmap/ic_launcher(?:_kmz)?_round(")',
        r"\g<1>@mipmap/ic_launcher_kmz_round\g<2>", text)
    if n_icon != 1 or n_round != 1:
        fail(f"AndroidManifest.xml: android:icon/roundIcon launcher não "
             f"encontrados (icon={n_icon}, roundIcon={n_round})")
    manifest.write_text(text, encoding="utf-8")
    written = manifest.read_text(encoding="utf-8")
    for ref in ('android:icon="@mipmap/ic_launcher_kmz"',
                'android:roundIcon="@mipmap/ic_launcher_kmz_round"'):
        if ref not in written:
            fail(f"AndroidManifest.xml sem {ref} após a renomeação")
    if re.search(r"@mipmap/ic_launcher(?!_kmz)", written):
        fail("AndroidManifest.xml ainda referencia @mipmap/ic_launcher antigo")

    # Prova final: todo recurso KMZ existe, nenhum nome antigo sobrou.
    for density in DENSITIES:
        for new_name in RENAMES.values():
            target = res / f"mipmap-{density}" / new_name
            if not target.is_file() or target.stat().st_size == 0:
                fail(f"faltando recurso renomeado {target}")
    for name in ("ic_launcher_kmz.xml", "ic_launcher_kmz_round.xml"):
        if not (adaptive_dir / name).is_file():
            fail(f"faltando adaptive renomeado mipmap-anydpi-v26/{name}")
    leftovers = [str(p.relative_to(res)) for p in sorted(res.rglob("ic_launcher*"))
                 if p.is_file() and not p.name.startswith("ic_launcher_kmz")]
    if leftovers:
        fail(f"recursos de nome antigo restantes: {leftovers}")

    print(f"Ícone launcher renomeado p/ ic_launcher_kmz*: fundo {bg_hex} "
          f"full-bleed, foreground/monochrome PNG novos, removidos: "
          f"{removed if removed else 'nenhum'}")
    print('AndroidManifest: android:icon="@mipmap/ic_launcher_kmz" '
          'android:roundIcon="@mipmap/ic_launcher_kmz_round"')
    return bg_hex


if __name__ == "__main__":
    if len(sys.argv) != 2:
        fail("uso: fix_android_launcher_icon.py <android/app/src/main/res>")
    fix_launcher_icon(sys.argv[1])
