import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import type { Session, User } from "@supabase/supabase-js";
import { useQueryClient } from "@tanstack/react-query";
import {
  apiClient,
  type BootstrapOrganizationPayload,
  type MeResponse,
  type OrganizationMembership,
} from "@/lib/api";
import { isSupabaseConfigured } from "@/lib/env";
import { supabase } from "@/lib/supabase";

interface SignUpParams {
  fullName: string;
  organizationName?: string;
  email: string;
  password: string;
}

interface SignUpResult {
  requiresEmailVerification: boolean;
}

interface AuthContextValue {
  isSupabaseConfigured: boolean;
  session: Session | null;
  user: User | null;
  profile: MeResponse | null;
  activeOrganization: OrganizationMembership | null;
  isAppInitializing: boolean;
  initStatusMessage: string;
  initError: string | null;
  isAuthLoading: boolean;
  isProfileLoading: boolean;
  profileError: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (params: SignUpParams) => Promise<SignUpResult>;
  signInWithGoogle: () => Promise<void>;
  resetPasswordForEmail: (email: string) => Promise<void>;
  updatePassword: (newPassword: string) => Promise<void>;
  signOut: () => Promise<void>;
  retryAuthInit: () => void;
  refreshProfile: () => Promise<MeResponse | null>;
  bootstrapOrganization: (payload: BootstrapOrganizationPayload) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);
const INIT_TIMEOUT_MS = 10000;

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<Session | null>(null);
  const [isAuthLoading, setIsAuthLoading] = useState<boolean>(isSupabaseConfigured);
  const [isAppInitializing, setIsAppInitializing] = useState<boolean>(isSupabaseConfigured);
  const [initStatusMessage, setInitStatusMessage] = useState<string>(
    "Checking authentication session..."
  );
  const [initError, setInitError] = useState<string | null>(null);
  const [initAttempt, setInitAttempt] = useState<number>(0);

  const [profile, setProfile] = useState<MeResponse | null>(null);
  const [isProfileLoading, setIsProfileLoading] = useState<boolean>(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const initCompletedRef = useRef(false);

  const loadProfileForToken = useCallback(
    async (accessToken: string): Promise<MeResponse | null> => {
      setIsProfileLoading(true);
      setProfileError(null);
      try {
        const me = await apiClient.getMe(accessToken);
        setProfile(me);
        return me;
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Failed to load user profile.";
        setProfileError(message);
        setProfile(null);
        return null;
      } finally {
        setIsProfileLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (!supabase) {
      setIsAuthLoading(false);
      setIsAppInitializing(false);
      return;
    }

    let mounted = true;
    initCompletedRef.current = false;
    setInitError(null);
    setIsAppInitializing(true);
    setInitStatusMessage("Restoring session...");

    const timeoutId = window.setTimeout(() => {
      if (!mounted || initCompletedRef.current) return;
      setInitError(
        "Initialization timed out while checking your session or backend connection. Please try again."
      );
      setIsAuthLoading(false);
    }, INIT_TIMEOUT_MS);

    void supabase.auth
      .getSession()
      .then(async ({ data, error }) => {
        if (!mounted) return;
        if (error) {
          setProfileError(error.message);
        }
        const activeSession = data.session ?? null;
        setSession(activeSession);
        setIsAuthLoading(false);

        if (activeSession?.access_token) {
          setInitStatusMessage("Loading organization workspace...");
          await loadProfileForToken(activeSession.access_token);
        }

        if (!mounted) return;
        initCompletedRef.current = true;
        window.clearTimeout(timeoutId);
        setIsAppInitializing(false);
      })
      .catch((err) => {
        if (!mounted) return;
        window.clearTimeout(timeoutId);
        setIsAuthLoading(false);
        setInitError(
          err instanceof Error ? err.message : "Failed to initialize authentication."
        );
      });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);
      setIsAuthLoading(false);
      if (nextSession?.access_token) {
        void loadProfileForToken(nextSession.access_token);
      } else {
        setProfile(null);
        setProfileError(null);
        queryClient.clear();
      }
    });

    return () => {
      mounted = false;
      window.clearTimeout(timeoutId);
      subscription.unsubscribe();
    };
  }, [initAttempt, loadProfileForToken, queryClient]);

  const retryAuthInit = useCallback(() => {
    setInitAttempt((n) => n + 1);
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    if (!supabase) {
      throw new Error(
        "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY."
      );
    }
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw new Error(error.message);
    if (!data.session) {
      throw new Error("No active session returned by Supabase.");
    }
  }, []);

  const signUp = useCallback(
    async ({
      fullName,
      organizationName,
      email,
      password,
    }: SignUpParams): Promise<SignUpResult> => {
      if (!supabase) {
        throw new Error(
          "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY."
        );
      }
      const cleanOrg = organizationName?.trim() || "";
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback`,
          data: {
            full_name: fullName.trim(),
            ...(cleanOrg ? { pending_org_name: cleanOrg } : {}),
          },
        },
      });
      if (error) throw new Error(error.message);

      if (data.session?.access_token) {
        if (cleanOrg) {
          await apiClient.bootstrapOrganization(data.session.access_token, {
            organization_name: cleanOrg,
            full_name: fullName.trim(),
          });
        }
        await loadProfileForToken(data.session.access_token);
        return { requiresEmailVerification: false };
      }

      return { requiresEmailVerification: true };
    },
    [loadProfileForToken]
  );

  const signInWithGoogle = useCallback(async () => {
    // Google Sign-In is temporarily disabled (Phase M). Use email/password authentication.
    throw new Error("Google Sign-In is temporarily disabled. Please sign in with email and password.");
  }, []);

  const resetPasswordForEmail = useCallback(async (email: string) => {
    if (!supabase) {
      throw new Error(
        "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY."
      );
    }
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    if (error) throw new Error(error.message);
  }, []);

  const updatePassword = useCallback(async (newPassword: string) => {
    if (!supabase) {
      throw new Error(
        "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY."
      );
    }
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) throw new Error(error.message);
  }, []);

  const signOut = useCallback(async () => {
    if (!supabase) return;
    const { error } = await supabase.auth.signOut();
    if (error) throw new Error(error.message);
    setSession(null);
    setProfile(null);
    setProfileError(null);
    queryClient.clear();
  }, [queryClient]);

  const refreshProfile = useCallback(async () => {
    if (!session?.access_token) return null;
    return loadProfileForToken(session.access_token);
  }, [loadProfileForToken, session?.access_token]);

  const bootstrapOrganization = useCallback(
    async (payload: BootstrapOrganizationPayload) => {
      if (!session?.access_token) {
        throw new Error("You must be signed in to create an organization.");
      }
      await apiClient.bootstrapOrganization(session.access_token, payload);
      await loadProfileForToken(session.access_token);
    },
    [loadProfileForToken, session?.access_token]
  );

  return (
    <AuthContext.Provider
      value={{
        isSupabaseConfigured,
        session,
        user: session?.user ?? null,
        profile,
        activeOrganization: profile?.active_organization ?? null,
        isAppInitializing,
        initStatusMessage,
        initError,
        isAuthLoading,
        isProfileLoading,
        profileError,
        signIn,
        signUp,
        signInWithGoogle,
        resetPasswordForEmail,
        updatePassword,
        signOut,
        retryAuthInit,
        refreshProfile,
        bootstrapOrganization,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
