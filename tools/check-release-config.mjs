import { readFileSync, existsSync } from 'node:fs';

const fail = (msg) => { console.error(`FALHA: ${msg}`); process.exit(1); };
const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
const cap = JSON.parse(readFileSync('capacitor.config.json', 'utf8'));

if (!existsSync('package-lock.json')) fail('package-lock.json ausente (npm ci exige lockfile)');
const lock = JSON.parse(readFileSync('package-lock.json', 'utf8'));
if (lock.version !== pkg.version) fail('versão do lockfile difere do package.json');
if (pkg.version !== '1.2.3') fail(`versão esperada 1.2.3, package.json tem ${pkg.version}`);
if (lock.packages?.['']?.version !== pkg.version) fail('versão raiz do lockfile difere do package.json');
if (!lock.packages?.['']?.devDependencies?.['@capacitor/assets']) {
  fail('@capacitor/assets precisa estar em devDependencies e no lockfile');
}
if (pkg.license !== 'UNLICENSED') fail('package.json deve declarar license UNLICENSED');
if (!existsSync('LICENSE')) fail('LICENSE proprietária ausente');
if (!existsSync('THIRD-PARTY-NOTICES.md')) fail('THIRD-PARTY-NOTICES.md ausente');
const notices = readFileSync('THIRD-PARTY-NOTICES.md', 'utf8');
for (const term of ['SoundTouch', 'LGPL-2.1', 'lamejs', 'LGPL-3.0']) {
  if (!notices.includes(term)) fail(`aviso de terceiros sem ${term}`);
}
if (cap.appId !== 'com.kmz.tomplay') fail('appId deve ser com.kmz.tomplay');
if (cap.appName !== 'KMZ TomPlay') fail('appName deve ser KMZ TomPlay');
const app = readFileSync('src/App.jsx', 'utf8');
if (!app.includes('Licença ISC')) fail('créditos: Lucide é ISC, não MIT');
if (!app.includes('audioUtils')) fail('App.jsx deve usar audioUtils (limites/clamp)');
if (!app.includes("import { version as APP_VERSION } from '../package.json'")) {
  fail('créditos UI devem ler a versão do package.json (APP_VERSION)');
}
if (!app.includes('Versão {APP_VERSION}')) fail('créditos UI sem Versão {APP_VERSION}');
const workflow = readFileSync('.github/workflows/build-apk.yml', 'utf8');
if (!workflow.includes('CODE=$((10000 + GITHUB_RUN_NUMBER))')) {
  fail('workflow: versionCode deve ser 10000 + número da execução');
}
if (!workflow.includes('default: false')) fail('workflow: publish_release deve nascer false');
const configure = readFileSync('.github/scripts/configure_android_release.py', 'utf8');
if (!configure.includes('<= 10088')) fail('configure deve recusar versionCode <= 10088 (1.2.0)');
if (!existsSync('assets/icon.png')) fail('assets/icon.png ausente');
console.log(`OK: KMZ TomPlay ${pkg.version}, appId ${cap.appId}, lockfile e licenças presentes.`);
