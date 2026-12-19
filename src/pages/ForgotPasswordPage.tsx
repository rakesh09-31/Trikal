import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, ShieldCheck } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function ForgotPasswordPage() {
  const { isSupabaseConfigured, resetPasswordForEmail } = useAuth();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (isSubmitting) return;
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      await resetPasswordForEmail(email.trim());
      setSent(true);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Could not send password reset email."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col justify-center bg-navy-950 px-4 py-12 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md space-y-6">
        <div className="flex items-center justify-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-lg shadow-emerald-600/20">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div className="text-lg font-bold tracking-wide text-white">TRACEX AI</div>
        </div>

        <Card className="border-navy-800 bg-white shadow-2xl">
          <CardHeader>
            <CardTitle className="text-xl text-navy-900">Reset your password</CardTitle>
            <CardDescription>
              Enter your account email and we&apos;ll send a secure password reset link.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {sent ? (
              <div className="space-y-4">
                <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <div>
                    If an account exists for <span className="font-medium">{email}</span>, a
                    password reset link has been sent.
                  </div>
                </div>
                <Link
                  to="/login"
                  className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-navy-800 px-4 text-sm font-medium text-white hover:bg-navy-700"
                >
                  Back to Sign In
                </Link>
              </div>
            ) : (
              <>
                {errorMessage && (
                  <div className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                    <span>{errorMessage}</span>
                  </div>
                )}

                <form onSubmit={handleSubmit} className="space-y-4">
                  <div className="space-y-1.5">
                    <label htmlFor="resetEmail" className="block text-xs font-medium text-slate-700">
                      Email address
                    </label>
                    <input
                      id="resetEmail"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      disabled={!isSupabaseConfigured || isSubmitting}
                      placeholder="name@company.com"
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                    />
                  </div>
                  <Button
                    type="submit"
                    className="h-10 w-full rounded-lg"
                    disabled={!isSupabaseConfigured || isSubmitting}
                  >
                    {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                    Send Reset Link
                  </Button>
                </form>

                <Link
                  to="/login"
                  className="flex items-center justify-center gap-1.5 text-xs font-medium text-slate-600 hover:text-emerald-700"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  Back to Sign In
                </Link>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
