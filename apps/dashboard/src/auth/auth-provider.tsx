"use client";

import {
  BrowserCacheLocation,
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
} from "@azure/msal-browser";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

const clientId = process.env.NEXT_PUBLIC_ENTRA_CLIENT_ID?.trim() ?? "";
const authority = process.env.NEXT_PUBLIC_ENTRA_AUTHORITY?.trim() ?? "";
const apiScope = process.env.NEXT_PUBLIC_ENTRA_API_SCOPE?.trim() ?? "";
const authConfigured = Boolean(clientId && authority && apiScope);
const localDevelopment = process.env.NODE_ENV === "development";

type AuthContextValue = {
  ready: boolean;
  signedIn: boolean;
  username: string;
  error: string;
  apiFetch: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
  signIn: () => Promise<void>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function AuthMessage({ title, description, action }: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return <main className="auth-screen"><section className="auth-card">
    <p className="eyebrow">eXPERT WORKSPACE</p><h1>{title}</h1><p>{description}</p>{action}
  </section></main>;
}

export function AuthProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [instance, setInstance] = useState<PublicClientApplication | null>(null);
  const [account, setAccount] = useState<AccountInfo | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!authConfigured) {
      setReady(true);
      return;
    }

    let active = true;
    const application = new PublicClientApplication({
      auth: {
        clientId,
        authority,
        redirectUri: window.location.origin,
        postLogoutRedirectUri: window.location.origin,
      },
      cache: { cacheLocation: BrowserCacheLocation.SessionStorage },
    });

    void application.initialize()
      .then(() => application.handleRedirectPromise())
      .then((response) => {
        if (!active) return;
        const accounts = application.getAllAccounts();
        const nextAccount = response?.account
          ?? application.getActiveAccount()
          ?? (accounts.length === 1 ? accounts[0] : null);
        if (nextAccount) application.setActiveAccount(nextAccount);
        setInstance(application);
        setAccount(nextAccount);
        setReady(true);
      })
      .catch(() => {
        if (!active) return;
        setError("Sign-in could not be initialized. Check the dashboard’s Entra settings and try again.");
        setReady(true);
      });

    return () => { active = false; };
  }, []);

  const signIn = useCallback(async () => {
    if (!instance) return;
    setError("");
    try {
      await instance.loginRedirect({ scopes: [apiScope], prompt: "select_account" });
    } catch {
      setError("Sign-in could not be started. Please try again.");
    }
  }, [instance]);

  const signOut = useCallback(async () => {
    if (!instance || !account) return;
    try {
      await instance.logoutRedirect({ account, postLogoutRedirectUri: window.location.origin });
    } catch {
      setError("Sign-out could not be started. Please try again.");
    }
  }, [instance, account]);

  const apiFetch = useCallback(async (input: RequestInfo | URL, init?: RequestInit) => {
    if (!authConfigured) {
      if (localDevelopment) return fetch(input, init);
      throw new Error("Dashboard sign-in is not configured.");
    }
    if (!instance || !account) throw new Error("Sign in to use the workspace.");

    let accessToken: string;
    try {
      const response = await instance.acquireTokenSilent({ account, scopes: [apiScope] });
      accessToken = response.accessToken;
    } catch (tokenError) {
      if (tokenError instanceof InteractionRequiredAuthError) {
        await instance.acquireTokenRedirect({ account, scopes: [apiScope] });
      }
      throw new Error("Your sign-in needs to be refreshed. Please sign in again.");
    }

    const headers = new Headers(init?.headers);
    headers.set("Authorization", `Bearer ${accessToken}`);
    return fetch(input, { ...init, headers });
  }, [instance, account]);

  const value = useMemo<AuthContextValue>(() => ({
    ready,
    signedIn: Boolean(account),
    username: account?.username ?? "",
    error,
    apiFetch,
    signIn,
    signOut,
  }), [ready, account, error, apiFetch, signIn, signOut]);

  if (!ready) {
    return <AuthMessage title="Opening your workspace" description="Checking your sign-in securely…" />;
  }
  if (!authConfigured && !localDevelopment) {
    return <AuthMessage
      title="Sign-in is not configured"
      description="Set the dashboard Entra client ID, authority, and API scope, then rebuild the dashboard."
    />;
  }
  if (authConfigured && !account) {
    return <AuthContext.Provider value={value}>
      <AuthMessage
        title="Sign in to eXpert"
        description="Use your organization account to manage assistants and approved sources."
        action={<>{instance && <button className="primary" type="button" onClick={() => void signIn()}>Sign in</button>}
          {!instance && error && <button className="secondary" type="button" onClick={() => window.location.reload()}>Reload dashboard</button>}
          {error && <p className="form-error" role="alert">{error}</p>}</>}
      />
    </AuthContext.Provider>;
  }

  return <AuthContext.Provider value={value}>
    {authConfigured && account && <div className="auth-bar">
      <span>Signed in as <strong>{account.name || account.username}</strong></span>
      <button type="button" onClick={() => void signOut()}>Sign out</button>
    </div>}
    {!authConfigured && localDevelopment && <div className="dev-auth-note">Local development sign-in is active.</div>}
    {children}
  </AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
