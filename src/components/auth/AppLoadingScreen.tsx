import { motion, useReducedMotion } from "framer-motion";
import { AlertCircle, RefreshCw, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";

interface AppLoadingScreenProps {
  message?: string;
  error?: string | null;
  onRetry?: () => void;
}

export function AppLoadingScreen({
  message = "Initializing secure industrial workspace...",
  error = null,
  onRetry,
}: AppLoadingScreenProps) {
  const reduced = useReducedMotion();

  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center overflow-hidden bg-[#050505] px-6 text-white">
      {/* Subtle moving ambient purple / magenta / electric-blue glows */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <motion.div
          animate={reduced ? undefined : { scale: [1, 1.08, 1], opacity: [0.35, 0.52, 0.35] }}
          transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
          className="absolute left-1/2 top-1/2 h-[28rem] w-[28rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-purple-600/20 blur-[110px]"
        />
        <motion.div
          animate={reduced ? undefined : { x: [-20, 20, -20], y: [10, -15, 10] }}
          transition={{ duration: 9, repeat: Infinity, ease: "easeInOut" }}
          className="absolute left-1/3 top-1/3 h-72 w-72 rounded-full bg-fuchsia-500/15 blur-[100px]"
        />
        <div className="absolute bottom-1/4 right-1/3 h-64 w-64 rounded-full bg-[#22B8FF]/10 blur-[100px]" />
      </div>

      <motion.div
        initial={reduced ? undefined : { opacity: 0, scale: 0.94 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
        className="relative z-10 flex w-full max-w-md flex-col items-center text-center"
      >
        {/* Centered TRACEX AI Logo with ambient halo */}
        <div className="relative flex items-center justify-center">
          <div className="absolute h-24 w-24 rounded-3xl bg-tracex-gradient opacity-35 blur-xl" />
          <motion.div
            initial={reduced ? undefined : { scale: 0.85 }}
            animate={{ scale: 1 }}
            transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
            className="bg-tracex-gradient relative flex h-20 w-20 items-center justify-center rounded-3xl shadow-[0_0_40px_-6px_rgba(168,85,247,0.75)] ring-1 ring-white/20"
          >
            <ShieldCheck className="h-10 w-10 text-white" />
          </motion.div>
        </div>

        <h1 className="mt-6 text-3xl font-extrabold tracking-tight text-white">
          TRACEX <span className="text-tracex-gradient">AI</span>
        </h1>
        <p className="mt-2 max-w-sm text-xs font-medium tracking-wide text-zinc-400">
          Every Business Connected. Every Order Tracked. Every Transaction Verified.
        </p>

        {error ? (
          <div className="mt-8 w-full space-y-4 rounded-2xl border border-rose-500/30 bg-[#101014]/95 p-5 text-left backdrop-blur">
            <div className="flex items-start gap-2.5 text-xs text-rose-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <div className="space-y-1">
                <div className="font-semibold text-rose-200">Unable to finish initialization</div>
                <p className="leading-relaxed text-zinc-300">{error}</p>
              </div>
            </div>
            {onRetry && (
              <Button variant="default" size="sm" className="w-full" onClick={onRetry}>
                <RefreshCw className="h-4 w-4" />
                Retry Connection
              </Button>
            )}
          </div>
        ) : (
          <div className="mt-9 flex flex-col items-center space-y-3">
            {/* Sequential Three-Dot Loading Animation */}
            <div className="flex items-center gap-2.5" aria-label="Loading">
              {[0, 1, 2].map((idx) => (
                <motion.span
                  key={idx}
                  className="h-2.5 w-2.5 rounded-full bg-tracex-gradient shadow-[0_0_12px_rgba(168,85,247,0.8)]"
                  animate={
                    reduced
                      ? undefined
                      : {
                          opacity: [0.3, 1, 0.3],
                          scale: [0.85, 1.25, 0.85],
                        }
                  }
                  transition={{
                    duration: 1.1,
                    repeat: Infinity,
                    delay: idx * 0.18,
                    ease: "easeInOut",
                  }}
                />
              ))}
            </div>
            <p className="text-xs text-zinc-500">{message}</p>
          </div>
        )}
      </motion.div>
    </div>
  );
}
