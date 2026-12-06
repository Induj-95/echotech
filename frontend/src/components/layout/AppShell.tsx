"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  Bot,
  FolderLock,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  Settings,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/components/layout/ThemeProvider";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/assistant", label: "AI Memory Assistant", icon: Bot },
  { href: "/vault", label: "Knowledge Vault", icon: FolderLock },
  { href: "/discoveries", label: "Forgotten Knowledge", icon: Sparkles, highlight: true },
  { href: "/notifications", label: "Alerts & Escalations", icon: Bell },
  { href: "/graph", label: "Knowledge Graph", icon: Network },
  { href: "/decisions", label: "Decision Intelligence", icon: GitBranch },
  { href: "/conflicts", label: "Conflict Monitor", icon: AlertTriangle },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user && pathname !== "/login") {
      router.replace("/login");
    }
  }, [loading, user, pathname, router]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg-app)]">
        <div className="flex flex-col items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-violet-600 to-sky-500 animate-pulse" />
          <p className="text-sm text-[var(--text-muted)]">Initializing Project Echo memory engine...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)]">
        <div className="h-16 px-5 flex items-center gap-3 border-b border-[var(--border-subtle)]">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-violet-600 to-sky-500 flex items-center justify-center shadow-lg shadow-violet-600/20">
            <Sparkles className="h-4 w-4 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight">PROJECT ECHO</div>
            <div className="text-[11px] text-[var(--text-muted)]">TRIVORA 2026 Memory</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors",
                  active
                    ? "bg-gradient-to-r from-violet-600/20 to-sky-500/10 text-violet-400 border border-violet-500/30"
                    : "text-[var(--text-secondary)] hover:bg-slate-500/10 hover:text-[var(--text-primary)]"
                )}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  {item.label}
                </span>
                {item.highlight && (
                  <span className="h-2 w-2 rounded-full bg-violet-500 shadow-[0_0_8px_#8b5cf6]" />
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[var(--border-subtle)] space-y-3">
          <div className="echo-surface rounded-lg p-3 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold truncate">{user.full_name}</span>
              <Badge variant={user.role === "admin" ? "default" : "blue"}>
                {user.role}
              </Badge>
            </div>
            <p className="text-[11px] text-[var(--text-muted)] truncate">{user.email}</p>
            <div className="flex flex-wrap gap-1 pt-1">
              {(user.projects || []).slice(0, 3).map((p) => (
                <span
                  key={p}
                  className="text-[10px] px-1.5 py-0.5 rounded bg-slate-500/10 text-[var(--text-muted)]"
                >
                  {p}
                </span>
              ))}
            </div>
          </div>
          <button
            onClick={() => {
              logout();
              router.replace("/login");
            }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-[var(--text-secondary)] hover:bg-rose-500/10 hover:text-rose-400 transition-colors cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-72 max-w-full bg-[var(--bg-surface)] border-r border-[var(--border-subtle)] flex flex-col z-10">
            <div className="h-16 px-4 flex items-center justify-between border-b border-[var(--border-subtle)]">
              <span className="font-semibold text-sm">PROJECT ECHO</span>
              <button onClick={() => setMobileOpen(false)} className="p-1">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1">
              {NAV_ITEMS.map((item) => {
                const active = pathname === item.href;
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={cn(
                      "flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium",
                      active
                        ? "bg-violet-600/20 text-violet-400"
                        : "text-[var(--text-secondary)]"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 sm:px-6 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/80 backdrop-blur flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-500/10"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-[var(--text-muted)]">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              <span>Organizational Memory Active</span>
              <span className="opacity-40">|</span>
              <span>TRIVORA 2026</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              href="/assistant"
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-violet-500/15 text-violet-400 border border-violet-500/30 hover:bg-violet-500/25 transition-colors"
            >
              <Bot className="h-3.5 w-3.5" />
              Ask Memory
            </Link>
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-[var(--border-subtle)] hover:bg-slate-500/10 transition-colors cursor-pointer"
              aria-label="Toggle color theme"
              title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-slate-700" />
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
