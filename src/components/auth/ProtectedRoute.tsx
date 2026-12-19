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
    profileError,
    refreshProfile,
  } = useAuth();
  const location = useLocation();

  if (isAuthLoading) {
    return <AppLoadingScreen message="Verifying authentication session..." />;
  }

  if (!isSupabaseConfigured || !session) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (!profile && isProfileLoading) {
    return <AppLoadingScreen message="Loading organization workspace..." />;
  }

  if (!profile && profileError) {
    return (
      <AppLoadingScreen
        error={profileError}
        onRetry={() => void refreshProfile()}
      />
    );
  }

  if (requireOrganization && profile && profile.organizations.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }

  return <Outlet />;
}
