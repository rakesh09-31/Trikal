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
const SESSION_TIMEOUT_MS = 8000;

function withTimeout<T>(promise: Promise<T>, timeoutMs: number, message: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(message)), timeoutMs);
    promise.then(
      (value) => {
        window.clearTimeout(timer);
        resolve(value);
      },
      (err) => {
        window.clearTimeout(timer);
        reject(err);
      }
    );
  });
}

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
  const inFlightProfileRef = useRef<{ token: string; promise: Promise<MeResponse | null> } | null>(
    null
  );
  const lastLoadedTokenRef = useRef<string | null>(null);

  const loadProfileForToken = useCallback(
    async (accessToken: string, force = false): Promise<MeResponse | null> => {
      if (!force && inFlightProfileRef.current?.token === accessToken) {
        return inFlightProfileRef.current.promise;
      }

      setIsProfileLoading(true);
      setProfileError(null);

      const promise = (async () => {
        try {
          const me = await apiClient.getMe(accessToken);
          lastLoadedTokenRef.current = accessToken;
          setProfile(me);
          return me;
        } catch (err) {
          const message =
            err instanceof Error ? err.message : "Failed to load user profile from backend.";
          setProfileError(message);
          setProfile(null);
          return null;
        } finally {
          if (inFlightProfileRef.current?.token === accessToken) {
            inFlightProfileRef.current = null;
          }
          setIsProfileLoading(false);
        }
      })();

      inFlightProfileRef.current = { token: accessToken, promise };
      return promise;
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
    setInitError(null);
    setIsAppInitializing(true);
    setIsAuthLoading(true);
    setInitStatusMessage("Restoring session...");

    void withTimeout(
      supabase.auth.getSession(),
      SESSION_TIMEOUT_MS,
      "Session check timed out while contacting Supabase Auth. Please check your connection and try again."
    )
      .then(({ data, error }) => {
        if (!mounted) return;
        if (error) {
          setProfileError(error.message);
        }
        const activeSession = data.session ?? null;
        setSession(activeSession);
        setIsAuthLoading(false);
        setIsAppInitializing(false);

        if (activeSession?.access_token) {
          setInitStatusMessage("Loading organization workspace...");
          void loadProfileForToken(activeSession.access_token);
        }
      })
      .catch((err) => {
        if (!mounted) return;
        setIsAuthLoading(false);
        setInitError(
          err instanceof Error ? err.message : "Failed to initialize authentication."
        );
      });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);
      setIsAuthLoading(false);
      setIsAppInitializing(false);
      setInitError(null);

      if (nextSession?.access_token) {
        // Avoid duplicate /api/v1/me call when INITIAL_SESSION fires alongside getSession()
        if (
          event === "INITIAL_SESSION" &&
          (inFlightProfileRef.current?.token === nextSession.access_token ||
            lastLoadedTokenRef.current === nextSession.access_token)
        ) {
          return;
        }
        void loadProfileForToken(nextSession.access_token);
      } else {
        lastLoadedTokenRef.current = null;
        inFlightProfileRef.current = null;
        setProfile(null);
        setProfileError(null);
        queryClient.clear();
      }
    });

    return () => {
      mounted = false;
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
    return loadProfileForToken(session.access_token, true);
  }, [loadProfileForToken, session?.access_token]);

  const bootstrapOrganization = useCallback(
    async (payload: BootstrapOrganizationPayload) => {
      if (!session?.access_token) {
        throw new Error("You must be signed in to create an organization.");
      }
      await apiClient.bootstrapOrganization(session.access_token, payload);
      await loadProfileForToken(session.access_token, true);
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
