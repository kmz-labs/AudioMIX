import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  PRESET_ACCENTS, normalizeHex, contrastRatio, onAccentColor,
  accessibleAccent, resolveDark, sanitizeTheme, themeVariables,
} from '../src/theme.js';

assert.equal(normalizeHex('#ABCDEF'), '#abcdef');
assert.equal(normalizeHex('lixo'), '#c1652e');
assert.equal(resolveDark('system', true), true);
assert.equal(resolveDark('system', false), false);
assert.equal(resolveDark('light', true), false);
assert.deepEqual(sanitizeTheme({ mode: 'x', accent: 'x' }), { mode: 'dark', accent: '#c1652e' });

// Toda cor pronta e cores extremas: acento acessível >=4.5 no fundo e texto legível no botão.
for (const accent of [...PRESET_ACCENTS.map((p) => p.value), '#ffffff', '#000000', '#ffff00', '#00ffff']) {
  for (const dark of [true, false]) {
    const bg = dark ? '#14100d' : '#faf7f0';
    assert.ok(contrastRatio(accessibleAccent(accent, dark), bg) >= 4.5, `${accent} dark=${dark}`);
    const resolved = themeVariables({ mode: dark ? 'dark' : 'light', accent }, dark);
    assert.ok(contrastRatio(resolved.accent, bg) >= 4.5);
    assert.ok(resolved.vars['--kmz-accent-rgb']);
    assert.equal(resolved.headerColor, bg);
  }
  assert.ok(contrastRatio(accent, onAccentColor(accent)) >= 3.5, `onAccent ${accent}`);
}

// Sem diálogo nativo e com créditos/copyright garantidos no app.
const app = readFileSync('src/App.jsx', 'utf8');
assert.ok(!/\b(confirm|alert|prompt)\s*\(/.test(app), 'sem confirm/alert/prompt nativo');
assert.ok(app.includes('© 2026 Kauã Mazur dos Reis / KMZ — todos os direitos reservados'));
assert.ok(app.includes('Aparência') && app.includes('Cor do app'));
assert.ok(app.includes('kmzsuportt1@gmail.com'));
console.log('OK: tema KMZ (contraste, modos, cor livre), modal próprio e créditos.');
