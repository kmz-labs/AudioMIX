// Sistema de temas KMZ do TomPlay: modo claro/escuro/sistema + cor livre.
// Funções puras (testáveis) — a aplicação no DOM fica no App.jsx.
export const THEME_STORAGE_KEY = 'kmz-tomplay-theme';
export const DEFAULT_THEME = { mode: 'dark', accent: '#c1652e' };
export const PRESET_ACCENTS = [
  { name: 'Cobre KMZ', value: '#c1652e' },
  { name: 'Verde KMZ', value: '#15803d' },
  { name: 'Azul', value: '#2563eb' },
  { name: 'Roxo', value: '#7c3aed' },
  { name: 'Rosa', value: '#db2777' },
  { name: 'Vermelho', value: '#dc2626' },
  { name: 'Laranja', value: '#ea580c' },
  { name: 'Turquesa', value: '#0d9488' },
  { name: 'Grafite', value: '#475569' },
];

export function normalizeHex(value, fallback = DEFAULT_THEME.accent) {
  if (typeof value !== 'string') return fallback;
  const m = value.trim().match(/^#?([0-9a-f]{6})$/i);
  return m ? `#${m[1].toLowerCase()}` : fallback;
}

export function hexToRgb(hex) {
  const h = normalizeHex(hex).slice(1);
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}

function luminance([r, g, b]) {
  const f = (v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

export function contrastRatio(a, b) {
  const [l1, l2] = [luminance(hexToRgb(a)), luminance(hexToRgb(b))].sort((x, y) => y - x);
  return (l1 + 0.05) / (l2 + 0.05);
}

// Texto legível sobre a cor escolhida (branco ou quase-preto, o de maior contraste).
export function onAccentColor(accent) {
  return contrastRatio(accent, '#ffffff') >= contrastRatio(accent, '#14100d') ? '#ffffff' : '#14100d';
}

function mix(hex, target, amount) {
  const a = hexToRgb(hex); const b = hexToRgb(target);
  return `#${a.map((v, i) => Math.round(v + (b[i] - v) * amount).toString(16).padStart(2, '0')).join('')}`;
}

// Ajusta a cor até ter contraste >= 4.5 contra o fundo do modo (texto/ícones).
export function accessibleAccent(accent, dark) {
  const bg = dark ? '#14100d' : '#faf7f0';
  let color = normalizeHex(accent);
  for (let i = 0; i < 24 && contrastRatio(color, bg) < 4.5; i++) {
    color = mix(color, dark ? '#ffffff' : '#000000', 0.12);
  }
  return color;
}

export function resolveDark(mode, systemDark) {
  if (mode === 'light') return false;
  if (mode === 'dark') return true;
  return Boolean(systemDark);
}

export function sanitizeTheme(raw) {
  const mode = ['light', 'dark', 'system'].includes(raw?.mode) ? raw.mode : DEFAULT_THEME.mode;
  return { mode, accent: normalizeHex(raw?.accent) };
}

// Variáveis CSS (tripletos RGB p/ Tailwind com alpha) do tema resolvido.
export function themeVariables(theme, systemDark) {
  const dark = resolveDark(theme.mode, systemDark);
  const accent = accessibleAccent(theme.accent, dark);
  const strong = mix(accent, dark ? '#000000' : '#000000', 0.18);
  const soft = mix(accent, dark ? '#ffffff' : '#ffffff', 0.22);
  const vars = dark ? {
    '--kmz-bg-rgb': '20 16 13', '--kmz-deep-rgb': '15 11 8',
    '--kmz-surface-rgb': '28 23 18', '--kmz-elevated-rgb': '36 30 23',
    '--kmz-hover-rgb': '46 39 29', '--kmz-text-rgb': '237 230 214',
    '--kmz-dim-rgb': '184 175 160', '--kmz-faint-rgb': '150 140 126',
    '--kmz-border': 'rgba(255,255,255,0.08)',
  } : {
    '--kmz-bg-rgb': '250 247 240', '--kmz-deep-rgb': '243 238 228',
    '--kmz-surface-rgb': '255 255 255', '--kmz-elevated-rgb': '241 234 221',
    '--kmz-hover-rgb': '232 222 203', '--kmz-text-rgb': '36 30 23',
    '--kmz-dim-rgb': '92 82 68', '--kmz-faint-rgb': '110 100 86',
    '--kmz-border': 'rgba(36,30,23,0.12)',
  };
  const triplet = (hex) => hexToRgb(hex).join(' ');
  return {
    dark,
    accent,
    onAccent: onAccentColor(strong),
    headerColor: dark ? '#14100d' : '#faf7f0',
    vars: {
      ...vars,
      '--kmz-accent-rgb': triplet(accent),
      '--kmz-accent-strong-rgb': triplet(strong),
      '--kmz-accent-soft-rgb': triplet(soft),
      '--kmz-on-accent': onAccentColor(strong),
    },
  };
}
