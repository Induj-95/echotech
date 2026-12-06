"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  FilePlus2,
  FolderLock,
  History,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DocumentItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select, Textarea } from "@/components/ui/card";
import { formatDate } from "@/lib/utils";

function VaultContent() {
  const searchParams = useSearchParams();
  const initialDocId = searchParams.get("doc");

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(initialDocId);
  const [detail, setDetail] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [projectFilter, setProjectFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [showIngest, setShowIngest] = useState(false);
  const [ingestMode, setIngestMode] = useState<"file" | "text" | "url">("file");
  const [liveUrl, setLiveUrl] = useState("");

  // Upload / Ingest state
  const [files, setFiles] = useState<FileList | null>(null);
  const [title, setTitle] = useState("");
  const [textContent, setTextContent] = useState("");
  const [project, setProject] = useState("Project Orion");
  const [team, setTeam] = useState("Payments");
  const [category, setCategory] = useState("Technical");
  const [sourceType, setSourceType] = useState("direct_text");
  const [accessLevel, setAccessLevel] = useState("public_org");
  const [changeNote, setChangeNote] = useState("Initial ingestion");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [activeTab, setActiveTab] = useState<"documents" | "memory">("documents");
  const [memories, setMemories] = useState<any[]>([]);
  const [memoryTypeFilter, setMemoryTypeFilter] = useState("");

  const loadMemories = async () => {
    try {
      const params = new URLSearchParams({ limit: "80" });
      if (projectFilter) params.set("project", projectFilter);
      if (memoryTypeFilter) params.set("memory_type", memoryTypeFilter);
      if (search) params.set("search", search);
      const res = await apiFetch<{ items: any[] }>(`/memory?${params.toString()}`);
      setMemories(res.items);
    } catch {
      setMemories([]);
    }
  };

  const loadDocs = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page_size: "50" });
      if (search) params.set("search", search);
      if (projectFilter) params.set("project", projectFilter);
      const res = await apiFetch<{ items: DocumentItem[] }>(
        `/documents?${params.toString()}`
      );
      setDocs(res.items);
      if (!selectedDocId && res.items.length > 0) {
        setSelectedDocId(res.items[0].id);
      }
    } finally {
      setLoading(false);
    }
  };

  const loadDetail = async (docId: string) => {
    try {
      const res = await apiFetch(`/documents/${docId}`);
      setDetail(res);
    } catch {
      setDetail(null);
    }
  };

  useEffect(() => {
    loadDocs();
    loadMemories();
  }, [projectFilter, memoryTypeFilter]);

  useEffect(() => {
    if (selectedDocId) loadDetail(selectedDocId);
  }, [selectedDocId]);

  const handleBulkUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!files || files.length === 0) return;
    setSubmitting(true);
    setFeedback("");
    try {
      const fd = new FormData();
      Array.from(files).forEach((f) => fd.append("files", f));
      fd.append("project", project);
      fd.append("team", team);
      fd.append("category", category);
      fd.append("access_level", accessLevel);
      fd.append("change_note", changeNote);
      const res = await apiFetch<{ uploaded: any[] }>("/documents/upload", {
        method: "POST",
        body: fd,
      });
      const firstId = res.uploaded.find((u) => u.document)?.document?.id;
      setFeedback(`Processed ${res.uploaded.length} file(s) into organizational memory.`);
      setShowIngest(false);
      await loadDocs();
      if (firstId) setSelectedDocId(firstId);
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleTextIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback("");
    try {
      const res = await apiFetch<{ document: DocumentItem; duplicate_detected: boolean }>(
        "/documents/ingest-text",
        {
          method: "POST",
          body: JSON.stringify({
            title,
            content: textContent,
            source_type: sourceType,
            project,
            team,
            category,
            access_level: accessLevel,
            change_note: changeNote,
          }),
        }
      );
      setFeedback(
        res.duplicate_detected
          ? "Exact duplicate detected — linked to existing document without redundant embeddings."
          : `Ingested '${res.document.title}' (v${res.document.current_version}) and triggered discovery/conflict checks.`
      );
      setTitle("");
      setTextContent("");
      setShowIngest(false);
      await loadDocs();
      setSelectedDocId(res.document.id);
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleUrlSync = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback("");
    try {
      const res = await apiFetch<{ document: DocumentItem; duplicate_detected: boolean }>(
        "/documents/sync-url",
        {
          method: "POST",
          body: JSON.stringify({
            url: liveUrl,
            title: title || undefined,
            project,
            team,
            category,
            access_level: accessLevel,
          }),
        }
      );
      setFeedback(
        res.duplicate_detected
          ? "Live URL content unchanged — linked to existing document."
          : `Synced live data from URL into '${res.document.title}'.`
      );
      setLiveUrl("");
      setTitle("");
      setShowIngest(false);
      await loadDocs();
      setSelectedDocId(res.document.id);
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async (docId: string) => {
    await apiFetch(`/documents/${docId}/retry`, { method: "POST" });
    await loadDocs();
    await loadDetail(docId);
  };

  const handleDelete = async (docId: string) => {
    await apiFetch(`/documents/${docId}`, { method: "DELETE" });
    setSelectedDocId(null);
    setDetail(null);
    await loadDocs();
  };

  const projects = Array.from(new Set(docs.map((d) => d.project)));

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <FolderLock className="h-6 w-6 text-sky-400" /> Knowledge Vault
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Multi-format document ingestion, deduplication, version history, and extracted memory inspection.
          </p>
        </div>
        <Button onClick={() => setShowIngest((v) => !v)}>
          <FilePlus2 className="h-4 w-4" /> {showIngest ? "Close Ingestion" : "Upload / Ingest"}
        </Button>
      </div>

      {feedback && (
        <Card className="p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {feedback}
        </Card>
      )}

      {showIngest && (
        <Card className="p-5 space-y-4 border-violet-500/30">
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant={ingestMode === "file" ? "default" : "outline"}
              onClick={() => setIngestMode("file")}
            >
              <UploadCloud className="h-4 w-4" /> Bulk File Upload (PDF, DOCX, TXT, CSV, MD)
            </Button>
            <Button
              size="sm"
              variant={ingestMode === "text" ? "default" : "outline"}
              onClick={() => setIngestMode("text")}
            >
              Direct Text / Meeting Transcript
            </Button>
            <Button
              size="sm"
              variant={ingestMode === "url" ? "default" : "outline"}
              onClick={() => setIngestMode("url")}
            >
              Live URL / Feed Sync
            </Button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <Input
              placeholder="Project (e.g. Project Orion)"
              value={project}
              onChange={(e) => setProject(e.target.value)}
            />
            <Input
              placeholder="Team (e.g. Payments)"
              value={team}
              onChange={(e) => setTeam(e.target.value)}
            />
            <Input
              placeholder="Category (e.g. Postmortem)"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            />
            <Select value={accessLevel} onChange={(e) => setAccessLevel(e.target.value)}>
              <option value="public_org">Access: Whole Organization</option>
              <option value="team">Access: Team Restricted</option>
              <option value="project">Access: Project Restricted</option>
            </Select>
          </div>

          {ingestMode === "file" ? (
            <form onSubmit={handleBulkUpload} className="space-y-3">
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.csv,.md,.markdown"
                onChange={(e) => setFiles(e.target.files)}
                className="block w-full text-xs text-[var(--text-secondary)] file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-violet-600 file:text-white file:cursor-pointer"
                required
              />
              <div className="flex items-center gap-3">
                <Input
                  placeholder="Version / change note"
                  value={changeNote}
                  onChange={(e) => setChangeNote(e.target.value)}
                />
                <Button type="submit" disabled={submitting}>
                  {submitting ? "Processing..." : "Ingest Files"}
                </Button>
              </div>
            </form>
          ) : ingestMode === "url" ? (
            <form onSubmit={handleUrlSync} className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <Input
                  className="sm:col-span-2"
                  type="url"
                  placeholder="https://raw.githubusercontent.com/... or live Markdown/JSON/RSS feed URL"
                  value={liveUrl}
                  onChange={(e) => setLiveUrl(e.target.value)}
                  required
                />
                <Input
                  placeholder="Optional title override"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
              <Button type="submit" disabled={submitting}>
                {submitting ? "Fetching & Indexing Live Data..." : "Fetch & Sync Live URL"}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleTextIngest} className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <Input
                  className="sm:col-span-2"
                  placeholder="Document title (reusing title+project creates a new version)"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
                <Select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
                  <option value="direct_text">Direct Text</option>
                  <option value="transcript">Meeting Transcript</option>
                  <option value="markdown">Markdown</option>
                </Select>
              </div>
              <Textarea
                rows={5}
                placeholder="Paste meeting transcript, postmortem, ADR, or project update..."
                value={textContent}
                onChange={(e) => setTextContent(e.target.value)}
                required
              />
              <div className="flex items-center gap-3">
                <Input
                  placeholder="Version / change note"
                  value={changeNote}
                  onChange={(e) => setChangeNote(e.target.value)}
                />
                <Button type="submit" disabled={submitting}>
                  {submitting ? "Indexing & Analyzing..." : "Ingest & Analyze"}
                </Button>
              </div>
            </form>
          )}
        </Card>
      )}

      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border-subtle)] pb-2">
        <Button
          size="sm"
          variant={activeTab === "documents" ? "default" : "ghost"}
          onClick={() => setActiveTab("documents")}
        >
          Documents ({docs.length})
        </Button>
        <Button
          size="sm"
          variant={activeTab === "memory" ? "default" : "ghost"}
          onClick={() => {
            setActiveTab("memory");
            loadMemories();
          }}
        >
          Persistent Memory Stream ({memories.length})
        </Button>
      </div>

      {activeTab === "memory" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <Select value={memoryTypeFilter} onChange={(e) => setMemoryTypeFilter(e.target.value)}>
              <option value="">All Memory Types</option>
              <option value="decision">Decisions</option>
              <option value="solution">Solutions</option>
              <option value="unresolved_problem">Unresolved Problems</option>
              <option value="lesson_learned">Lessons Learned</option>
              <option value="action_item">Action Items</option>
              <option value="event">Events</option>
              <option value="project_update">Project Updates</option>
            </Select>
            <Button variant="outline" size="sm" onClick={loadMemories}>
              Refresh Memory
            </Button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {memories.map((m) => (
              <Card key={m.id} className="p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <Badge variant="default">{m.memory_type.replace("_", " ")}</Badge>
                    <Badge variant="blue">{m.project}</Badge>
                  </div>
                  <Badge variant="muted">v{m.version}</Badge>
                </div>
                <div className="text-sm font-semibold">{m.title}</div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{m.content}</p>
                {m.revisions?.length > 0 && (
                  <div className="text-[11px] text-violet-300 bg-violet-500/10 rounded p-2">
                    Extended across {m.revisions.length} revision(s): {m.revisions[0].change_reason}
                  </div>
                )}
                <div className="text-[11px] text-[var(--text-muted)] flex justify-between pt-1">
                  <span>{m.team} • {m.author}</span>
                  <button
                    className="text-sky-400 hover:underline cursor-pointer"
                    onClick={() => {
                      setSelectedDocId(m.document_id);
                      setActiveTab("documents");
                    }}
                  >
                    Open Source Doc →
                  </button>
                </div>
              </Card>
            ))}
          </div>
        </div>
      ) : (
      <>
      {/* Search & Filter Bar */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
          <Input
            className="pl-9"
            placeholder="Search vault documents by title or summary..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadDocs()}
          />
        </div>
        <Select
          value={projectFilter}
          onChange={(e) => setProjectFilter(e.target.value)}
        >
          <option value="">All Accessible Projects</option>
          {projects.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </Select>
        <Button variant="outline" onClick={loadDocs}>
          Search
        </Button>
      </div>

      {/* Master-Detail Vault Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-5 space-y-2.5 max-h-[680px] overflow-y-auto pr-1">
          {loading ? (
            <Card className="p-4 text-sm text-[var(--text-muted)]">Loading documents...</Card>
          ) : docs.length === 0 ? (
            <Card className="p-4 text-sm text-[var(--text-muted)]">
              No accessible documents match your filters.
            </Card>
          ) : (
            docs.map((doc) => (
              <button
                key={doc.id}
                onClick={() => setSelectedDocId(doc.id)}
                className={`w-full text-left echo-card p-3.5 space-y-1.5 transition-colors cursor-pointer ${
                  selectedDocId === doc.id
                    ? "border-violet-500/60 bg-violet-500/10"
                    : "hover:border-sky-500/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <Badge variant="blue">{doc.project}</Badge>
                    <Badge variant="muted">{doc.source_type}</Badge>
                    {doc.is_demo && <Badge variant="muted">DEMO</Badge>}
                  </div>
                  <Badge
                    variant={
                      doc.status === "completed"
                        ? "success"
                        : doc.status === "failed"
                        ? "danger"
                        : "warning"
                    }
                  >
                    {doc.status} • v{doc.current_version}
                  </Badge>
                </div>
                <div className="text-sm font-semibold line-clamp-1">{doc.title}</div>
                <div className="text-[11px] text-[var(--text-muted)] flex justify-between">
                  <span>{doc.team} • {doc.author}</span>
                  <span>{formatDate(doc.document_date)}</span>
                </div>
              </button>
            ))
          )}
        </div>

        <Card className="lg:col-span-7 p-5 space-y-5 max-h-[680px] overflow-y-auto">
          {!detail ? (
            <p className="text-sm text-[var(--text-muted)]">
              Select a document to inspect its summary, extracted organizational memory, and version history.
            </p>
          ) : (
            <>
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="blue">{detail.document.project}</Badge>
                    <Badge variant="muted">{detail.document.team}</Badge>
                    <Badge variant="default">v{detail.document.current_version}</Badge>
                    <Badge variant="muted">{detail.document.access_level}</Badge>
                  </div>
                  <h2 className="text-lg font-bold">{detail.document.title}</h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Author: {detail.document.author} • Date: {formatDate(detail.document.document_date)}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  {detail.document.status === "failed" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleRetry(detail.document.id)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Retry
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => handleDelete(detail.document.id)}
                    title="Delete document"
                  >
                    <Trash2 className="h-4 w-4 text-rose-400" />
                  </Button>
                </div>
              </div>

              <div className="echo-surface rounded-lg p-3.5 space-y-1.5">
                <div className="text-xs font-semibold text-violet-400">Executive Summary</div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  {detail.document.summary}
                </p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {(detail.document.tags || []).map((t: string) => (
                    <span
                      key={t}
                      className="text-[11px] px-2 py-0.5 rounded bg-slate-500/15 text-[var(--text-secondary)]"
                    >
                      #{t}
                    </span>
                  ))}
                </div>
              </div>

              {/* Extracted Knowledge Units */}
              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Extracted Memory Units ({detail.extracted_memories.length})
                </h3>
                <div className="space-y-2">
                  {detail.extracted_memories.map((m: any) => (
                    <div key={m.id} className="echo-surface rounded-lg p-3 space-y-1">
                      <div className="flex items-center justify-between">
                        <Badge variant="default">{m.memory_type.replace("_", " ")}</Badge>
                        <span className="text-[11px] text-[var(--text-muted)]">
                          p.{m.source_ref?.page_number ?? 1} • {m.source_ref?.section_title ?? "Main"}
                        </span>
                      </div>
                      <div className="text-xs font-semibold">{m.title}</div>
                      <p className="text-xs text-[var(--text-secondary)]">{m.content}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Version History */}
              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] flex items-center gap-1.5">
                  <History className="h-3.5 w-3.5" /> Version History ({detail.versions.length})
                </h3>
                <div className="space-y-2">
                  {detail.versions.map((v: any) => (
                    <details key={v.id} className="echo-surface rounded-lg p-3">
                      <summary className="text-xs font-medium cursor-pointer flex items-center justify-between">
                        <span>
                          Version {v.version_number} — {v.change_note} ({v.word_count} words)
                        </span>
                        <span className="text-[var(--text-muted)]">{formatDate(v.created_at)}</span>
                      </summary>
                      <pre className="mt-2.5 text-[11px] whitespace-pre-wrap text-[var(--text-secondary)] bg-black/20 p-2.5 rounded max-h-48 overflow-y-auto">
                        {v.raw_text}
                      </pre>
                    </details>
                  ))}
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
      </>
      )}
    </div>
  );
}

export default function VaultPage() {
  return (
    <Suspense fallback={<div className="text-sm text-[var(--text-muted)]">Loading Knowledge Vault...</div>}>
      <VaultContent />
    </Suspense>
  );
}
