import { useMemo, useState } from 'react'

function DashboardOverviewPage({
  dashboardOverview,
  overviewError,
  overviewMonitorData,
  overviewSite24x7,
  analyseDatasource,
  analysisLoadingId,
  savedDatasources,
  navigate,
}) {
  const [monitorSearch, setMonitorSearch] = useState('')
  const monitors = dashboardOverview?.monitors || { total: 0, up: 0, alerts: 0 }
  const totalMonitors = Number(monitors.total) || 0
  const monitorsUp = Number(monitors.up) || 0
  const attention = Number(monitors.alerts) || 0
  const metrics = overviewMonitorData?.metrics || []
  const availabilityReadings = metrics.filter((metric) => metric.name?.toLowerCase() === 'availability' && Number.isFinite(Number(metric.value)))
  const responseReadings = metrics.filter((metric) => /response|latency/i.test(metric.name || '') && Number.isFinite(Number(metric.value)))
  const availability = dashboardOverview?.availability ?? dashboardOverview?.observedAvailability ?? (availabilityReadings.length
    ? availabilityReadings.reduce((sum, metric) => sum + Number(metric.value), 0) / availabilityReadings.length
    : null)
  const availabilityNote = dashboardOverview?.availability != null
    ? 'Site24x7 reported availability'
    : dashboardOverview?.observedAvailability != null
      ? `Status samples · ${Number(dashboardOverview.availabilityCoveredMonitors || 0)} of ${totalMonitors} monitors covered`
      : 'No availability samples stored yet'
  const responseUnit = responseReadings[0]?.unit || 'ms'
  const compatibleResponseReadings = responseReadings.filter((metric) => (metric.unit || 'ms') === responseUnit)
  const averageResponse = compatibleResponseReadings.length
    ? compatibleResponseReadings.reduce((sum, metric) => sum + Number(metric.value), 0) / compatibleResponseReadings.length
    : null
  const sourceName = overviewSite24x7?.type || 'Site24x7'
  const lastSync = overviewMonitorData?.datasource?.lastSyncedAt || dashboardOverview?.lastSyncedAt
  const formattedLastSync = lastSync ? new Date(`${lastSync.replace(' ', 'T')}Z`).toLocaleString() : 'No monitor sync recorded yet'
  const hostCount = new Set(metrics.map((metric) => metric.host).filter(Boolean)).size
  const query = monitorSearch.trim().toLowerCase()
  const visibleMetrics = useMemo(() => metrics.filter((metric) => (
    !query || `${metric.host || ''} ${metric.name || ''} ${metric.status || ''} ${metric.value ?? ''}`.toLowerCase().includes(query)
  )), [metrics, query])
  const analysisSource = overviewSite24x7 || savedDatasources.find((source) => source.type?.toLowerCase() === 'site24x7')
  const openAnalysis = () => analysisSource
    ? analyseDatasource(analysisSource)
    : navigate('/dashboard/datasources')

  const displayValue = (metric) => {
    if (metric.name?.toLowerCase() === 'monitor status') return metric.status || '—'
    if (metric.value == null) return '—'
    const value = Number.isFinite(Number(metric.value)) ? Number(metric.value).toLocaleString() : metric.value
    return metric.unit === '%' ? `${value}%` : `${value}${metric.unit ? ` ${metric.unit}` : ''}`
  }

  const upShare = totalMonitors ? Math.min(100, (monitorsUp / totalMonitors) * 100) : 0

  return (
    <section className="monitor-shell empty-state nexus-live-overview">
      {overviewError && <div className="connection-status error" role="alert">{overviewError}</div>}

      <section className="nexus-kpi-grid" aria-label="Monitoring summary">
        <article className="nexus-kpi-card availability">
          <div className="nexus-kpi-label">{dashboardOverview?.availability == null && dashboardOverview?.observedAvailability != null ? 'OBSERVED UPTIME · 24H' : 'OVERALL AVAILABILITY'}</div>
          <strong>{availability == null ? '—' : `${Number(availability).toFixed(1)}%`}</strong>
          <span className="nexus-kpi-note">{availabilityNote}</span>
        </article>

        <article className="nexus-kpi-card active-monitors">
          <div className="nexus-kpi-label">ACTIVE MONITORS</div>
          <strong>{totalMonitors || '—'}</strong>
          <div className="nexus-kpi-breakdown">
            <div className="nexus-kpi-status-track" aria-label={`${monitorsUp} up and ${attention} down or unknown`}>
              <span className="up" style={{ width: `${upShare}%` }} />
              <span className="attention" style={{ width: `${totalMonitors ? 100 - upShare : 0}%` }} />
            </div>
            <div className="nexus-kpi-legend">
              <span><i className="up" />{monitorsUp} Up</span>
              <span><i className="attention" />{attention} Down / unknown</span>
            </div>
          </div>
        </article>

        <article className="nexus-kpi-card response-latency">
          <div className="nexus-kpi-label">AVG RESPONSE LATENCY</div>
          <strong>{averageResponse == null ? '—' : `${averageResponse.toFixed(1)} ${responseUnit}`}</strong>
          <span className="nexus-kpi-note">{averageResponse == null
            ? 'No response-time samples stored. Site24x7 Reports.Read access is required to collect them.'
            : `Average of ${compatibleResponseReadings.length} stored readings`}</span>
        </article>

        <article className="nexus-kpi-card connected-sources">
          <div className="nexus-kpi-label">CONNECTED SOURCES</div>
          <strong>{overviewSite24x7 ? sourceName : `${savedDatasources.length || 0}`}</strong>
          <span className="nexus-kpi-note">{savedDatasources.length} configured source{savedDatasources.length === 1 ? '' : 's'}</span>
        </article>
      </section>

      {attention > 0 && (
        <section className="nexus-attention-banner" role="status">
          <span className="nexus-attention-icon" aria-hidden="true">!</span>
          <div><strong>{attention} monitors are down or unknown</strong><span>Review the latest Site24x7 monitor readings.</span></div>
          <button type="button" onClick={openAnalysis}>Review monitor data <span aria-hidden="true">→</span></button>
        </section>
      )}

      <div className="nexus-overview-columns">
        <section className="nexus-overview-panel nexus-monitor-panel" id="nexus-monitor-table">
          <div className="nexus-panel-heading">
            <div>
              <h2>Live monitor health</h2>
              <span>{metrics.length ? `${metrics.length} readings · ${hostCount} hosts` : overviewMonitorData?.loading ? 'Loading latest monitor readings…' : 'Current readings from Site24x7'}</span>
            </div>
            <label className="nexus-monitor-search">
              <span className="sr-only">Filter monitor readings</span>
              <input value={monitorSearch} onChange={(event) => setMonitorSearch(event.target.value)} placeholder="Filter monitors…" />
            </label>
          </div>

          {overviewMonitorData?.error && <div className="nexus-inline-message">Monitor readings could not be loaded: {overviewMonitorData.error}</div>}
          <div className="nexus-monitor-table-scroll">
            <table className="nexus-monitor-table">
              <thead><tr><th>Host</th><th>Metric</th><th>Value</th><th>Status</th><th>Recorded</th></tr></thead>
              <tbody>
                {visibleMetrics.map((metric, index) => (
                  <tr key={`${metric.host}-${metric.name}-${metric.recordedAt}-${index}`}>
                    <td title={metric.host}>{metric.host || '—'}</td>
                    <td>{metric.name || '—'}</td>
                    <td>{displayValue(metric)}</td>
                    <td><span className={`nexus-status-pill ${metric.status?.toLowerCase() === 'up' || metric.status?.toLowerCase() === 'healthy' ? 'healthy' : metric.status ? 'attention' : 'neutral'}`}>{metric.status || '—'}</span></td>
                    <td>{metric.recordedAt || '—'}</td>
                  </tr>
                ))}
                {!visibleMetrics.length && (
                  <tr><td colSpan="5" className="nexus-table-empty">{overviewMonitorData?.loading ? 'Loading stored readings…' : query ? 'No monitor readings match this filter.' : 'No Site24x7 readings are available yet.'}</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <aside className="nexus-overview-aside">
          <section className="nexus-overview-panel nexus-source-panel">
            <div className="nexus-panel-heading">
              <div><h2>Active data source</h2><span>Connection details</span></div>
              <span className="nexus-configured-tag">{overviewSite24x7 ? 'CONFIGURED' : 'NOT CONNECTED'}</span>
            </div>
            {overviewSite24x7 ? (
              <dl className="nexus-source-details">
                <div><dt>Source</dt><dd>{sourceName}</dd></div>
                <div><dt>Dashboard refresh</dt><dd>30 seconds</dd></div>
                <div><dt>Last sync</dt><dd>{formattedLastSync}</dd></div>
                <div><dt>Retention</dt><dd>Up to 90 days</dd></div>
              </dl>
            ) : (
              <p className="nexus-aside-empty">Connect Site24x7 to see its monitor status and stored readings here.</p>
            )}
          </section>

          <section className="nexus-overview-panel nexus-status-panel">
            <div className="nexus-panel-heading"><div><h2>Monitor status</h2><span>Latest stored snapshot</span></div></div>
            <div className="nexus-status-row"><i className="up" /><strong>{monitorsUp} up</strong></div>
            <div className="nexus-status-row needs-review"><i className="attention" /><strong>{attention} down / unknown</strong></div>
          </section>

          <section className="nexus-overview-panel nexus-actions-panel">
            <div className="nexus-panel-heading"><div><h2>Quick actions</h2><span>Available in Nexus</span></div></div>
            <button type="button" onClick={() => navigate('/dashboard/saved-datasources')}>Manage data sources <span aria-hidden="true">›</span></button>
            <button type="button" onClick={() => navigate('/dashboard/datasources')}>Add a connection <span aria-hidden="true">›</span></button>
            <button type="button" onClick={openAnalysis} disabled={Boolean(analysisLoadingId)}>{analysisLoadingId ? 'Loading analysis…' : 'Analyze Site24x7 data'} <span aria-hidden="true">›</span></button>
          </section>
        </aside>
      </div>
    </section>
  )
}

export default DashboardOverviewPage
