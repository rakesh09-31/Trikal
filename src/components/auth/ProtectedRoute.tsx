import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { AppLoadingScreen } from "@/components/auth/AppLoadingScreen";

interface ProtectedRouteProps {
  requireOrganization?: boolean;
}

export function ProtectedRoute({ requireOrganization = true }: ProtectedRouteProps) {
  const {
    isSupabaseConfigured,
    session,
    profile,
    isAuthLoading,
    isProfileLoading,
  } = useAuth();
  const location = useLocation();

  if (isAuthLoading || (session && isProfileLoading && !profile)) {
    return <AppLoadingScreen message="Verifying session & organization access..." />;
  }

  if (!isSupabaseConfigured || !session) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requireOrganization && profile && profile.organizations.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }

  return <Outlet />;
}
