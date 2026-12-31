// Regressão do ícone launcher (TomPlay 1.2.0 voltou ao ícone antigo;
// renomeação do recurso na 1.2.3 para furar o cache do launcher):
// 1) assets/icon.png tem que ser exatamente o PNG aprovado do icon.svg;
// 2) o workflow gera os assets antes de configurar o Android/Gradle;
// 3) fix_android_launcher_icon.py acerta adaptive+round+monochrome,
//    fundo escuro full-bleed, remove os vetores padrão do template e
//    renomeia todo ic_launcher* para ic_launcher_kmz* (manifesto incluso),
//    sem sobrar nenhum recurso de nome antigo.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const fail = (msg) => { console.error(`FALHA ícone: ${msg}`); process.exit(1); };

// 1) Fonte única: icon.png gerado == PNG embutido no icon.svg aprovado.
const svg = fs.readFileSync(path.join(root, 'assets/icon.svg'), 'utf8');
const match = svg.match(/data:image\/png;base64,([A-Za-z0-9+/=]+)/);
if (!match) fail('assets/icon.svg sem PNG embutido');
const approved = Buffer.from(match[1], 'base64');
const generatedPath = path.join(root, 'assets/icon.png');
if (!fs.existsSync(generatedPath)) fail('assets/icon.png ausente (pretest/prebuild gera)');
if (!fs.readFileSync(generatedPath).equals(approved)) {
  fail('assets/icon.png difere do ícone aprovado do icon.svg (ícone antigo?)');
}

// 1b) Arte aprovada: cantos escuros (sem moldura branca) e verde do T presente.
// Decodifica o PNG gerado com zlib (filtro por linha) só para amostrar pixels.
{
  const png = fs.readFileSync(generatedPath);
  let off = 8; const idat = [];
  let colorType = -1;
  while (off + 8 <= png.length) {
    const len = png.readUInt32BE(off); const type = png.toString('ascii', off + 4, off + 8);
    if (type === 'IHDR') colorType = png[off + 8 + 9];
    if (type === 'IDAT') idat.push(png.subarray(off + 8, off + 8 + len));
    off += 12 + len;
  }
  const channels = { 2: 3, 6: 4 }[colorType];
  if (!channels) fail(`icon.png color_type=${colorType} inesperado (esperado RGB/RGBA)`);
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = 1024 * channels;
  const rows = [];
  let prev = Buffer.alloc(stride);
  for (let y = 0; y < 1024; y++) {
    const f = raw[y * (stride + 1)];
    const line = Buffer.from(raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1)));
    for (let i = 0; i < stride; i++) {
      const a = i >= channels ? line[i - channels] : 0;
      const b = prev[i];
      const c = i >= channels ? prev[i - channels] : 0;
      let v = line[i];
      if (f === 1) v = (v + a) & 0xff;
      else if (f === 2) v = (v + b) & 0xff;
      else if (f === 3) v = (v + ((a + b) >> 1)) & 0xff;
      else if (f === 4) {
        const p = a + b - c;
        const pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        v = (v + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c)) & 0xff;
      } else if (f !== 0) fail(`icon.png filtro PNG ${f} desconhecido`);
      line[i] = v;
    }
    rows.push(line); prev = line;
  }
  const px = (x, y) => [rows[y][x * channels], rows[y][x * channels + 1], rows[y][x * channels + 2]];
  for (const [x, y] of [[2, 2], [1021, 2], [2, 1021], [1021, 1021]]) {
    const [r, g, b] = px(x, y);
    if (r > 80 || g > 80 || b > 80) fail(`canto (${x},${y}) claro demais (${r},${g},${b}): moldura branca da arte?`);
  }
  let green = 0;
  for (let y = 0; y < 1024; y += 4) for (let x = 0; x < 1024; x += 4) {
    const [r, g, b] = px(x, y);
    if (g > 180 && r < 90 && b < 130) green++;
  }
  if (green < 500) fail(`verde do T quase ausente no icon.png (${green} amostras): ícone trocado?`);
}

// 2) Ordem no workflow + gancho no configure (sem editar o workflow).
const workflow = fs.readFileSync(path.join(root, '.github/workflows/build-apk.yml'), 'utf8');
const assetsAt = workflow.indexOf('capacitor-assets generate');
const testAt = workflow.indexOf('npm test');
const buildAt = workflow.indexOf('npm run build');
if (testAt < 0 || buildAt < 0 || testAt > assetsAt || buildAt > assetsAt) {
  fail('workflow precisa rodar npm test/build (pretest/prebuild geram assets/icon.png) antes do capacitor-assets');
}
const configureAt = workflow.indexOf('configure_android_release.py');
if (assetsAt < 0 || configureAt < 0 || configureAt < assetsAt) {
  fail('workflow precisa rodar capacitor-assets antes do configure_android_release.py');
}
const configure = fs.readFileSync(
  path.join(root, '.github/scripts/configure_android_release.py'), 'utf8');
