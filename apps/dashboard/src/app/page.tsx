"use client";

import { useState } from "react";

const steps = [
  ["1", "Name your assistant", "Choose its purpose and the public language it should speak."],
  ["2", "Add approved sources", "Import pages or documents you are comfortable citing to visitors."],
  ["3", "Test before publishing", "Ask real questions, review citations, then add the small website widget."],
];

export default function DashboardHome() {
  const [showSetup, setShowSetup] = useState(false);
  const [assistantName, setAssistantName] = useState("Admissions assistant");
  const [created, setCreated] = useState(false);

  return (
    <main className="shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#top"><span>e</span>Xpert</a>
        <nav aria-label="Workspace">
          <a className="nav-current" href="#assistants">Assistants</a>
          <a href="#sources">Sources</a>
          <a href="#usage">Usage</a>
          <a href="#evaluation">Evaluation</a>
        </nav>
        <button className="account" type="button" onClick={() => window.alert("Organization profile setup will be available in a later step.")}>
          <b>AD</b><span>Admissions team<br /><small>Demo school</small></span><i>⌄</i>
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
          <p className="eyebrow">{created ? "DRAFT CREATED ON THIS DEVICE" : "NO ASSISTANTS YET"}</p>
          <h2 id="empty-heading">{created ? assistantName : "Start with your admissions assistant"}</h2>
          <p>Give prospective families a clear place to find answers about applying, requirements, and school life—without guessing on their behalf.</p>
          <button className="primary" type="button" onClick={() => setShowSetup(true)}>{created ? "Edit draft details" : "Create an assistant"} <span>→</span></button>
          <p className="hint">{created ? "This prototype draft is stored only in this browser session." : "Start with a private draft. It won’t be published."}</p>
        </section>
        <section className="getting-started" id="guide" aria-labelledby="getting-started-heading">
          <div className="section-heading"><div><p className="eyebrow">A SIMPLE START</p><h2 id="getting-started-heading">What happens next</h2></div><a href="#sources">Read the setup guide <span>→</span></a></div>
          <ol>{steps.map(([number, title, copy]) => <li key={number}><span>{number}</span><div><h3>{title}</h3><p>{copy}</p></div></li>)}</ol>
        </section>
        <section className="prototype-panel" id="sources"><p className="eyebrow">NEXT STEP</p><h2>Approved information sources</h2><p>Add a public website or document after assistant setup is connected to the API.</p></section>
        <section className="prototype-panel" id="usage"><p className="eyebrow">NEXT STEP</p><h2>Usage</h2><p>Usage totals will appear when requests are connected to the backend.</p></section>
        <section className="prototype-panel" id="evaluation"><p className="eyebrow">NEXT STEP</p><h2>Answer testing</h2><p>Test questions and citation reviews will be available once knowledge retrieval is implemented.</p></section>
      </section>
      {showSetup && <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowSetup(false); }}>
        <section className="setup-dialog" role="dialog" aria-modal="true" aria-labelledby="setup-title">
          <button className="dialog-close" type="button" aria-label="Close" onClick={() => setShowSetup(false)}>×</button>
          <p className="eyebrow">PRIVATE DRAFT</p><h2 id="setup-title">Name your assistant</h2>
          <p>Choose a name your team will recognize. You can change it later.</p>
          <label htmlFor="assistant-name">Assistant name</label>
          <input id="assistant-name" value={assistantName} maxLength={80} onChange={(event) => setAssistantName(event.target.value)} autoFocus />
          <div className="dialog-actions"><button type="button" className="secondary" onClick={() => setShowSetup(false)}>Cancel</button><button type="button" className="primary" disabled={!assistantName.trim()} onClick={() => { setAssistantName(assistantName.trim()); setCreated(true); setShowSetup(false); }}>Save draft</button></div>
          <p className="hint">Prototype only: this draft is not yet saved to your eXpert account.</p>
        </section>
      </div>}
    </main>
  );
}
