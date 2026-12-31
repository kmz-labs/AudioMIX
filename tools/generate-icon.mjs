// Gera assets/icon.png (1024) a partir de assets/icon.svg (PNG embutido),
// para o capacitor-assets usar o ícone aprovado do TomPlay no APK.
import fs from 'node:fs';
const svg = fs.readFileSync(new URL('../assets/icon.svg', import.meta.url), 'utf8');
const match = svg.match(/data:image\/png;base64,([A-Za-z0-9+/=]+)/);
if (!match) { console.error('assets/icon.svg sem PNG embutido'); process.exit(1); }
fs.writeFileSync(new URL('../assets/icon.png', import.meta.url), Buffer.from(match[1], 'base64'));
console.log('assets/icon.png gerado do ícone aprovado (1024x1024)');
