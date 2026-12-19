import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { AlertCircle, Eye, EyeOff, Loader2, ShieldCheck } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function LoginPage() {
  const { isSupabaseConfigured, session, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    searchParams.get("error_description") || searchParams.get("error") || null
  );
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (session) {
    const redirectTo =
      (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? "/dashboard";
    return <Navigate to={redirectTo} replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (isSubmitting) return;
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      await signIn(email.trim(), password);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Invalid email or password.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="relative flex min-h-screen flex-col justify-center overflow-hidden bg-[#050505] px-4 py-12 text-white sm:px-6 lg:px-8">
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute left-1/2 top-1/4 h-96 w-96 -translate-x-1/2 rounded-full bg-purple-600/20 blur-[120px]" />
        <div className="absolute bottom-1/4 right-1/3 h-72 w-72 rounded-full bg-[#22B8FF]/10 blur-[100px]" />
      </div>

      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="relative z-10 mx-auto w-full max-w-md space-y-6"
      >
        <div className="flex flex-col items-center text-center">
          <div className="bg-tracex-gradient flex h-14 w-14 items-center justify-center rounded-2xl text-white shadow-[0_0_32px_-6px_rgba(168,85,247,0.8)]">
            <ShieldCheck className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-2xl font-extrabold tracking-tight text-white">
            TRACEX <span className="text-tracex-gradient">AI</span>
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            Every Business Connected. Every Order Tracked. Every Transaction Verified.
          </p>
        </div>

        <Card className="border-white/[0.1] bg-[#101014]/95 shadow-2xl">
          <CardHeader className="pb-4">
            <CardTitle className="text-xl text-white">Sign in to workspace</CardTitle>
            <CardDescription className="text-zinc-400">
              Access your industrial marketplace, orders, and transaction evidence.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!isSupabaseConfigured && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300">
                Authentication is unavailable because Supabase environment variables are not configured.
              </div>
            )}

            {errorMessage && (
              <div className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                <span>{errorMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="email" className="block text-xs font-medium text-zinc-300">
                  Work email
                </label>
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={!isSupabaseConfigured || isSubmitting}
                  placeholder="procurement@company.com"
                  className="w-full rounded-xl border border-white/10 bg-[#0B0A10] px-3.5 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-purple-500 focus:outline-none"
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label htmlFor="password" className="block text-xs font-medium text-zinc-300">
                    Password
                  </label>
                  <Link to="/forgot-password" className="text-xs font-medium text-purple-400 hover:text-purple-300">
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    disabled={!isSupabaseConfigured || isSubmitting}
                    placeholder="••••••••"
                    className="w-full rounded-xl border border-white/10 bg-[#0B0A10] px-3.5 py-2.5 pr-10 text-sm text-white placeholder:text-zinc-500 focus:border-purple-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute right-3 top-2.5 text-zinc-400 hover:text-white"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <Button type="submit" size="lg" className="w-full" disabled={!isSupabaseConfigured || isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Signing in...
                  </>
                ) : (
                  "Sign in"
                )}
              </Button>
            </form>

            <p className="pt-2 text-center text-xs text-zinc-400">
              Don&apos;t have an account?{" "}
              <Link to="/register" className="font-semibold text-purple-400 hover:text-purple-300">
                Create workspace
              </Link>
            </p>
          </CardContent>
        </Card>
      </motion.div>
    </div>
  );
}
