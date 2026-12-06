"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bot,
  ExternalLink,
  Filter,
  MessageSquarePlus,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { apiFetch, streamAskAssistant } from "@/lib/api";
import type { Citation } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select } from "@/components/ui/card";
import { formatDate, pct } from "@/lib/utils";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  follow_up_questions?: string[];
  confidence?: number;
  groundedness_score?: number;
  latency_ms?: number;
  insufficient_evidence?: boolean;
}

const SUGGESTED_PROMPTS = [
  "How did Project Atlas solve PostgreSQL connection pool exhaustion and 504 timeouts?",
  "Why did Project Atlas switch from RabbitMQ to Kafka?",
  "What are our current audit log retention and billing reconciliation requirements?",
  "How did Project Helios mitigate the Redis cache stampede?",
];

export default function AssistantPage() {
  const [sessions, setSessions] = useState<Array<{ id: string; title: string }>>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);
  const [query, setQuery] = useState("");
  const [streaming, setStreaming] = useState(false);

  // Filters
  const [showFilters, setShowFilters] = useState(false);
  const [project, setProject] = useState("");
  const [team, setTeam] = useState("");
  const [person, setPerson] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [dateFrom, setDateFrom] = useState("");

  const loadSessions = async () => {
    try {
      const res = await apiFetch<{ items: Array<{ id: string; title: string }> }>(
        "/search/sessions"
      );
      setSessions(res.items);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const loadSession = async (sid: string) => {
    try {
      const res = await apiFetch<{ messages: ChatTurn[] }>(
        `/search/sessions/${sid}`
      );
      setSessionId(sid);
      setMessages(res.messages);
      const lastWithCites = [...res.messages]
        .reverse()
        .find((m) => m.citations && m.citations.length > 0);
      setActiveCitations(lastWithCites?.citations || []);
    } catch {
      // ignore
    }
  };

  const startNewChat = () => {
    setSessionId(null);
    setMessages([]);
    setActiveCitations([]);
  };

  const askQuestion = async (textOverride?: string) => {
    const qText = (textOverride ?? query).trim();
    if (!qText || streaming) return;
    setQuery("");
    setStreaming(true);

    const userTurn: ChatTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      content: qText,
    };
    const assistantId = `a-${Date.now()}`;
    const assistantTurn: ChatTurn = {
      id: assistantId,
      role: "assistant",
      content: "",
      citations: [],
      follow_up_questions: [],
    };
    setMessages((prev) => [...prev, userTurn, assistantTurn]);

    const filters: Record<string, string> = {};
    if (project) filters.project = project;
    if (team) filters.team = team;
    if (person) filters.person = person;
    if (sourceType) filters.source_type = sourceType;
    if (dateFrom) filters.date_from = dateFrom;

    await streamAskAssistant(
      { query: qText, session_id: sessionId, filters },
      {
        onMeta: (meta) => {
          setSessionId(meta.session_id);
          setActiveCitations(meta.citations || []);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    citations: meta.citations || [],
                    follow_up_questions: meta.follow_up_questions || [],
                    confidence: meta.confidence,
                    groundedness_score: meta.groundedness_score,
                    latency_ms: meta.latency_ms,
                    insufficient_evidence: meta.insufficient_evidence,
                  }
                : m
            )
          );
        },
        onToken: (tok) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: m.content + tok } : m
            )
          );
        },
        onDone: () => {
          setStreaming(false);
          loadSessions();
        },
        onError: (err) => {
          setStreaming(false);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: `Error: ${err.message}` }
                : m
            )
          );
        },
      }
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bot className="h-6 w-6 text-violet-400" /> AI Memory Assistant
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Hybrid semantic + keyword retrieval across projects with verifiable citations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowFilters((v) => !v)}
          >
            <Filter className="h-4 w-4" /> Filters
          </Button>
          <Button variant="secondary" size="sm" onClick={startNewChat}>
            <MessageSquarePlus className="h-4 w-4" /> New Thread
          </Button>
        </div>
      </div>

      {showFilters && (
        <Card className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <Input
            placeholder="Project (e.g. Project Atlas)"
            value={project}
            onChange={(e) => setProject(e.target.value)}
          />
          <Input
            placeholder="Team (e.g. Core Data)"
            value={team}
            onChange={(e) => setTeam(e.target.value)}
          />
          <Input
            placeholder="Author / Person"
            value={person}
            onChange={(e) => setPerson(e.target.value)}
          />
          <Select
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value)}
          >
            <option value="">All Document Types</option>
            <option value="markdown">Markdown</option>
            <option value="transcript">Transcript</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
            <option value="csv">CSV</option>
            <option value="direct_text">Direct Text</option>
          </Select>
          <Input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            title="From date"
          />
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Session History */}
        <Card className="lg:col-span-3 p-3.5 space-y-2.5 max-h-[680px] overflow-y-auto">
          <div className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] px-1">
            Memory Threads
          </div>
          {sessions.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)] px-1">
              Ask a question to start a persistent memory thread.
            </p>
          ) : (
            sessions.map((s) => (
              <button
                key={s.id}
                onClick={() => loadSession(s.id)}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs transition-colors cursor-pointer line-clamp-2 ${
                  sessionId === s.id
                    ? "bg-violet-600/20 text-violet-300 border border-violet-500/30"
                    : "hover:bg-slate-500/10 text-[var(--text-secondary)]"
                }`}
              >
                {s.title}
              </button>
            ))
          )}
        </Card>

        {/* Chat Stream */}
        <Card className="lg:col-span-5 flex flex-col h-[680px] p-0 overflow-hidden">
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="space-y-4 py-6">
                <div className="text-center space-y-1.5">
                  <Sparkles className="h-7 w-7 text-violet-400 mx-auto" />
                  <h3 className="text-sm font-semibold">
                    Query Organizational Memory
                  </h3>
                  <p className="text-xs text-[var(--text-muted)] max-w-sm mx-auto">
                    Ask across decisions, postmortems, transcripts, and policies. Every claim is grounded in source citations.
                  </p>
                </div>
                <div className="space-y-2">
                  {SUGGESTED_PROMPTS.map((p) => (
                    <button
                      key={p}
                      onClick={() => askQuestion(p)}
                      className="w-full text-left p-3 rounded-lg echo-surface hover:border-violet-500/40 text-xs transition-colors cursor-pointer"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col gap-2 ${
                    m.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                  <div
                    className={`max-w-[92%] rounded-xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                      m.role === "user"
                        ? "bg-gradient-to-r from-violet-600 to-blue-600 text-white"
                        : m.insufficient_evidence
                        ? "bg-amber-500/10 border border-amber-500/30 text-[var(--text-primary)]"
                        : "echo-surface text-[var(--text-primary)]"
                    }`}
                  >
                    {m.insufficient_evidence && (
                      <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-400 mb-1">
                        <ShieldAlert className="h-4 w-4" /> Insufficient Verified Evidence
                      </div>
                    )}
                    {m.content || (streaming ? "Searching organizational memory..." : "")}
                    {m.role === "assistant" && !m.insufficient_evidence && m.groundedness_score !== undefined && (
                      <div className="mt-2 pt-1.5 border-t border-[var(--border-subtle)] flex flex-wrap items-center gap-2 text-[10px] text-[var(--text-muted)] font-mono">
                        <span className="text-emerald-400">Groundedness: {Math.round((m.groundedness_score || 0) * 100)}%</span>
                        {m.confidence !== undefined && <span>• Confidence: {Math.round(m.confidence * 100)}%</span>}
                        {m.latency_ms !== undefined && <span>• {m.latency_ms}ms</span>}
                      </div>
                    )}
                  </div>

                  {m.role === "assistant" &&
                    m.follow_up_questions &&
                    m.follow_up_questions.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {m.follow_up_questions.map((fq) => (
                          <button
                            key={fq}
                            onClick={() => askQuestion(fq)}
                            className="text-[11px] px-2.5 py-1 rounded-full border border-violet-500/30 bg-violet-500/10 text-violet-300 hover:bg-violet-500/20 cursor-pointer"
                          >
                            {fq}
                          </button>
                        ))}
                      </div>
                    )}
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              askQuestion();
            }}
            className="p-3 border-t border-[var(--border-subtle)] flex items-center gap-2 bg-[var(--bg-surface)]"
          >
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a question or contextual follow-up..."
              disabled={streaming}
            />
            <Button type="submit" size="icon" disabled={streaming || !query.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </Card>

        {/* Evidence & Citations Panel */}
        <Card className="lg:col-span-4 p-4 space-y-3 max-h-[680px] overflow-y-auto">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Supporting Evidence &amp; Citations</h2>
            <Badge variant="blue">{activeCitations.length} sources</Badge>
          </div>
          {activeCitations.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)]">
              Verified source excerpts, document sections, and page references will appear here when you query the assistant.
            </p>
          ) : (
            <div className="space-y-3">
              {activeCitations.map((c, i) => (
                <div
                  key={`${c.document_id}-${i}`}
                  className="echo-surface rounded-lg p-3 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono font-bold text-violet-400">
                      [{c.index ?? i + 1}]
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="blue">{c.project}</Badge>
                      {c.score !== undefined && (
                        <span className="text-[11px] font-mono text-emerald-400">
                          {pct(c.score)}
                        </span>
                      )}
                    </div>
                  </div>
                  <Link
                    href={`/vault?doc=${c.document_id}`}
                    className="text-xs font-semibold hover:text-sky-400 flex items-center gap-1"
                  >
                    {c.document_title}
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </Link>
                  <div className="text-[11px] text-[var(--text-muted)]">
                    p.{c.page_number} • {c.section_title} • {c.team} •{" "}
                    {formatDate(c.document_date || c.date)}
                  </div>
                  <blockquote className="text-xs text-[var(--text-secondary)] border-l-2 border-violet-500/50 pl-2.5 italic">
                    &ldquo;{c.quote}&rdquo;
                  </blockquote>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
