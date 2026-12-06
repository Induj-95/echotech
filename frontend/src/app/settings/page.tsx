"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Database, Settings as SettingsIcon, Shield, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { User } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select } from "@/components/ui/card";

export default function SettingsPage() {
  const { user: currentUser } = useAuth();
  const [settings, setSettings] = useState<any>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [savedMsg, setSavedMsg] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const s = await apiFetch("/settings");
      setSettings(s);
      if (currentUser?.role === "admin") {
        const u = await apiFetch<{ items: User[] }>("/auth/users");
        setUsers(u.items);
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, [currentUser]);

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg("");
    setError("");
    try {
      const updated = await apiFetch("/settings", {
        method: "PUT",
        body: JSON.stringify({
          org_name: settings.org_name,
          ai_provider: settings.ai_provider,
          embedding_provider: settings.embedding_provider,
          extraction_model: settings.extraction_model,
          reasoning_model: settings.reasoning_model,
          quality_mode: settings.quality_mode,
          retrieval_top_k: Number(settings.retrieval_top_k),
          context_max_tokens: Number(settings.context_max_tokens),
          enable_llm_cache: settings.enable_llm_cache,
          enable_embedding_cache: settings.enable_embedding_cache,
        }),
      });
      setSettings(updated);
      setSavedMsg("Organization and AI settings saved.");
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleUserRole = async (u: User) => {
    const nextRole = u.role === "admin" ? "member" : "admin";
    await apiFetch(`/auth/users/${u.id}`, {
      method: "PATCH",
      body: JSON.stringify({ role: nextRole }),
    });
    await load();
  };

  if (!settings) {
    return <div className="text-sm text-[var(--text-muted)]">Loading settings...</div>;
  }

  const isAdmin = currentUser?.role === "admin";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <SettingsIcon className="h-6 w-6 text-violet-400" /> System &amp; AI Configuration
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Manage AI provider routing, token optimization budgets, storage backends, and RBAC user permissions.
        </p>
      </div>

      {savedMsg && (
        <Card className="p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4" /> {savedMsg}
        </Card>
      )}
      {error && (
        <Card className="p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-300">
          {error}
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 p-5 space-y-4">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-sky-400" /> Model &amp; Token Optimization Settings
          </h2>
          <form onSubmit={saveSettings} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">Organization Name</label>
                <Input
                  value={settings.org_name}
                  disabled={!isAdmin}
                  onChange={(e) => setSettings({ ...settings, org_name: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">Quality / Cost Mode</label>
                <Select
                  className="w-full"
                  disabled={!isAdmin}
                  value={settings.quality_mode}
                  onChange={(e) => setSettings({ ...settings, quality_mode: e.target.value })}
                >
                  <option value="economy">Economy (Small models everywhere)</option>
                  <option value="balanced">Balanced (Small extract, Strong reason)</option>
                  <option value="high_accuracy">High Accuracy (Max context &amp; reasoning)</option>
                </Select>
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">LLM Provider Routing</label>
                <Select
                  className="w-full"
                  disabled={!isAdmin}
                  value={settings.ai_provider}
                  onChange={(e) => setSettings({ ...settings, ai_provider: e.target.value })}
                >
                  <option value="auto">Auto (Configured Cloud Key → Local Grounded)</option>
                  <option value="openai">OpenAI</option>
                  <option value="anthropic">Anthropic Claude</option>
                  <option value="gemini">Google Gemini</option>
                  <option value="ollama">Ollama (Local)</option>
                  <option value="local">Local Deterministic Grounded NLP</option>
                </Select>
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">Retrieval Top-K</label>
                <Input
                  type="number"
                  min={1}
                  max={25}
                  disabled={!isAdmin}
                  value={settings.retrieval_top_k}
                  onChange={(e) => setSettings({ ...settings, retrieval_top_k: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">Extraction Model</label>
                <Input
                  disabled={!isAdmin}
                  value={settings.extraction_model}
                  onChange={(e) => setSettings({ ...settings, extraction_model: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">Reasoning Model</label>
                <Input
                  disabled={!isAdmin}
                  value={settings.reasoning_model}
                  onChange={(e) => setSettings({ ...settings, reasoning_model: e.target.value })}
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-5 pt-1 text-xs">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  disabled={!isAdmin}
                  checked={settings.enable_llm_cache}
                  onChange={(e) =>
                    setSettings({ ...settings, enable_llm_cache: e.target.checked })
                  }
                />
                Enable LLM Response Cache
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  disabled={!isAdmin}
                  checked={settings.enable_embedding_cache}
                  onChange={(e) =>
                    setSettings({ ...settings, enable_embedding_cache: e.target.checked })
                  }
                />
                Enable Embedding Deduplication Cache
              </label>
            </div>

            {isAdmin ? (
              <Button type="submit">Save Configuration</Button>
            ) : (
              <p className="text-xs text-amber-400">
                Administrator role required to modify organization-wide AI settings.
              </p>
            )}
          </form>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Database className="h-4 w-4 text-emerald-400" /> Runtime Infrastructure
          </h2>
          <div className="space-y-2.5 text-xs">
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Active LLM Engine</span>
              <Badge variant="default">{settings.resolved_llm_provider}</Badge>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Active Embeddings</span>
              <Badge variant="blue">{settings.resolved_embedding_provider}</Badge>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Database Engine</span>
              <Badge variant="muted">{settings.database_engine}</Badge>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Object Storage</span>
              <Badge variant="muted">{settings.storage_backend}</Badge>
            </div>
            <div className="echo-surface rounded-lg p-3 space-y-1.5">
              <div className="text-[var(--text-muted)] font-medium">
                Server Environment Credentials
              </div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(settings.credentials_configured || {}).map(([k, v]) => (
                  <Badge key={k} variant={v ? "success" : "muted"}>
                    {k}: {v ? "configured" : "env not set"}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* RBAC Users Management */}
      {isAdmin && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Users className="h-4 w-4 text-violet-400" /> Users, Roles &amp; Project Access Control
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[var(--text-muted)] border-b border-[var(--border-subtle)]">
                <tr>
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Allowed Teams</th>
                  <th className="py-2 pr-4">Allowed Projects</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-3 pr-4">
                      <div className="font-semibold">{u.full_name}</div>
                      <div className="text-[var(--text-muted)]">{u.email}</div>
                    </td>
                    <td className="py-3 pr-4">
                      <Badge variant={u.role === "admin" ? "default" : "blue"}>
                        <Shield className="h-3 w-3" /> {u.role}
                      </Badge>
                    </td>
                    <td className="py-3 pr-4">{(u.teams || []).join(", ")}</td>
                    <td className="py-3 pr-4">{(u.projects || []).join(", ")}</td>
                    <td className="py-3">
                      {u.id !== currentUser?.id && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => toggleUserRole(u)}
                        >
                          Toggle Role
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
