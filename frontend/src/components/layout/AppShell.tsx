"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  CalendarClock,
  Check,
  FileSpreadsheet,
  FileText,
  Kanban,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  Palette,
  Plug,
  Settings,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { COLOR_MODES, useApp } from "@/lib/auth-context";
import { apiRequest } from "@/lib/api";
import { Badge, LoadingSpinner } from "@/components/ui/primitives";

const NAV_GROUPS = [
  {
    label: "OVERVIEW",
    items: [{ name: "Dashboard", href: "/dashboard", icon: LayoutDashboard }],
  },
  {
    label: "SALES MANAGEMENT",
    items: [
      { name: "Leads", href: "/leads", icon: Users },
      { name: "Customers", href: "/customers", icon: UserCheck },
      { name: "Sales Pipeline", href: "/pipeline", icon: Kanban },
      { name: "Campaigns", href: "/campaigns", icon: Target },
      { name: "Activities", href: "/activities", icon: CalendarClock },
    ],
  },
  {
    label: "AI INTELLIGENCE",
    items: [
      { name: "AI Sales Copilot", href: "/copilot", icon: Bot },
      { name: "Lead Intelligence", href: "/lead-intelligence", icon: Sparkles },
      { name: "Knowledge Assistant", href: "/knowledge", icon: BookOpen },
      { name: "Outreach Generator", href: "/outreach", icon: Mail },
    ],
  },
  {
    label: "INSIGHTS",
    items: [
      { name: "Analytics", href: "/analytics", icon: BarChart3 },
      { name: "Predictions", href: "/predictions", icon: TrendingUp },
      { name: "Reports", href: "/reports", icon: FileSpreadsheet },
    ],
  },
  {
    label: "ADMINISTRATION",
    items: [
      { name: "Team Management", href: "/team", icon: Briefcase },
      { name: "Business Profile", href: "/business-profile", icon: Building2 },
      { name: "Knowledge Base", href: "/documents", icon: FileText },
      { name: "Integrations", href: "/integrations", icon: Plug },
      { name: "Settings", href: "/settings", icon: Settings },
    ],
  },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const {
    user,
    loading,
    logout,
    theme,
    setTheme,
    colorMode,
    setColorMode,
    toggleTheme,
    toast,
  } = useApp();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [notifs, setNotifs] = useState<{ unread_count: number; items: any[] }>({
    unread_count: 0,
    items: [],
  });

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (user) {
      apiRequest<{ unread_count: number; items: any[] }>("/api/notifications")
        .then(setNotifs)
        .catch(() => {});
    }
  }, [user, pathname]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center theme-canvas">
        <LoadingSpinner label="Authenticating NexLead AI workspace..." />
      </div>
    );
  }
  if (!user) return null;

  const markAllRead = async () => {
    await apiRequest("/api/notifications/read-all", { method: "PUT" });
    setNotifs((prev) => ({
      unread_count: 0,
      items: prev.items.map((n) => ({ ...n, is_read: true })),
    }));
  };

  const activeColorMeta =
    COLOR_MODES.find((m) => m.id === colorMode) || COLOR_MODES[0];

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="px-5 py-5 flex items-center justify-between border-b border-slate-200/80 dark:border-slate-800/80">
        <Link href="/dashboard" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl theme-brand-badge flex items-center justify-center text-white font-bold">
            <Activity className="w-4 h-4" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight">NexLead AI</p>
            <p className="text-[10px] text-slate-500 dark:text-slate-400 font-medium">
              Sales Intelligence Platform
            </p>
          </div>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1 text-slate-400 hover:text-slate-200"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="px-3 mb-1.5 text-[10px] font-semibold tracking-widest text-slate-400 dark:text-slate-500">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active =
                  pathname === item.href ||
                  (item.href !== "/dashboard" &&
                    pathname.startsWith(item.href + "/"));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition-all ${
                      active
                        ? "theme-nav-active"
                        : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/50 hover:text-slate-900 dark:hover:text-slate-100"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span className="truncate">{item.name}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-3 border-t border-slate-200/80 dark:border-slate-800/80">
        <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-slate-100/80 dark:bg-slate-800/40">
          <div className="min-w-0">
            <p className="text-xs font-semibold truncate">{user.full_name}</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              {user.role === "admin" ? "Administrator" : "Sales Rep"}
            </p>
          </div>
          <button
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
            title="Sign out"
            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex theme-canvas">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col w-64 shrink-0 border-r theme-sidebar fixed inset-y-0 left-0 z-30 transition-colors">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-64 theme-sidebar border-r shadow-2xl">
            {sidebarContent}
          </div>
          <div
            className="flex-1 bg-black/50 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 glass-panel border-b border-t-0 border-x-0 px-4 lg:px-8 py-3.5">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div className="min-w-0">
                <h1 className="text-lg font-bold tracking-tight truncate">
                  {title}
                </h1>
                {subtitle && (
                  <p className="text-xs text-slate-500 dark:text-slate-400 truncate">
                    {subtitle}
                  </p>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {actions}

              {/* Color Mode Palette Switcher */}
              <div className="relative">
                <button
                  onClick={() => {
                    setPaletteOpen((p) => !p);
                    setNotifOpen(false);
                  }}
                  className="theme-icon-btn flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold cursor-pointer"
                  title="Switch Color Mode"
                  aria-label="Color Mode Picker"
                >
                  <Palette className="w-4 h-4 theme-accent-text" />
                  <span
                    className="w-2.5 h-2.5 rounded-full shrink-0"
                    style={{
                      backgroundImage: `linear-gradient(135deg, ${activeColorMeta.swatchFrom}, ${activeColorMeta.swatchTo})`,
                    }}
                  />
                </button>

                {paletteOpen && (
                  <div className="absolute right-0 mt-2 w-72 rounded-2xl theme-surface border shadow-2xl overflow-hidden z-50 p-3">
                    <div className="flex items-center justify-between px-1 pb-2 mb-2 border-b border-slate-200 dark:border-slate-800">
                      <span className="text-xs font-semibold">Color Modes</span>
                      <div className="inline-flex rounded-lg p-0.5 bg-slate-100 dark:bg-slate-800 text-[11px]">
                        <button
                          onClick={() => setTheme("light")}
                          className={`px-2 py-0.5 rounded-md font-medium flex items-center gap-1 transition ${
                            theme === "light"
                              ? "bg-white text-slate-900 shadow-sm"
                              : "text-slate-400 hover:text-slate-200"
                          }`}
                        >
                          <Sun className="w-3 h-3" /> Light
                        </button>
                        <button
                          onClick={() => setTheme("dark")}
                          className={`px-2 py-0.5 rounded-md font-medium flex items-center gap-1 transition ${
                            theme === "dark"
                              ? "bg-slate-950 text-white shadow-sm"
                              : "text-slate-500 hover:text-slate-900"
                          }`}
                        >
                          <Moon className="w-3 h-3" /> Dark
                        </button>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 gap-1 max-h-80 overflow-y-auto">
                      {COLOR_MODES.map((m) => {
                        const isSelected = m.id === colorMode;
                        const previewBg = theme === "dark" ? m.darkBg : m.lightBg;
                        return (
                          <button
                            key={m.id}
                            onClick={() => {
                              setColorMode(m.id);
                              setPaletteOpen(false);
                              toast(
                                `Switched to ${m.name} (${theme === "light" ? "Light" : "Dark"})`,
                                "info"
                              );
                            }}
                            className={`flex items-center justify-between gap-2.5 px-2.5 py-2 rounded-xl text-left transition ${
                              isSelected
                                ? "theme-nav-active"
                                : "hover:bg-slate-100 dark:hover:bg-slate-800/60"
                            }`}
                          >
                            <div className="flex items-center gap-2.5 min-w-0">
                              <span
                                className="w-6 h-6 rounded-lg border border-slate-300/60 dark:border-white/20 shrink-0 flex items-center justify-center"
                                style={{ backgroundColor: previewBg }}
                              >
                                <span
                                  className="w-3.5 h-3.5 rounded-full"
                                  style={{
                                    backgroundImage: `linear-gradient(135deg, ${m.swatchFrom}, ${m.swatchTo})`,
                                  }}
                                />
                              </span>
                              <div className="min-w-0">
                                <p className="text-xs font-semibold truncate">
                                  {m.name}
                                </p>
                                <p className="text-[10px] text-slate-500 dark:text-slate-400 truncate">
                                  {m.description}
                                </p>
                              </div>
                            </div>
                            {isSelected && <Check className="w-3.5 h-3.5 shrink-0" />}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {/* Quick Light / Dark Toggle */}
              <button
                onClick={toggleTheme}
                className="theme-icon-btn p-2 rounded-xl cursor-pointer"
                title="Quick toggle Light / Dark"
              >
                {theme === "dark" ? (
                  <Sun className="w-4 h-4" />
                ) : (
                  <Moon className="w-4 h-4" />
                )}
              </button>

              {/* Notifications */}
              <div className="relative">
                <button
                  onClick={() => {
                    setNotifOpen((o) => !o);
                    setPaletteOpen(false);
                  }}
                  className="theme-icon-btn relative p-2 rounded-xl cursor-pointer"
                  title="Notifications"
                >
                  <Bell className="w-4 h-4" />
                  {notifs.unread_count > 0 && (
                    <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                      {notifs.unread_count}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-2xl theme-surface border shadow-2xl overflow-hidden z-50">
                    <div className="px-4 py-3 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
                      <span className="text-xs font-semibold">
                        Notifications ({notifs.unread_count} unread)
                      </span>
                      {notifs.unread_count > 0 && (
                        <button
                          onClick={markAllRead}
                          className="text-xs theme-accent-text hover:underline"
                        >
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800/80">
                      {notifs.items.length === 0 ? (
                        <p className="p-4 text-xs text-slate-400 text-center">
                          No notifications yet.
                        </p>
                      ) : (
                        notifs.items.slice(0, 10).map((n) => (
                          <div
                            key={n.id}
                            className={`p-3 text-xs ${
                              n.is_read ? "opacity-60" : "bg-indigo-500/5"
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold">{n.title}</span>
                              <Badge tone="indigo">{n.category}</Badge>
                            </div>
                            <p className="mt-1 text-slate-500 dark:text-slate-400">
                              {n.message}
                            </p>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
