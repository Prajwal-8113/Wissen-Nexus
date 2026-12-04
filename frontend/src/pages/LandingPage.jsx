import './LandingPage.css'
import { getProviderLogo } from '../features/datasources/catalog.js'

const featuredProviders = [
  { name: 'Site24x7', description: 'Live monitor status and availability', status: 'Available now', tone: 'live' },
  { name: 'Cato', description: 'Network and site visibility', status: 'Planned', tone: 'planned' },
  { name: 'SolarWinds SWIS API', description: 'Infrastructure monitoring', status: 'Planned', tone: 'planned' },
]

const platformFeatures = [
  { number: '01', title: 'Connect your sources', description: 'Add a monitoring source and manage its connection from one workspace.' },
  { number: '02', title: 'Follow current health', description: 'Review the latest monitor status and availability from your connected source.' },
  { number: '03', title: 'Explore the history', description: 'Use collected telemetry for historical trends and three-month analysis.' },
]

function LandingPage({ onOpenAuth }) {
  return (
    <div className="landing-shell home-page">
      <header className="home-header">
        <a className="home-brand" href="/home" aria-label="Nexus Telemetry home">
          <span className="home-brand-mark" aria-hidden="true">N</span>
          <span>Nexus <span className="home-brand-subtitle">Telemetry</span></span>
        </a>
        <nav className="home-nav" aria-label="Main navigation">
          <a href="#how-it-works">Platform</a>
          <a href="#integrations">Integrations</a>
          <a href="#security">Security</a>
          <button type="button" className="home-nav-signin" onClick={() => onOpenAuth('signin')}>Sign in</button>
          <button type="button" className="home-nav-launch" onClick={() => onOpenAuth('signin')}>Open console <span aria-hidden="true">→</span></button>
        </nav>
      </header>

      <main className="home-main">
        <section className="home-hero" aria-labelledby="home-title">
          <div className="home-hero-copy">
            <p className="home-eyebrow"><span className="home-eyebrow-dot" aria-hidden="true" />Unified monitoring workspace</p>
            <h1 id="home-title">Every monitor.<br /><span>One clear view.</span></h1>
            <p className="home-lede">Bring monitoring data into Nexus to follow current health, keep telemetry history, and understand performance over time.</p>
            <div className="home-actions">
              <button type="button" className="home-button home-button-primary" onClick={() => onOpenAuth('signup')}>Connect a data source <span aria-hidden="true">→</span></button>
              <a className="home-button home-button-secondary" href="#integrations">Explore integrations</a>
            </div>
            <div className="home-assurance" id="security">
              <span className="home-assurance-icon" aria-hidden="true">✓</span>
              <span>Connection credentials are encrypted by the backend. Historical telemetry is retained for up to three months.</span>
            </div>
          </div>

          <aside className="home-source-panel" id="integrations" aria-labelledby="sources-title">
            <div className="home-source-panel-header">
              <div><p className="home-panel-eyebrow">NEXUS · DATA SOURCES</p><h2 id="sources-title">Monitoring integrations</h2></div>
              <span className="home-source-count"><i aria-hidden="true" /> 1 available</span>
            </div>
            <div className="home-provider-list">
              {featuredProviders.map((provider) => (
                <div className="home-provider" key={provider.name}>
                  <span className="home-provider-logo"><img src={getProviderLogo(provider.name)} alt="" /></span>
                  <span className="home-provider-copy"><span className="home-provider-name">{provider.name}</span><span className="home-provider-description">{provider.description}</span></span>
                  <span className={`home-provider-status ${provider.tone}`}>{provider.status}</span>
                </div>
              ))}
            </div>
            <div className="home-pipeline-note">
              <div className="home-pipeline-icon" aria-hidden="true">↗</div>
              <div><strong>From source to analysis</strong><span>Connect Site24x7 to see current monitors and the history available in Nexus.</span></div>
            </div>
            <button type="button" className="home-browse-connectors" onClick={() => onOpenAuth('signup')}>Get started <span aria-hidden="true">→</span></button>
          </aside>
        </section>

        <section className="home-how" id="how-it-works" aria-labelledby="how-title">
          <div className="home-section-heading">
            <p className="home-eyebrow">One operational workspace</p>
            <h2 id="how-title">From connection to context.</h2>
            <p>Follow monitoring health, then review the telemetry your sources have collected.</p>
          </div>
          <div className="home-steps">
            {platformFeatures.map((feature) => (
              <article className="home-step" key={feature.number}>
                <span className="home-step-number">{feature.number}</span><h3>{feature.title}</h3><p>{feature.description}</p>
              </article>
            ))}
          </div>
          <div className="home-platform-footnote">
            <span className="home-platform-check" aria-hidden="true">✓</span>
            <p><strong>Built for monitoring teams.</strong> Users work with connected sources; administrators have a separate platform overview.</p>
            <button type="button" onClick={() => onOpenAuth('signin')}>Sign in to Nexus <span aria-hidden="true">→</span></button>
          </div>
        </section>
      </main>

      <footer className="home-footer">
        <a className="home-brand home-brand-footer" href="/home" aria-label="Nexus Telemetry home"><span className="home-brand-mark" aria-hidden="true">N</span><span>Nexus <span className="home-brand-subtitle">Telemetry</span></span></a>
        <span>Monitoring context for modern operations.</span>
        <a className="home-admin-link" href="/admin/login">Administrator sign in</a>
      </footer>
    </div>
  )
}

export default LandingPage