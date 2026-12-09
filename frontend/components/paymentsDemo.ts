import { Alert, Platform } from 'react-native';

// Veritas is a demo: the plans are shown so people can see how upgrading
// would work, but no checkout opens and nothing is charged. The backend
// refuses payments too unless PAYMENTS_ENABLED is set there.
export const PAYMENTS_ENABLED = process.env.EXPO_PUBLIC_PAYMENTS_ENABLED === 'true';

const PLAN_LABELS: Record<string, string> = {
  premium_monthly: 'Premium Monthly ($13.99)',
  premium_annual: 'Premium Annual ($119)',
};

export function showPaymentsDemoNotice(plan: string) {
  const title = 'Demo version';
  const message =
    `Payments are turned off in this demo, so nothing is charged. ` +
    `In the full app this opens a secure Stripe checkout for ${PLAN_LABELS[plan] ?? 'Premium'}.`;
  if (Platform.OS === 'web') window.alert(`${title}\n\n${message}`);
  else Alert.alert(title, message);
}
