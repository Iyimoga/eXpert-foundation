"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../auth/auth-provider";

const steps = [
  ["1", "Name your assistant", "Choose its purpose and the public language it should speak."],
  ["2", "Add approved sources", "Import pages or documents you are comfortable citing to visitors."],
  ["3", "Test before publishing", "Ask real questions, review citations, then add the small website widget."],
];

type Source = { id: string; title: string; url: string; status: string };
type AssistantAnswer = { answer: string; abstained: boolean; citations: { title: string; url: string | null }[] };
type WidgetUsage = { requests_today: number; requests_per_day_limit: number; requests_last_minute: number; requests_per_minute_limit: number; messages_30d: number; input_tokens_30d: number; output_tokens_30d: number };
type Handoff = { id: string; question: string; delivery_status: string; created_at: string };

function apiBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_API_BASE_URL) return process.env.NEXT_PUBLIC_API_BASE_URL;
  return "http://127.0.0.1:8000";
}

export default function DashboardHome() {
  const { apiFetch, ready: authReady } = useAuth();
  const [showSetup, setShowSetup] = useState(false);
  const [assistantName, setAssistantName] = useState("Admissions assistant");
  const [organizationName, setOrganizationName] = useState("Demo school");
  const [supportEmail, setSupportEmail] = useState("");
  const [created, setCreated] = useState(false);
  const [organizationId, setOrganizationId] = useState("");
  const [assistantId, setAssistantId] = useState("");
  const [publicAssistantId, setPublicAssistantId] = useState("");
  const [assistantStatus, setAssistantStatus] = useState("draft");
  const [allowedOrigins, setAllowedOrigins] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [sourceUrl, setSourceUrl] = useState("");
  const [sourceMessage, setSourceMessage] = useState("");
  const [sourceError, setSourceError] = useState("");
  const [addingSource, setAddingSource] = useState(false);
  const [refreshingSourceId, setRefreshingSourceId] = useState("");
  const [removingSourceId, setRemovingSourceId] = useState("");
  const [question, setQuestion] = useState("");
  const [assistantAnswer, setAssistantAnswer] = useState<AssistantAnswer | null>(null);
  const [answerError, setAnswerError] = useState("");
  const [asking, setAsking] = useState(false);
  const [widgetMessage, setWidgetMessage] = useState("");
  const [usage, setUsage] = useState<WidgetUsage | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [handoffs, setHandoffs] = useState<Handoff[]>([]);
  const [savingSupportEmail, setSavingSupportEmail] = useState(false);
  const [supportEmailError, setSupportEmailError] = useState("");
  const [supportEmailMessage, setSupportEmailMessage] = useState("");

  useEffect(() => {
    if (!authReady) return;
    let active = true;
    apiFetch(`${apiBaseUrl()}/api/v1/workspaces`)
      .then(async (response) => {
        if (!response.ok) return;
        const data = await response.json();
        const workspace = data.workspaces?.[0];
        const assistant = workspace?.assistants?.[0];
        if (active && workspace && assistant) {
          setOrganizationName(workspace.organization.name);
          setSupportEmail(workspace.organization.support_email || "");
          setAssistantName(assistant.name);
          setOrganizationId(workspace.organization.id);
          setAssistantId(assistant.id);
          setPublicAssistantId(assistant.public_id);
          setAssistantStatus(assistant.status);
          setAllowedOrigins((assistant.allowed_origins || []).join(", "));
          setCreated(true);
        }
      })
      .catch(() => undefined);
    return () => { active = false; };
  }, [apiFetch, authReady]);

  useEffect(() => {
    if (!authReady || !organizationId || !assistantId) return;
    apiFetch(`${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/sources`)
      .then(async (response) => response.ok ? response.json() : null)
      .then((data) => { if (data) setSources(data.sources); })
      .catch(() => undefined);
  }, [apiFetch, authReady, organizationId, assistantId]);

  useEffect(() => {
    if (!authReady || !organizationId || !assistantId) return;
    apiFetch(`${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/handoffs`)
      .then(async (response) => response.ok ? response.json() : null)
      .then((data) => { if (data) setHandoffs(data.handoffs); })
      .catch(() => undefined);
  }, [apiFetch, authReady, organizationId, assistantId]);

  useEffect(() => {
    if (!authReady || !organizationId || !assistantId) return;
    const loadUsage = () => {
      apiFetch(`${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/usage`)
        .then(async (response) => response.ok ? response.json() : null)
        .then((data) => { if (data) setUsage(data); })
        .catch(() => undefined);
    };
    loadUsage();
    const interval = window.setInterval(loadUsage, 30_000);
    return () => window.clearInterval(interval);
  }, [apiFetch, authReady, organizationId, assistantId]);

  async function addWebsiteSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organizationId || !assistantId) return;
    setAddingSource(true);
    setSourceError("");
    setSourceMessage("");
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/sources/websites`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: sourceUrl.trim() }),
        },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not add this source.");
      setSources((current) => [{ id: result.id, title: result.title, url: result.url, status: result.status }, ...current]);
      setSourceUrl("");
      setSourceMessage(`Indexed ${result.pages_indexed} pages and ${result.chunks_created} content sections.`);
    } catch (error) {
      setSourceError(error instanceof Error ? error.message : "Could not add this source. Please retry.");
    } finally {
      setAddingSource(false);
    }
  }

  async function removeSource(source: Source) {
    if (!organizationId || !assistantId || source.status === "processing") return;
    if (!window.confirm(`Remove “${source.title}” and its indexed content? You can add the website again later.`)) return;
    setRemovingSourceId(source.id);
    setSourceError("");
    setSourceMessage("");
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/sources/${source.id}`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new Error(typeof result.detail === "string" ? result.detail : "Could not remove this source.");
      }
      setSources((current) => current.filter((item) => item.id !== source.id));
      setSourceMessage("Source and its indexed content removed.");
    } catch (error) {
      setSourceError(error instanceof Error ? error.message : "Could not remove this source.");
    } finally {
      setRemovingSourceId("");
    }
  }

  async function refreshWebsiteSource(source: Source) {
    if (!organizationId || !assistantId || source.status === "processing") return;
    setRefreshingSourceId(source.id);
    setSourceError("");
    setSourceMessage("");
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/sources/${source.id}/refresh`,
        { method: "POST" },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not refresh this website.");
      setSources((current) => current.map((item) => item.id === source.id
        ? { ...item, title: result.title, url: result.url, status: result.status }
        : item));
      setSourceMessage(`Refreshed ${result.pages_indexed} pages and indexed ${result.chunks_created} content sections.`);
    } catch (error) {
      setSourceError(error instanceof Error ? error.message : "Could not refresh this website. Please retry.");
    } finally {
      setRefreshingSourceId("");
    }
  }

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organizationId || !assistantId) return;
    setAsking(true);
    setAnswerError("");
    setAssistantAnswer(null);
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/answers`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: question.trim() }),
        },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not get an answer. Please retry.");
      setAssistantAnswer(result);
    } catch (error) {
      setAnswerError(error instanceof Error ? error.message : "Could not get an answer. Please retry.");
    } finally {
      setAsking(false);
    }
  }

  async function updatePublishSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organizationId || !assistantId) return;
    setSaving(true);
    setSaveError("");
    setWidgetMessage("");
    try {
      const origins = allowedOrigins.split(",").map((origin) => origin.trim()).filter(Boolean);
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/assistants/${assistantId}/publish-settings`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ allowed_origins: origins, published: assistantStatus !== "active" }),
        },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not update website settings.");
      setPublicAssistantId(result.public_id);
      setAssistantStatus(result.status);
      setAllowedOrigins((result.allowed_origins || []).join(", "));
      setWidgetMessage(result.status === "active" ? "Assistant published for the allowed website origins." : "Assistant returned to draft.");
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "Could not update website settings.");
    } finally {
      setSaving(false);
    }
  }

  async function saveWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setSaveError("");
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/workspaces`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            organization_name: organizationName.trim(),
            assistant_name: assistantName.trim(),
          }),
        },
      );
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : "Could not save. Check that the API and database are running.");
      }
      setOrganizationName(result.organization.name);
      setAssistantName(result.assistant.name);
      setOrganizationId(result.organization.id);
      setAssistantId(result.assistant.id);
      setPublicAssistantId(result.assistant.public_id);
      setAssistantStatus(result.assistant.status);
      setCreated(true);
      setShowSetup(false);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "Could not save the workspace. Please retry.");
    } finally {
      setSaving(false);
    }
  }

  async function saveSupportContact(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organizationId) return;
    setSavingSupportEmail(true);
    setSupportEmailError("");
    setSupportEmailMessage("");
    try {
      const response = await apiFetch(
        `${apiBaseUrl()}/api/v1/organizations/${organizationId}/support-contact`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ support_email: supportEmail.trim() || null }),
        },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not save the support email.");
      setSupportEmail(result.support_email || "");
      setSupportEmailMessage(result.support_email
        ? "Support email saved. Visitor handoff appears when email delivery is enabled."
        : "Support email removed; visitors can no longer request a human follow-up.");
    } catch (error) {
      setSupportEmailError(error instanceof Error ? error.message : "Could not save the support email.");
    } finally {
      setSavingSupportEmail(false);
    }
  }

  return (
    <main className="shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#top"><span>e</span>Xpert</a>
        <nav aria-label="Workspace">
          <a className="nav-current" href="#assistants">Assistants</a>
          <a href="#sources">Sources</a>
          <a href="#widget">Website chat</a>
          <a href="#usage">Usage</a>
          <a href="#handoffs">Human follow-up</a>
          <a href="#evaluation">Evaluation</a>
        </nav>
        <button className="account" type="button" onClick={() => setShowSetup(true)}>
          <b>AD</b><span>Admissions team<br /><small>{organizationName}</small></span><i>⌄</i>
        </button>
      </aside>
      <section className="content" id="top">
        <header className="topbar"><p>Good morning, Admissions team</p><a className="help" href="#guide">Help centre <span>↗</span></a></header>
        <div className="welcome">
          <div><p className="eyebrow">YOUR WORKSPACE</p><h1>Build answers people can trust.</h1><p className="lede">Create an assistant that only answers from the information you approve—and shows visitors where each answer came from.</p></div>
          <div className="trust-note"><span>✓</span><p><b>Evidence-first by default</b><br />Your assistant will say when it cannot verify something.</p></div>
        </div>
        <section className="empty-card" id="assistants" aria-labelledby="empty-heading">
          <div className="empty-icon" aria-hidden="true">✦</div>
          <p className="eyebrow">{created ? "SAVED WORKSPACE" : "NO ASSISTANTS YET"}</p>
          <h2 id="empty-heading">{created ? assistantName : "Start with your admissions assistant"}</h2>
          <p>Give prospective families a clear place to find answers about applying, requirements, and school life—without guessing on their behalf.</p>
          <button className="primary" type="button" onClick={() => setShowSetup(true)}>{created ? "Edit workspace details" : "Create an assistant"} <span>→</span></button>
          <p className="hint">{created ? `Organization: ${organizationName}. ${assistantStatus === "active" ? "Assistant is published." : "Assistant is a private draft."}` : "Start with a private draft. It won’t be published."}</p>
        </section>
        <section className="getting-started" id="guide" aria-labelledby="getting-started-heading">
          <div className="section-heading"><div><p className="eyebrow">A SIMPLE START</p><h2 id="getting-started-heading">What happens next</h2></div><a href="#sources">Read the setup guide <span>→</span></a></div>
          <ol>{steps.map(([number, title, copy]) => <li key={number}><span>{number}</span><div><h3>{title}</h3><p>{copy}</p></div></li>)}</ol>
        </section>
        <section className="prototype-panel" id="sources"><p className="eyebrow">APPROVED KNOWLEDGE</p><h2>Public website sources</h2><p>Add a public HTTPS page. eXpert indexes that page and up to nine linked pages on the same website, prioritizing course and program pages.</p>
          <form className="source-form" onSubmit={addWebsiteSource}><label htmlFor="source-url">Website address</label><div className="source-entry"><input id="source-url" type="url" placeholder="https://example.com/admissions" value={sourceUrl} onChange={(event) => setSourceUrl(event.target.value)} required disabled={!assistantId || addingSource} /><button className="primary" type="submit" disabled={!assistantId || addingSource || !sourceUrl.trim()}>{addingSource ? "Adding…" : "Add source"}</button></div></form>
          {!assistantId && <p className="hint">Create your workspace first to add sources.</p>}
          {sourceError && <p className="form-error" role="alert">{sourceError}</p>}{sourceMessage && <p className="form-success" role="status">{sourceMessage}</p>}
          {sources.length > 0 && <ul className="source-list">{sources.map((source) => {
            const duplicate = sources.some((other) => other.id !== source.id && other.url?.replace(/\/$/, "").toLowerCase() === source.url?.replace(/\/$/, "").toLowerCase());
            return <li key={source.id}><span><strong>{source.title}</strong><a href={source.url} target="_blank" rel="noreferrer">{source.url}</a></span><div className="source-actions"><small className={`source-status source-${source.status}`}>{source.status}</small>{source.status !== "processing" && <button className="source-refresh" type="button" onClick={() => refreshWebsiteSource(source)} disabled={Boolean(refreshingSourceId || removingSourceId)}>{refreshingSourceId === source.id ? "Refreshing…" : "Refresh"}</button>}{source.status !== "processing" && <button className="source-remove" type="button" onClick={() => removeSource(source)} disabled={Boolean(removingSourceId || refreshingSourceId)}>{removingSourceId === source.id ? "Removing…" : duplicate ? "Remove duplicate" : "Remove"}</button>}</div></li>;
          })}</ul>}
        </section>
        <section className="prototype-panel" id="widget"><p className="eyebrow">WEBSITE CHAT</p><h2>{assistantStatus === "active" ? "Widget is ready to install" : "Publish your assistant"}</h2><p>Allow the exact website origin where the widget will be embedded. Visitors can then chat with the assistant using approved sources.</p>
          <form className="publish-form" onSubmit={updatePublishSettings}><label htmlFor="allowed-origins">Allowed website origins</label><input id="allowed-origins" value={allowedOrigins} onChange={(event) => setAllowedOrigins(event.target.value)} placeholder="https://example.com, https://www.example.com" disabled={!assistantId || saving || assistantStatus === "active"} /><p className="hint">Enter website origins only, separated by commas; don’t include page paths. For local testing, use http://localhost:3000.</p>
            {saveError && <p className="form-error" role="alert">{saveError}</p>}{widgetMessage && <p className="form-success" role="status">{widgetMessage}</p>}<button className="primary" type="submit" disabled={!assistantId || saving || (assistantStatus !== "active" && (!allowedOrigins.trim() || !sources.some((source) => source.status === "ready")))}>{saving ? "Saving…" : assistantStatus === "active" ? "Unpublish assistant" : "Publish assistant"}</button>
          </form>
          {assistantStatus === "active" && <div className="embed-instructions"><p>Copy this into your website where you want the chat widget installed:</p><pre>{`<script async src="${apiBaseUrl()}/api/v1/widget.js" data-assistant-id="${publicAssistantId}"></script>`}</pre><a className="preview-link" href={`/widget-preview.html?assistant_id=${encodeURIComponent(publicAssistantId)}&api_base=${encodeURIComponent(apiBaseUrl())}`} target="_blank" rel="noreferrer">Preview the widget ↗</a><p className="hint">The widget opens with a greeting, answers from this assistant’s indexed sources, and includes source links.</p></div>}
        </section>
        <section className="prototype-panel" id="usage"><p className="eyebrow">WIDGET USAGE</p><h2>Usage</h2>{usage ? <div className="usage-stats"><p><strong>{usage.requests_today} / {usage.requests_per_day_limit}</strong><span>messages today</span></p><p><strong>{usage.requests_last_minute} / {usage.requests_per_minute_limit}</strong><span>messages in the last minute</span></p><p><strong>{usage.messages_30d}</strong><span>messages in the last 30 days · {usage.input_tokens_30d + usage.output_tokens_30d} provider tokens</span></p></div> : <p>Widget request totals will appear here after the database migration is applied.</p>}</section>
        <section className="prototype-panel" id="handoffs"><p className="eyebrow">HUMAN FOLLOW-UP</p><h2>Let visitors reach your team</h2><p>When the assistant cannot verify an answer, visitors can choose to send their question to this support contact. Only the question they submit is shared.</p>
          <form className="source-form" onSubmit={saveSupportContact}><label htmlFor="support-email">Support email</label><div className="source-entry"><input id="support-email" type="email" maxLength={320} placeholder="support@example.com" value={supportEmail} onChange={(event) => setSupportEmail(event.target.value)} disabled={!organizationId || savingSupportEmail} /><button className="primary" type="submit" disabled={!organizationId || savingSupportEmail}>{savingSupportEmail ? "Saving…" : "Save contact"}</button></div></form>
          <p className="hint">Email delivery is only sent after a visitor selects the follow-up option, and only when the server email provider is configured.</p>
          {supportEmailError && <p className="form-error" role="alert">{supportEmailError}</p>}{supportEmailMessage && <p className="form-success" role="status">{supportEmailMessage}</p>}
          {handoffs.length > 0 ? <ul className="handoff-list">{handoffs.map((handoff) => <li key={handoff.id}><span><strong>{handoff.question}</strong><small>{new Date(handoff.created_at).toLocaleString()}</small></span><small className={`source-status handoff-${handoff.delivery_status}`}>{handoff.delivery_status}</small></li>)}</ul> : <p className="hint">Visitor follow-up requests will appear here.</p>}
        </section>
        <section className="prototype-panel" id="evaluation"><p className="eyebrow">TEST YOUR ASSISTANT</p><h2>Ask a question</h2><p>Answers use only indexed, approved pages. If the sources don’t support an answer, eXpert will say so.</p>
          <form className="question-form" onSubmit={askQuestion}><label htmlFor="assistant-question">Your message</label><div className="question-entry"><input id="assistant-question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={1000} minLength={1} placeholder="Try “Hi” or ask a question about your sources" required disabled={!assistantId || asking} /><button className="primary" type="submit" disabled={!assistantId || asking || !question.trim()}>{asking ? "Thinking…" : "Send"}</button></div></form>
          {!assistantId && <p className="hint">Create your workspace first to test questions.</p>}
          {answerError && <p className="form-error" role="alert">{answerError}</p>}
          {assistantAnswer && <div className="answer-card" role="status"><p className="eyebrow">{assistantAnswer.abstained ? "NOT VERIFIED" : "ANSWER"}</p><p className="answer-copy">{assistantAnswer.answer}</p>{assistantAnswer.citations.length > 0 && <div className="answer-citations"><strong>Sources</strong><ul>{assistantAnswer.citations.map((citation, index) => <li key={`${citation.url}-${index}`}>{citation.url ? <a href={citation.url} target="_blank" rel="noreferrer">{citation.title} ↗</a> : citation.title}</li>)}</ul></div>}</div>}
        </section>
      </section>
      {showSetup && <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowSetup(false); }}>
        <form className="setup-dialog" role="dialog" aria-modal="true" aria-labelledby="setup-title" onSubmit={saveWorkspace}>
          <button className="dialog-close" type="button" aria-label="Close" onClick={() => setShowSetup(false)}>×</button>
          <p className="eyebrow">PRIVATE DRAFT</p><h2 id="setup-title">Create your workspace</h2>
          <p>Set your organization and give the assistant a name your team will recognize.</p>
          <label htmlFor="organization-name">Organization name</label>
          <input id="organization-name" value={organizationName} maxLength={120} onChange={(event) => setOrganizationName(event.target.value)} required />
          <label htmlFor="assistant-name">Assistant name</label>
          <input id="assistant-name" value={assistantName} maxLength={120} onChange={(event) => setAssistantName(event.target.value)} required />
          {saveError && <p className="form-error" role="alert">{saveError}</p>}
          <div className="dialog-actions"><button type="button" className="secondary" onClick={() => setShowSetup(false)}>Cancel</button><button type="submit" className="primary" disabled={saving || !assistantName.trim() || !organizationName.trim()}>{saving ? "Saving…" : "Save workspace"}</button></div>
          <p className="hint">The assistant is created as a private draft.</p>
        </form>
      </div>}
    </main>
  );
}
