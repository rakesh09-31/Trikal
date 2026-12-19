import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2, ShieldCheck } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function ResetPasswordPage() {
  const { session, updatePassword } = useAuth();
  const navigate = useNavigate();

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [updated, setUpdated] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (isSubmitting) return;
    setErrorMessage(null);

    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/[0-9]/.test(password)) {
      setErrorMessage("Password must be at least 8 characters and include both letters and numbers.");
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage("Password and confirmation do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      await updatePassword(password);
      setUpdated(true);
      window.setTimeout(() => navigate("/", { replace: true }), 1500);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to update password.");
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
            <CardTitle className="text-xl text-navy-900">Set new password</CardTitle>
            <CardDescription>Choose a strong password for your TRACEX AI account.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {updated ? (
              <div className="flex items-start gap-2 rounded-md border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <span>Password updated successfully. Redirecting to your dashboard...</span>
              </div>
            ) : !session ? (
              <div className="space-y-4">
                <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                  No active recovery session detected. Open the password reset link from your email,
                  or request a new one.
                </div>
                <Link
                  to="/forgot-password"
                  className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-navy-800 px-4 text-sm font-medium text-white hover:bg-navy-700"
                >
                  Request New Reset Link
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

                <form onSubmit={handleSubmit} className="space-y-3.5">
                  <div className="space-y-1.5">
                    <label htmlFor="newPassword" className="block text-xs font-medium text-slate-700">
                      New password
                    </label>
                    <input
                      id="newPassword"
                      type="password"
                      required
                      minLength={8}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label
                      htmlFor="confirmNewPassword"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Confirm new password
                    </label>
                    <input
                      id="confirmNewPassword"
                      type="password"
                      required
                      minLength={8}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                    />
                  </div>
                  <Button type="submit" className="h-10 w-full rounded-lg" disabled={isSubmitting}>
                    {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                    Update Password
                  </Button>
                </form>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