if (!configure.includes('fix_launcher_icon')) {
  fail('configure_android_release.py não chama fix_launcher_icon');
}

// 3) Fixture do projeto Android gerado (template + capacitor-assets modo fácil).
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'tomplay-icon-'));
try {
  const res = path.join(tmp, 'android/app/src/main/res');
  const densities = ['ldpi', 'mdpi', 'hdpi', 'xhdpi', 'xxhdpi', 'xxxhdpi'];
  // PNG RGB pequeno de fixture: fundo escuro + barra verde (como o aprovado).
  const fixturePng = (() => {
    const size = 108;
    const rows = [];
    for (let y = 0; y < size; y++) {
      const row = Buffer.alloc(1 + size * 3);
      for (let x = 0; x < size; x++) {
        const green = x > 40 && x < 68 && y > 20 && y < 88;
        row.set(green ? [0, 240, 82] : [30, 29, 38], 1 + x * 3);
      }
      rows.push(row);
    }
    const chunk = (type, data) => {
      const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
      const body = Buffer.concat([Buffer.from(type), data]);
      const crcTable = chunk.table ??= Array.from({ length: 256 }, (_, n) => {
        let c = n;
        for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
        return c >>> 0;
      });
      let crc = 0xffffffff;
      for (const byte of body) crc = crcTable[(crc ^ byte) & 0xff] ^ (crc >>> 8);
      const crcBuf = Buffer.alloc(4); crcBuf.writeUInt32BE((crc ^ 0xffffffff) >>> 0);
      return Buffer.concat([len, body, crcBuf]);
    };
    const ihdr = Buffer.alloc(13);
    ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4);
    ihdr[8] = 8; ihdr[9] = 2; // 8 bits, RGB
    return Buffer.concat([
      Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
      chunk('IHDR', ihdr),
      chunk('IDAT', zlib.deflateSync(Buffer.concat(rows))),
      chunk('IEND', Buffer.alloc(0)),
    ]);
  })();
  for (const density of densities) {
    const folder = path.join(res, `mipmap-${density}`);
    fs.mkdirSync(folder, { recursive: true });
    for (const name of ['ic_launcher.png', 'ic_launcher_round.png',
      'ic_launcher_foreground.png', 'ic_launcher_background.png']) {
      fs.writeFileSync(path.join(folder, name), fixturePng);
    }
  }
  fs.mkdirSync(path.join(res, 'mipmap-anydpi-v26'), { recursive: true });
  const oldAdaptive = '<adaptive-icon><background><inset android:drawable="@mipmap/ic_launcher_background" android:inset="16.7%" /></background>'
    + '<foreground><inset android:drawable="@mipmap/ic_launcher_foreground" android:inset="16.7%" /></foreground></adaptive-icon>';
  fs.writeFileSync(path.join(res, 'mipmap-anydpi-v26/ic_launcher.xml'), oldAdaptive);
  fs.writeFileSync(path.join(res, 'mipmap-anydpi-v26/ic_launcher_round.xml'), oldAdaptive);
  fs.mkdirSync(path.join(res, 'drawable-v24'), { recursive: true });
  fs.mkdirSync(path.join(res, 'drawable'), { recursive: true });
  fs.writeFileSync(path.join(res, 'drawable-v24/ic_launcher_foreground.xml'), '<vector />');
  fs.writeFileSync(path.join(res, 'drawable/ic_launcher_background.xml'), '<vector />');
  fs.mkdirSync(path.join(res, 'values'), { recursive: true });
  fs.writeFileSync(path.join(res, 'values/ic_launcher_background.xml'),
    '<resources><color name="ic_launcher_background">#FFFFFF</color></resources>');
  fs.writeFileSync(path.join(tmp, 'android/app/src/main/AndroidManifest.xml'),
    '<manifest><application android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher_round" /></manifest>');

  const script = path.join(root, '.github/scripts/fix_android_launcher_icon.py');
  execFileSync('python3', [script, res], { stdio: 'pipe' });
  execFileSync('python3', [script, res], { stdio: 'pipe' }); // idempotente

  for (const name of ['ic_launcher_kmz.xml', 'ic_launcher_kmz_round.xml']) {
    const xml = fs.readFileSync(path.join(res, 'mipmap-anydpi-v26', name), 'utf8');
    if (!xml.includes('<background android:drawable="@mipmap/ic_launcher_kmz_background" />')) {
      fail(`${name}: background KMZ precisa ser full-bleed (sem inset)`);
    }
    if (!xml.includes('@mipmap/ic_launcher_kmz_foreground')) fail(`${name}: sem foreground KMZ`);
    if (!xml.includes('<monochrome>') || !xml.includes('@mipmap/ic_launcher_kmz_monochrome')) {
      fail(`${name}: sem camada monochrome KMZ (ícone temático)`);
    }
    if (/@(mipmap|drawable|color)\/ic_launcher(?!_kmz)/.test(xml)) {
      fail(`${name}: ainda aponta para recurso de nome antigo`);
    }
  }
  for (const name of ['ic_launcher.xml', 'ic_launcher_round.xml']) {
    if (fs.existsSync(path.join(res, 'mipmap-anydpi-v26', name))) {
      fail(`adaptive de nome antigo não foi removido: ${name}`);
    }
  }
  // Manifesto gerado: icon/roundIcon no recurso renomeado, nada do antigo.
  const manifest = fs.readFileSync(
    path.join(tmp, 'android/app/src/main/AndroidManifest.xml'), 'utf8');
  if (!manifest.includes('android:icon="@mipmap/ic_launcher_kmz"')) {
    fail('AndroidManifest sem android:icon="@mipmap/ic_launcher_kmz"');
  }
  if (!manifest.includes('android:roundIcon="@mipmap/ic_launcher_kmz_round"')) {
    fail('AndroidManifest sem android:roundIcon="@mipmap/ic_launcher_kmz_round"');
  }
  if (/@mipmap\/ic_launcher(?!_kmz)/.test(manifest)) {
    fail('AndroidManifest ainda referencia @mipmap/ic_launcher antigo');
  }
  // Nenhum arquivo ic_launcher* de nome antigo em todo o res/.
  const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
  for (const file of walk(res)) {
    const base = path.basename(file);
    if (base.startsWith('ic_launcher') && !base.startsWith('ic_launcher_kmz')) {
      fail(`recurso de nome antigo restante: ${path.relative(res, file)}`);
    }
  }
  if (fs.existsSync(path.join(res, 'drawable-v24/ic_launcher_foreground.xml'))) {
    fail('vetor padrão drawable-v24/ic_launcher_foreground.xml não foi removido');
  }
  if (fs.existsSync(path.join(res, 'drawable/ic_launcher_background.xml'))) {
    fail('vetor padrão drawable/ic_launcher_background.xml não foi removido');
  }
  if (fs.existsSync(path.join(res, 'values/ic_launcher_background.xml'))) {
    fail('values/ic_launcher_background.xml de nome antigo não foi renomeado');
  }
  const color = fs.readFileSync(path.join(res, 'values/ic_launcher_kmz_background.xml'), 'utf8');
  if (!color.includes('name="ic_launcher_kmz_background"')) fail('cor de fundo sem nome KMZ');
  if (color.includes('#FFFFFF')) fail('cor ic_launcher_kmz_background continuou branca');
  for (const density of densities) {
    for (const name of ['ic_launcher_kmz.png', 'ic_launcher_kmz_round.png',
      'ic_launcher_kmz_foreground.png', 'ic_launcher_kmz_background.png',
      'ic_launcher_kmz_monochrome.png']) {
      const file = path.join(res, `mipmap-${density}`, name);
      if (!fs.existsSync(file) || fs.statSync(file).size === 0) {
        fail(`${name} ausente em mipmap-${density}`);
      }
    }
    const mono = path.join(res, `mipmap-${density}/ic_launcher_kmz_monochrome.png`);
    const header = fs.readFileSync(mono);
    if (header[25] !== 6) fail(`monochrome KMZ mipmap-${density} precisa ser RGBA (transparência)`);
    const bg = fs.readFileSync(path.join(res, `mipmap-${density}/ic_launcher_kmz_background.png`));
    if (bg.equals(fixturePng)) fail(`background KMZ mipmap-${density} não virou fundo sólido escuro`);
  }
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}

console.log('OK: ícone launcher ic_launcher_kmz* (adaptive/round/monochrome, fundo escuro, manifesto KMZ, sem nome antigo nem vetor padrão).');
