// Gera assets/icon.png (1024) a partir de assets/icon.svg (PNG embutido),
// para o capacitor-assets usar o ícone aprovado do TomPlay no APK.
//
// assets/icon.png é GERADO (não versionado): a fonte única é o icon.svg,
// cujo PNG embutido veio da arte aprovada do TomPlay (T equalizador verde
// com play, fundo escuro; cantos brancos da arte preenchidos com o fundo
// #1E1D26 para o launcher adaptativo não mostrar moldura branca).
// Antes ele ficava commitado com o ícone antigo e só era sobrescrito no
// prebuild; qualquer caminho que rodasse o capacitor-assets sem build
// antes embarcava o ícone velho. Roda no pretest e no prebuild.
import fs from 'node:fs';
const svg = fs.readFileSync(new URL('../assets/icon.svg', import.meta.url), 'utf8');
const match = svg.match(/data:image\/png;base64,([A-Za-z0-9+/=]+)/);
if (!match) { console.error('assets/icon.svg sem PNG embutido'); process.exit(1); }
const png = Buffer.from(match[1], 'base64');
const isPng = png.length > 24 && png.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]));
const width = isPng ? png.readUInt32BE(16) : 0;
const height = isPng ? png.readUInt32BE(20) : 0;
if (!isPng || width !== 1024 || height !== 1024) {
  console.error(`ícone embutido inválido: PNG=${isPng} ${width}x${height} (esperado 1024x1024)`);
  process.exit(1);
}
fs.writeFileSync(new URL('../assets/icon.png', import.meta.url), png);
console.log('assets/icon.png gerado do ícone aprovado (1024x1024)');
