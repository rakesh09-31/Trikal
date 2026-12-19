/** Centralized TRACEX AI Dark Cinematic Design Tokens & Motion Presets */

export const TRACEX_TOKENS = {
  colors: {
    bgMain: "#050505",
    bgSecondary: "#0B0A10",
    card: "#101014",
    elevated: "#17131F",
    purple: "#A855F7",
    violet: "#9333EA",
    magenta: "#D946EF",
    electricBlue: "#22B8FF",
    textPrimary: "#FFFFFF",
    textSecondary: "#A1A1AA",
    border: "rgba(255,255,255,0.09)",
  },
  gradients: {
    primary: "linear-gradient(135deg, #A855F7 0%, #D946EF 52%, #22B8FF 100%)",
    subtle: "linear-gradient(135deg, rgba(168,85,247,0.16) 0%, rgba(217,70,239,0.10) 50%, rgba(34,184,255,0.12) 100%)",
  },
} as const;

export const MOTION_EASE = [0.22, 1, 0.36, 1] as const;

export const pageTransition = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -6 },
  transition: { duration: 0.28, ease: MOTION_EASE },
};

export const cardHoverMotion = {
  whileHover: { y: -3, transition: { duration: 0.2, ease: MOTION_EASE } },
  whileTap: { scale: 0.99 },
};
