#!/usr/bin/env python3
"""Configura versão crescente e assinatura KMZ no projeto Android gerado.

Uso: configure_android_release.py <android/app/build.gradle> <versionCode> <versionName> [--signed]

Sem --signed, apenas grava versionCode/versionName (build de CI/debug).
Com --signed, injeta signingConfig lendo keystore/senhas de variáveis de
ambiente (KMZ_KEYSTORE_PATH, KMZ_KEYSTORE_PASSWORD, KMZ_KEY_ALIAS,
KMZ_KEY_PASSWORD). Nenhum segredo é escrito no arquivo.

Também corrige o ícone launcher (fix_android_launcher_icon.py): este é o
passo que o workflow roda depois do `capacitor-assets generate` e antes do
Gradle nos dois caminhos, então é aqui que o adaptive icon é acertado sem
depender de editar o workflow.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fix_android_launcher_icon import fix_launcher_icon

path = Path(sys.argv[1])
version_code = sys.argv[2]
version_name = sys.argv[3]
signed = "--signed" in sys.argv[4:]

if not version_code.isdigit() or int(version_code) <= 1:
    raise SystemExit("versionCode inválido")
# Piso da 1.2.1: o APK 1.2.0 entregue tinha versionCode 10088; recusar
# qualquer código <= 10088 para nunca gerar APK que não atualiza por cima.
if int(version_code) <= 10088:
    raise SystemExit(f"versionCode {version_code} <= 10088 (1.2.0): build recusado")
if not re.fullmatch(r"[0-9A-Za-z.+_-]+", version_name):
    raise SystemExit("versionName inválido")

text = path.read_text(encoding="utf-8")

text, n = re.subn(r"versionCode\s+\d+", f"versionCode {version_code}", text, count=1)
if n != 1:
    raise SystemExit("versionCode não encontrado no build.gradle gerado")
text, n = re.subn(r'versionName\s+"[^"]*"', f'versionName "{version_name}"', text, count=1)
if n != 1:
    raise SystemExit("versionName não encontrado no build.gradle gerado")

if signed:
    if "kmzRelease" not in text:
        signing = """
    signingConfigs {
        kmzRelease {
            storeFile file(System.getenv("KMZ_KEYSTORE_PATH"))
            storePassword System.getenv("KMZ_KEYSTORE_PASSWORD")
            keyAlias System.getenv("KMZ_KEY_ALIAS")
            keyPassword System.getenv("KMZ_KEY_PASSWORD")
            storeType "PKCS12"
        }
    }
"""
        # Insere logo após a abertura do bloco android {
        text, n = re.subn(r"(android\s*\{\n)", r"\1" + signing, text, count=1)
        if n != 1:
            raise SystemExit("bloco android { não encontrado")
    # Liga a assinatura ao buildType release (primeiro 'release {' após buildTypes)
    if "signingConfig signingConfigs.kmzRelease" not in text:
        text, n = re.subn(
            r"(buildTypes\s*\{\s*\n\s*release\s*\{\n)",
            r"\1            signingConfig signingConfigs.kmzRelease\n",
            text,
            count=1,
        )
        if n != 1:
            raise SystemExit("buildTypes.release não encontrado")

path.write_text(text, encoding="utf-8")

# Ícone launcher: android/app/build.gradle -> android/app/src/main/res
fix_launcher_icon(path.parent / "src" / "main" / "res")

print(f"Android configurado: versionCode={version_code} versionName={version_name} signed={signed}")
