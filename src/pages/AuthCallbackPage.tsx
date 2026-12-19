import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { AppLoadingScreen } from "@/components/auth/AppLoadingScreen";

export function AuthCallbackPage() {
  const { session, profile, isAuthLoading, isProfileLoading } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const error = searchParams.get("error_description") || searchParams.get("error");
    if (error) {
      navigate(`/login?error_description=${encodeURIComponent(error)}`, { replace: true });
      return;
    }

    if (isAuthLoading || (session && isProfileLoading && !profile)) {
      return;
    }

    if (!session) {
      navigate("/login", { replace: true });
      return;
    }

    if (profile && profile.organizations.length === 0) {
      navigate("/onboarding", { replace: true });
      return;
    }

    navigate("/", { replace: true });
  }, [isAuthLoading, isProfileLoading, navigate, profile, searchParams, session]);

  return <AppLoadingScreen message="Completing authentication..." />;
}
