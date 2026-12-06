"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, Mail, ShieldCheck, Sparkles, UserPlus } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, Input } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function LoginPage() {
  const router = useRouter();
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({ email, full_name: fullName, password });
      }
      router.replace("/");
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setBusy(false);
    }
  };

  const quickDemoLogin = async (demoEmail: string, demoPass: string) => {
    setError("");
    setBusy(true);
    try {
      await login(demoEmail, demoPass);
      router.replace("/");
    } catch (err: any) {
      setError(err.message || "Demo login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg-app)] relative overflow-hidden">
      <div className="absolute -top-40 -left-40 h-96 w-96 rounded-full bg-violet-600/15 blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -right-40 h-96 w-96 rounded-full bg-sky-500/15 blur-3xl pointer-events-none" />

      <div className="w-full max-w-md space-y-6 relative z-10">
        <div className="text-center space-y-2">
          <div className="mx-auto h-12 w-12 rounded-2xl bg-gradient-to-br from-violet-600 to-sky-500 flex items-center justify-center shadow-xl shadow-violet-600/25">
            <Sparkles className="h-6 w-6 text-white" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">PROJECT ECHO</h1>
          <p className="text-sm text-[var(--text-muted)]">
            TRIVORA 2026 Organizational Memory &amp; Intelligence Platform
          </p>
          <div className="flex flex-wrap items-center justify-center gap-1.5 pt-1">
            <Badge variant="default">Forgotten Knowledge Discovery</Badge>
            <Badge variant="blue">Auto Call &amp; Manager Escalation</Badge>
            <Badge variant="success">Verified Citations</Badge>
          </div>
        </div>

        <Card className="p-6 space-y-5">
          <div className="grid grid-cols-2 gap-2 p-1 rounded-lg bg-[var(--bg-elevated)]">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer ${
                mode === "login"
                  ? "bg-violet-600 text-white"
                  : "text-[var(--text-secondary)]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer ${
                mode === "register"
                  ? "bg-violet-600 text-white"
                  : "text-[var(--text-secondary)]"
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Full Name
                </label>
                <Input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Elena Rostova"
                  required
                />
              </div>
            )}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)] flex items-center gap-1.5">
                <Mail className="h-3.5 w-3.5" /> Work Email
              </label>
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@trivora.io"
                required
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)] flex items-center gap-1.5">
                <Lock className="h-3.5 w-3.5" /> Password
              </label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                required
              />
            </div>

            {error && (
              <div className="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">
                {error}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={busy}>
              {mode === "login" ? (
                <>
                  <ShieldCheck className="h-4 w-4" />
                  {busy ? "Signing in..." : "Sign In to Project Echo"}
                </>
              ) : (
                <>
                  <UserPlus className="h-4 w-4" />
                  {busy ? "Creating account..." : "Register Account"}
                </>
              )}
            </Button>
          </form>

          <div className="pt-4 border-t border-[var(--border-subtle)] space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[var(--text-muted)]">
                TRIVORA 2026 Demonstration Accounts
              </span>
              <Badge variant="muted">DEMO</Badge>
            </div>
            <div className="grid grid-cols-1 gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => quickDemoLogin("krishna@godmail.1", "EchoAdmin2026!")}
                className="flex items-center justify-between px-3 py-2 rounded-lg border border-[var(--border-subtle)] hover:border-violet-500/50 hover:bg-violet-500/5 text-left transition-colors cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold">krishna — Admin</div>
                  <div className="text-[11px] text-[var(--text-muted)]">krishna@godmail.1 • All teams &amp; projects</div>
                </div>
                <Badge variant="default">Admin</Badge>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => quickDemoLogin("induj@gmail.com", "EchoUser2026!")}
                className="flex items-center justify-between px-3 py-2 rounded-lg border border-[var(--border-subtle)] hover:border-emerald-500/50 hover:bg-emerald-500/5 text-left transition-colors cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold">induj — Cloud Computing</div>
                  <div className="text-[11px] text-[var(--text-muted)]">induj@gmail.com • Cloud Computing, Atlas, Orion</div>
                </div>
                <Badge variant="blue">Member</Badge>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => quickDemoLogin("maya.lin@trivora.io", "EchoUser2026!")}
                className="flex items-center justify-between px-3 py-2 rounded-lg border border-[var(--border-subtle)] hover:border-sky-500/50 hover:bg-sky-500/5 text-left transition-colors cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold">Maya Lin — Core Data &amp; Payments</div>
                  <div className="text-[11px] text-[var(--text-muted)]">Atlas, Helios, Orion (Titan restricted)</div>
                </div>
                <Badge variant="blue">Member</Badge>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => quickDemoLogin("raj.patel@trivora.io", "EchoUser2026!")}
                className="flex items-center justify-between px-3 py-2 rounded-lg border border-[var(--border-subtle)] hover:border-sky-500/50 hover:bg-sky-500/5 text-left transition-colors cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold">Raj Patel — Platform Infra</div>
                  <div className="text-[11px] text-[var(--text-muted)]">Orion &amp; Platform Standards</div>
                </div>
                <Badge variant="blue">Member</Badge>
              </button>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
