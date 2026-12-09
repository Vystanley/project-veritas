export type VerdictKind = "true" | "mostly-true" | "mixed" | "mostly-false" | "false" | "unknown";

export interface Verdict {
  kind: VerdictKind;
  label: string;
  /** Tailwind text colour class for this verdict. */
  text: string;
  /** Tailwind background colour class for this verdict. */
  bg: string;
}

// Full class names are spelled out so Tailwind's scanner can see them.
const VERDICTS: Record<VerdictKind, Verdict> = {
  true: { kind: "true", label: "True", text: "text-v-true", bg: "bg-v-true" },
  "mostly-true": { kind: "mostly-true", label: "Mostly true", text: "text-v-mostly-true", bg: "bg-v-mostly-true" },
  mixed: { kind: "mixed", label: "Partly true", text: "text-v-mixed", bg: "bg-v-mixed" },
  "mostly-false": { kind: "mostly-false", label: "Mostly false", text: "text-v-mostly-false", bg: "bg-v-mostly-false" },
  false: { kind: "false", label: "False", text: "text-v-false", bg: "bg-v-false" },
  unknown: { kind: "unknown", label: "Unclear", text: "text-v-unknown", bg: "bg-v-unknown" },
};

/**
 * The model returns free-text verdicts ("Mostly True", "Partially true",
 * "Unable to Determine", "Misleading" ...). Map them onto a fixed scale.
 */
export function parseVerdict(raw: string | null | undefined): Verdict {
  const v = (raw ?? "").trim().toLowerCase();
  if (!v) return VERDICTS.unknown;
  if (v.startsWith("mostly true")) return VERDICTS["mostly-true"];
  if (v.startsWith("mostly false")) return VERDICTS["mostly-false"];
  if (v.includes("partial") || v.includes("mixed") || v.includes("misleading") || v.includes("half")) {
    return VERDICTS.mixed;
  }
  if (v === "true" || v === "accurate" || v === "correct") return VERDICTS.true;
  if (v === "false" || v === "inaccurate" || v === "incorrect" || v === "fabricated") return VERDICTS.false;
  return VERDICTS.unknown;
}

/** Ordered scale, used to draw the verdict meter. */
export const VERDICT_SCALE: Verdict[] = [
  VERDICTS.false,
  VERDICTS["mostly-false"],
  VERDICTS.mixed,
  VERDICTS["mostly-true"],
  VERDICTS.true,
];
