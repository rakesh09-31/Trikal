import { AlertCircle, RefreshCw, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";

interface AppLoadingScreenProps {
  message?: string;
  error?: string | null;
  onRetry?: () => void;
}

export function AppLoadingScreen({
  message = "Initializing secure workspace...",
  error = null,
  onRetry,
}: AppLoadingScreenProps) {
  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-navy-950 px-6 text-white">
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute left-1/2 top-1/2 h-96 w-96 -translate-x-1/2 -translate-y-1/2 rounded-full bg-emerald-600/10 blur-3xl" />
      </div>

      <div className="relative z-10 flex w-full max-w-sm flex-col items-center text-center">
        <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-600 shadow-lg shadow-emerald-600/25">
          <ShieldCheck className="h-9 w-9 text-white" />
        </div>

        <h1 className="mt-5 text-2xl font-bold tracking-wide text-white">TRACEX AI</h1>
        <p className="mt-1.5 text-xs tracking-wide text-slate-400">
          Intelligent Transaction Evidence &amp; Receivables Platform
        </p>

        {error ? (
          <div className="mt-8 w-full space-y-4 rounded-xl border border-red-500/30 bg-navy-900/90 p-5 text-left">
            <div className="flex items-start gap-2.5 text-xs text-red-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <div className="space-y-1">
                <div className="font-semibold text-red-200">Unable to finish initialization</div>
                <p className="leading-relaxed text-slate-300">{error}</p>
              </div>
            </div>
            {onRetry && (
              <Button
                variant="default"
                size="sm"
                className="w-full"
                onClick={onRetry}
              >
                <RefreshCw className="h-4 w-4" />
                Retry Connection
              </Button>
            )}
          </div>
        ) : (
          <div className="mt-8 w-full max-w-[220px] space-y-3">
            <div className="h-1 w-full overflow-hidden rounded-full bg-navy-800">
              <div className="h-full w-2/5 animate-pulse rounded-full bg-emerald-500" />
            </div>
            <p className="text-xs text-slate-400">{message}</p>
          </div>
        )}
      </div>
    </div>
  );
}
