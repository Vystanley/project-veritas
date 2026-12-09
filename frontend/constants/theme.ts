// VERITAS Design System
// Charcoal dark theme with two opposing signals, blue and red, matching the
// website (web/src/index.css).

export const colors = {
  bg: '#0D0E11',
  surface: '#16171C',
  surfaceLight: '#1E2027',
  border: '#2C2E36',
  borderLight: '#383B45',

  accent: '#4674FF',
  accentDark: '#3A5FD6',
  accentMuted: 'rgba(70, 116, 255, 0.12)',
  accentBorder: 'rgba(70, 116, 255, 0.3)',

  // The opposing bloc colour, used sparingly as a second highlight.
  accent2: '#EC3038',
  accent2Muted: 'rgba(236, 48, 56, 0.12)',

  text: '#EAF0F3',
  textSecondary: '#A0A8B2',
  textMuted: '#6A707C',

  error: '#E74C3C',
  errorBg: 'rgba(231, 76, 60, 0.1)',
  errorBorder: 'rgba(231, 76, 60, 0.25)',

  success: '#4CAF50',
  successBg: 'rgba(76, 175, 80, 0.1)',

  warning: '#F59E0B',
  warningBg: 'rgba(245, 158, 11, 0.1)',
  warningBorder: 'rgba(245, 158, 11, 0.25)',

  white: '#FFFFFF',
  black: '#000000',
};

export const fonts = {
  regular: 'Inter-Regular',
  semiBold: 'Inter-SemiBold',
  /** Wide display face for large headings, as on the website. */
  display: 'Unbounded-Light',
};

export const spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
};

export const radius = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  round: 999,
};
