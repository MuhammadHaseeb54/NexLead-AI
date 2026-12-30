"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { apiRequest, getStoredToken, setStoredToken } from "./api";

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  role: "admin" | "sales_rep";
  is_active: boolean;
  job_title?: string | null;
  phone?: string | null;
  created_at: string;
}

export type ColorModeId =
  | "indigo"
  | "emerald"
  | "violet"
  | "ocean"
  | "sunset"
  | "rose"
  | "nord";

export interface ColorModeOption {
  id: ColorModeId;
  name: string;
  description: string;
  lightBg: string;
  darkBg: string;
  swatchFrom: string;
  swatchTo: string;
}

export const COLOR_MODES: ColorModeOption[] = [
  {
    id: "indigo",
    name: "Indigo Pulse",
    description: "Crisp indigo-blue SaaS accent palette",
    lightBg: "#f5f6fe",
    darkBg: "#090b10",
    swatchFrom: "#4f46e5",
    swatchTo: "#2563eb",
  },
  {
    id: "emerald",
    name: "Emerald Mint",
    description: "Fresh emerald & teal revenue palette",
    lightBg: "#effbf5",
    darkBg: "#06100d",
    swatchFrom: "#059669",
    swatchTo: "#0d9488",
  },
  {
    id: "violet",
    name: "Cyber Violet",
    description: "Vibrant lavender, violet & fuchsia palette",
    lightBg: "#f7f3ff",
    darkBg: "#0b0714",
    swatchFrom: "#7c3aed",
    swatchTo: "#c026d3",
  },
  {
    id: "ocean",
    name: "Ocean Cyan",
    description: "Airy cyan & sky-blue intelligence palette",
    lightBg: "#eef9fe",
    darkBg: "#06101c",
    swatchFrom: "#0891b2",
    swatchTo: "#0284c7",
  },
  {
    id: "sunset",
    name: "Sunset Amber",
    description: "Warm sunlit amber & coral-orange palette",
    lightBg: "#fff8ee",
    darkBg: "#120d08",
    swatchFrom: "#d97706",
    swatchTo: "#ea580c",
  },
  {
    id: "rose",
    name: "Crimson Rose",
    description: "Bold blush rose & magenta palette",
    lightBg: "#fff2f5",
    darkBg: "#14080e",
    swatchFrom: "#e11d48",
    swatchTo: "#db2777",
  },
  {
    id: "nord",
    name: "Nordic Frost",
    description: "Cool glacier sky & cobalt palette",
    lightBg: "#eff5fb",
    darkBg: "#0b111a",
    swatchFrom: "#0284c7",
    swatchTo: "#4f46e5",
  },
];

interface ToastItem {
  id: number;
  type: "success" | "error" | "info";
  message: string;
}

interface AppContextType {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    job_title?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  theme: "dark" | "light";
  setTheme: (next: "dark" | "light") => void;
  colorMode: ColorModeId;
  setColorMode: (mode: ColorModeId) => void;
  toggleTheme: () => void;
  toast: (message: string, type?: "success" | "error" | "info") => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

function applyThemeToDocument(theme: "light" | "dark", palette: ColorModeId) {
  document.documentElement.setAttribute("data-theme", theme);
  document.documentElement.setAttribute("data-palette", palette);
  document.documentElement.setAttribute("data-color-mode", `${theme}-${palette}`);
  document.documentElement.classList.toggle("dark", theme === "dark");
}

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  // Default to colorful Light Mode as requested
  const [theme, setThemeState] = useState<"light" | "dark">("light");
  const [colorMode, setColorModeState] = useState<ColorModeId>("indigo");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const toast = useCallback(
    (message: string, type: "success" | "error" | "info" = "info") => {
      const id = Date.now() + Math.random();
      setToasts((prev) => [...prev, { id, type, message }]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4000);
    },
    []
  );

  useEffect(() => {
    const savedTheme = localStorage.getItem("nexlead_surface_theme");
    const savedPalette = localStorage.getItem("nexlead_color_palette") as ColorModeId | null;

    const initialTheme: "light" | "dark" =
      savedTheme === "dark" || savedTheme === "light" ? savedTheme : "light";
    const initialPalette: ColorModeId =
      savedPalette && COLOR_MODES.some((m) => m.id === savedPalette)
        ? savedPalette
        : "indigo";

    setThemeState(initialTheme);
    setColorModeState(initialPalette);
    applyThemeToDocument(initialTheme, initialPalette);
  }, []);

  const setTheme = useCallback(
    (next: "light" | "dark") => {
      setThemeState(next);
      localStorage.setItem("nexlead_surface_theme", next);
      applyThemeToDocument(next, colorMode);
    },
    [colorMode]
  );

  const setColorMode = useCallback(
    (mode: ColorModeId) => {
      setColorModeState(mode);
      localStorage.setItem("nexlead_color_palette", mode);
      applyThemeToDocument(theme, mode);
    },
    [theme]
  );

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      localStorage.setItem("nexlead_surface_theme", next);
      applyThemeToDocument(next, colorMode);
      return next;
    });
  }, [colorMode]);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiRequest<AuthUser>("/api/auth/me");
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: AuthUser }>(
      "/api/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }
    );
    setStoredToken(res.access_token);
    setUser(res.user);
  };

  const register = async (payload: {
    full_name: string;
    email: string;
    password: string;
    job_title?: string;
  }) => {
    const res = await apiRequest<{ access_token: string; user: AuthUser }>(
      "/api/auth/register",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
    setStoredToken(res.access_token);
    setUser(res.user);
  };

  const logout = async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } catch {
      // Ignore network errors on logout
    }
    setStoredToken(null);
    setUser(null);
  };

  return (
    <AppContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        refreshUser,
        theme,
        setTheme,
        colorMode,
        setColorMode,
        toggleTheme,
        toast,
      }}
    >
      {children}
      <div className="fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`px-4 py-3 rounded-xl text-sm font-medium shadow-xl border backdrop-blur-md transition-all ${
              t.type === "success"
                ? "bg-emerald-950/90 border-emerald-500/40 text-emerald-100"
                : t.type === "error"
                ? "bg-rose-950/90 border-rose-500/40 text-rose-100"
                : "bg-slate-900/90 border-indigo-500/40 text-slate-100"
            }`}
          >
            {t.message}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProviders");
  return ctx;
}
