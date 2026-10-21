const steps = [
  ["1", "Name your assistant", "Choose its purpose and the public language it should speak."],
  ["2", "Add approved sources", "Import pages or documents you are comfortable citing to visitors."],
  ["3", "Test before publishing", "Ask real questions, review citations, then add the small website widget."],
];

export default function DashboardHome() {
  return (
    <main className="shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#top"><span>e</span>Xpert</a>
        <nav>
          <a className="nav-current" href="#assistants">Assistants</a>
          <a href="#sources">Sources</a>
          <a href="#usage">Usage</a>
          <a href="#evaluation">Evaluation</a>
        </nav>
        <button className="account" type="button" aria-label="Open account menu"><b>AD</b><span>Admissions team<br /><small>Demo school</small></span><i>⌄</i></button>
      </aside>
      <section className="content" id="top">
        <header className="topbar"><p>Good morning, Admissions team</p><button className="help" type="button">Help centre <span>↗</span></button></header>
        <div className="welcome">
          <div><p className="eyebrow">YOUR WORKSPACE</p><h1>Build answers people can trust.</h1><p className="lede">Create an assistant that only answers from the information you approve—and shows visitors where each answer came from.</p></div>
          <div className="trust-note"><span>✓</span><p><b>Evidence-first by default</b><br />Your assistant will say when it cannot verify something.</p></div>
        </div>
        <section className="empty-card" id="assistants" aria-labelledby="empty-heading">
          <div className="empty-icon" aria-hidden="true">✦</div>
          <p className="eyebrow">NO ASSISTANTS YET</p><h2 id="empty-heading">Start with your admissions assistant</h2>
          <p>Give prospective families a clear place to find answers about applying, requirements, and school life—without guessing on their behalf.</p>
          <button className="primary" type="button">Create an assistant <span>→</span></button>
          <p className="hint">It takes about five minutes. You can keep it private until you are ready.</p>
        </section>
        <section className="getting-started" aria-labelledby="getting-started-heading">
          <div className="section-heading"><div><p className="eyebrow">A SIMPLE START</p><h2 id="getting-started-heading">What happens next</h2></div><a href="#guide">Read the setup guide <span>→</span></a></div>
          <ol>{steps.map(([number, title, copy]) => <li key={number}><span>{number}</span><div><h3>{title}</h3><p>{copy}</p></div></li>)}</ol>
        </section>
      </section>
    </main>
  );
}
