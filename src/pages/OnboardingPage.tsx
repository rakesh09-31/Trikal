import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { AlertCircle, Building2, Loader2, LogOut } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function OnboardingPage() {
  const { user, profile, bootstrapOrganization, signOut } = useAuth();
  const navigate = useNavigate();

  const initialOrgName =
    (user?.user_metadata?.pending_org_name as string | undefined) ?? "";
  const initialFullName =
    (user?.user_metadata?.full_name as string | undefined) ?? "";

  const [organizationName, setOrganizationName] = useState(initialOrgName);
  const [fullName, setFullName] = useState(initialFullName);
  const [gstin, setGstin] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (profile && profile.organizations.length > 0) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      await bootstrapOrganization({
        organization_name: organizationName.trim(),
        full_name: fullName.trim() || undefined,
        gstin: gstin.trim() || undefined,
      });
      navigate("/", { replace: true });
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to initialize organization."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col justify-center bg-navy-950 px-4 py-12 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md space-y-4">
        <Card className="border-navy-800 bg-white shadow-xl">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Building2 className="h-5 w-5 text-emerald-600" />
                <CardTitle className="text-lg text-navy-900">
                  Complete Organization Setup
                </CardTitle>
              </div>
              <Button variant="ghost" size="sm" onClick={() => void signOut()}>
                <LogOut className="h-4 w-4" />
                Sign Out
              </Button>
            </div>
            <CardDescription>
              Create your isolated MSME workspace for{" "}
              <span className="font-medium text-slate-800">{user?.email}</span>.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {errorMessage && (
              <div className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                <span>{errorMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3.5">
              <div className="space-y-1.5">
                <label htmlFor="orgFullName" className="block text-xs font-medium text-slate-700">
                  Full Name
                </label>
                <input
                  id="orgFullName"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={isSubmitting}
                  placeholder="Rakesh Sharma"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="orgName" className="block text-xs font-medium text-slate-700">
                  Organization / Company Name
                </label>
                <input
                  id="orgName"
                  type="text"
                  required
                  minLength={2}
                  value={organizationName}
                  onChange={(e) => setOrganizationName(e.target.value)}
                  disabled={isSubmitting}
                  placeholder="Apex Precision Components Pvt Ltd"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="orgGstin" className="block text-xs font-medium text-slate-700">
                  GSTIN (Optional)
                </label>
                <input
                  id="orgGstin"
                  type="text"
                  maxLength={20}
                  value={gstin}
                  onChange={(e) => setGstin(e.target.value.toUpperCase())}
                  disabled={isSubmitting}
                  placeholder="27AABCU9603R1ZM"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm text-slate-900 focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
                />
              </div>

              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Creating Organization...
                  </>
                ) : (
                  "Create Organization & Continue"
                )}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
