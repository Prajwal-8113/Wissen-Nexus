import { useCallback, useEffect, useState } from 'react'
import NexusLogo from '../shared/components/brand/NexusLogo.jsx'
import { API_BASE_URL, apiFetch, readApiResponse } from '../shared/services/api.js'
import './AdminAccessPage.css'

const EMPTY_OVERVIEW = {
  accounts: { total: 0, admins: 0 },
  dataSources: { total: 0, byProvider: [], recent: [] },
  monitoring: {
    monitors: { total: 0, up: 0, down: 0, unknown: 0 },
    availability: null,
    lastSyncedAt: null,
    history: { availability: [], health: [], hours: 24 },
  },
}

function formatDate(value) {
  if (!value) return 'No recent sync'
  const date = new Date(value.includes('T') ? value : `${value.replace(' ', 'T')}Z`)
  return Number.isNaN(date.getTime()) ? 'No recent sync' : date.toLocaleString()
}


const EMPTY_ANALYSIS = {
  periodMonths: 3,
  summary: { dataSources: 0, sourcesWithTelemetry: 0, monitorsSeen: 0, metricReadings: 0, firstReadingAt: null, lastReadingAt: null },
  sources: [],
  daily: { availability: [], health: [], responseTime: [] },
  distributions: { availability: [], responseTime: [] },
  metricTypes: [],
  topDownMonitors: [],
}

function formatBucket(value, interval = 'hour') {
  if (!value) return ''
  const date = new Date(value.includes('T') ? value : `${value.replace(' ', 'T')}Z`)
  if (Number.isNaN(date.getTime())) return ''
  return interval === 'day'
    ? date.toLocaleDateString([], { month: 'short', day: 'numeric' })
    : date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function formatAnalysisCoverage(summary) {
  const startValue = summary?.firstReadingAt
  const endValue = summary?.lastReadingAt
  if (!startValue || !endValue) return null

  const startDate = new Date(startValue.includes('T') ? startValue : `${startValue.replace(' ', 'T')}Z`)
  const endDate = new Date(endValue.includes('T') ? endValue : `${endValue.replace(' ', 'T')}Z`)
  if (Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime())) return null

  const startDay = Date.UTC(startDate.getUTCFullYear(), startDate.getUTCMonth(), startDate.getUTCDate())
  const endDay = Date.UTC(endDate.getUTCFullYear(), endDate.getUTCMonth(), endDate.getUTCDate())
  const calendarDays = Math.max(1, Math.floor((endDay - startDay) / 86400000) + 1)
  const dateOptions = { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }
  return `Stored history spans ${startDate.toLocaleDateString([], dateOptions)} to ${endDate.toLocaleDateString([], dateOptions)} (${calendarDays} calendar day${calendarDays === 1 ? '' : 's'} between readings).`
}

function expandDailyBuckets(data, series) {
  if (!data?.length || data.length < 2) return data || []

  const buckets = new Map(data.map((point) => [String(point.at).slice(0, 10), point]))
  const firstDay = new Date(`${String(data[0].at).slice(0, 10)}T00:00:00Z`).getTime()
  const lastDay = new Date(`${String(data[data.length - 1].at).slice(0, 10)}T00:00:00Z`).getTime()
  if (!Number.isFinite(firstDay) || !Number.isFinite(lastDay) || lastDay < firstDay) return data

  const complete = []
  for (let day = firstDay; day <= lastDay; day += 86400000) {
    const key = new Date(day).toISOString().slice(0, 10)
    complete.push(buckets.get(key) || { at: `${key}T00:00:00Z`, ...Object.fromEntries(series.map(({ key: seriesKey }) => [seriesKey, null])) })
  }
  return complete
}

function TrendGraph({ data, series, kind = 'count', interval = 'hour', periodLabel = 'last 24 hours', emptyMessage }) {
  if (!data?.length) return <div className="admin-chart-empty">{emptyMessage}</div>

  const chartData = interval === 'day' ? expandDailyBuckets(data, series) : data
  const width = 720
  const height = 250
  const pad = { top: 18, right: 20, bottom: 38, left: 50 }
  const plotWidth = width - pad.left - pad.right
  const plotHeight = height - pad.top - pad.bottom
  const values = chartData.flatMap((point) => series
    .map(({ key }) => point[key] == null ? NaN : Number(point[key]))
    .filter(Number.isFinite))
  let minimum = 0
  let maximum = Math.max(1, ...values)

  if (kind === 'percent' && values.length) {
    const observedMin = Math.min(...values)
    const observedMax = Math.max(...values)
    minimum = Math.max(0, Math.floor((observedMin - 1) / 5) * 5)
    maximum = Math.min(100, Math.ceil((observedMax + 1) / 5) * 5)
    if (maximum <= minimum) {
      minimum = Math.max(0, maximum - 5)
      maximum = Math.min(100, minimum + 5)
    }
  } else if (kind !== 'percent') {
    maximum = Math.max(1, Math.ceil(maximum / 5) * 5)
  }

  const xFor = (index) => pad.left + (chartData.length < 2 ? plotWidth / 2 : (index / (chartData.length - 1)) * plotWidth)
  const yFor = (value) => pad.top + plotHeight - ((Number(value ?? 0) - minimum) / (maximum - minimum || 1)) * plotHeight
  const ticks = kind === 'percent'
    ? [minimum, minimum + (maximum - minimum) / 2, maximum]
    : [0, Math.ceil(maximum / 2), maximum].filter((value, index, all) => all.indexOf(value) === index)
  const timeIndexes = [...new Set([0, Math.floor((chartData.length - 1) / 2), chartData.length - 1])]

  return (
    <div className="admin-chart-wrap">
      <svg className="admin-trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${series.map((item) => item.label).join(', ')} over the ${periodLabel}`} preserveAspectRatio="none">
        <title>{`Monitoring trend over the ${periodLabel}`}</title>
        {ticks.map((tick) => {
          const y = yFor(tick)
          return (
            <g key={`tick-${tick}`}>
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} className="admin-chart-gridline" />
              <text x={pad.left - 10} y={y + 4} textAnchor="end" className="admin-chart-axis-label">
                {kind === 'percent' ? `${Math.round(tick)}%` : Math.round(tick)}
              </text>
            </g>
          )
        })}
        {series.map((item) => {
          let segmentStarted = false
          const pathSegments = []
          chartData.forEach((point, index) => {
            const value = point[item.key]
            if (value == null || !Number.isFinite(Number(value))) {
              segmentStarted = false
              return
            }
            pathSegments.push(`${segmentStarted ? 'L' : 'M'} ${xFor(index)} ${yFor(value)}`)
            segmentStarted = true
          })
          return (
            <g key={item.key}>
              <path d={pathSegments.join(' ')} className="admin-chart-line" style={{ stroke: item.color }} />
              {chartData.map((point, index) => point[item.key] == null ? null : (
                <circle key={`${item.key}-${point.at}`} cx={xFor(index)} cy={yFor(point[item.key])} r="3.5" style={{ fill: item.color }}>
                  <title>{`${formatBucket(point.at, interval)} · ${item.label}: ${kind === 'percent' ? `${point[item.key]}%` : point[item.key]}`}</title>
                </circle>
              ))}
            </g>
          )
        })}
        {timeIndexes.map((index) => (
          <text key={`time-${index}`} x={xFor(index)} y={height - 10} textAnchor={index === 0 ? 'start' : index === chartData.length - 1 ? 'end' : 'middle'} className="admin-chart-axis-label">
            {formatBucket(chartData[index].at, interval)}
          </text>
        ))}
      </svg>
      <div className="admin-chart-legend">
        {series.map((item) => (
          <span key={item.key}><i style={{ background: item.color }} />{item.label}</span>
        ))}
      </div>
    </div>
  )
}

function HistogramGraph({ data, color = '#006194', emptyMessage = 'No readings are available for this distribution.' }) {
  if (!data?.length) return <div className="admin-chart-empty">{emptyMessage}</div>

  const width = 720
  const height = 270
  const pad = { top: 18, right: 18, bottom: 55, left: 50 }
  const plotWidth = width - pad.left - pad.right
  const plotHeight = height - pad.top - pad.bottom
  const maximum = Math.max(1, ...data.map((bin) => Number(bin.count || 0)))
  const ticks = [...new Set([0, Math.ceil(maximum / 2), maximum])]
  const slotWidth = plotWidth / data.length
  const barWidth = Math.max(2, slotWidth * 0.68)
  const yFor = (value) => pad.top + plotHeight - (value / maximum) * plotHeight

  return (
    <div className="admin-chart-wrap">
      <svg className="admin-histogram-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Distribution histogram" preserveAspectRatio="none">
        <title>Reading count by value range</title>
        {ticks.map((tick) => (
          <g key={`hist-tick-${tick}`}>
            <line x1={pad.left} y1={yFor(tick)} x2={width - pad.right} y2={yFor(tick)} className="admin-chart-gridline" />
            <text x={pad.left - 9} y={yFor(tick) + 4} textAnchor="end" className="admin-chart-axis-label">{tick.toLocaleString()}</text>
          </g>
        ))}
        {data.map((bin, index) => {
          const count = Number(bin.count || 0)
          const barHeight = (count / maximum) * plotHeight
          const x = pad.left + index * slotWidth + (slotWidth - barWidth) / 2
          return (
            <g key={`${bin.label}-${index}`}>
              <rect x={x} y={yFor(count)} width={barWidth} height={barHeight} rx="3" style={{ fill: color }}>
                <title>{`${bin.label}: ${count.toLocaleString()} readings`}</title>
              </rect>
              <text x={x + barWidth / 2} y={height - 23} textAnchor="middle" className="admin-chart-axis-label">{bin.label}</text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

function DailyStatusStackedGraph({ data, emptyMessage }) {
  if (!data?.length) return <div className="admin-chart-empty">{emptyMessage}</div>

  const series = [
    { key: 'up', label: 'Up', color: '#059669' },
    { key: 'down', label: 'Down', color: '#e11d48' },
    { key: 'unknown', label: 'Unknown', color: '#94a3b8' },
  ]
  const chartData = expandDailyBuckets(data, series)
  const width = 720
  const height = 250
  const pad = { top: 18, right: 20, bottom: 38, left: 50 }
  const plotWidth = width - pad.left - pad.right
  const plotHeight = height - pad.top - pad.bottom
  const maximum = Math.max(1, ...chartData.map((point) => series.reduce((total, item) => total + (Number(point[item.key]) || 0), 0)))
  const yFor = (value) => pad.top + plotHeight - (value / maximum) * plotHeight
  const ticks = [...new Set([0, Math.ceil(maximum / 2), maximum])]
  const slotWidth = plotWidth / chartData.length
  const barWidth = Math.max(2, Math.min(18, slotWidth * 0.7))
  const timeIndexes = [...new Set([0, Math.floor((chartData.length - 1) / 2), chartData.length - 1])]

  return (
    <div className="admin-chart-wrap">
      <svg className="admin-trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Daily monitor status counts, stacked by status" preserveAspectRatio="none">
        <title>Daily monitor status counts</title>
        {ticks.map((tick) => (
          <g key={`status-tick-${tick}`}>
            <line x1={pad.left} y1={yFor(tick)} x2={width - pad.right} y2={yFor(tick)} className="admin-chart-gridline" />
            <text x={pad.left - 9} y={yFor(tick) + 4} textAnchor="end" className="admin-chart-axis-label">{tick.toLocaleString()}</text>
          </g>
        ))}
        {chartData.map((point, index) => {
          if (point.up == null && point.down == null && point.unknown == null) return null
          let stacked = 0
          const x = pad.left + index * slotWidth + (slotWidth - barWidth) / 2
          return (
            <g key={`status-${point.at}`}>
              {series.map((item) => {
                const value = Number(point[item.key] || 0)
                const y = yFor(stacked + value)
                const segmentHeight = (value / maximum) * plotHeight
                stacked += value
                if (!value) return null
                return (
                  <rect key={item.key} x={x} y={y} width={barWidth} height={segmentHeight} style={{ fill: item.color }}>
                    <title>{`${formatBucket(point.at, 'day')} · ${item.label}: ${value.toLocaleString()}`}</title>
                  </rect>
                )
              })}
            </g>
          )
        })}
        {timeIndexes.map((index) => (
          <text key={`status-time-${index}`} x={pad.left + (chartData.length < 2 ? plotWidth / 2 : (index / (chartData.length - 1)) * plotWidth)} y={height - 10} textAnchor={index === 0 ? 'start' : index === chartData.length - 1 ? 'end' : 'middle'} className="admin-chart-axis-label">
            {formatBucket(chartData[index].at, 'day')}
          </text>
        ))}
      </svg>
      <div className="admin-chart-legend">
        {series.map((item) => <span key={item.key}><i style={{ background: item.color }} />{item.label}</span>)}
      </div>
    </div>
  )
}
function HorizontalBarGraph({ items, labelKey = 'label', valueKey = 'value', formatValue = (value) => Number(value).toLocaleString(), color = '#006194', emptyMessage = 'No history is available yet.' }) {
  if (!items?.length) return <div className="admin-chart-empty">{emptyMessage}</div>

  const maximum = Math.max(1, ...items.map((item) => Number(item[valueKey] || 0)))
  return (
    <div className="admin-bar-chart" role="img" aria-label="Horizontal comparison chart">
      <div className="admin-bar-chart-rows">
        {items.map((item, index) => {
          const value = Number(item[valueKey] || 0)
          const width = value > 0 ? Math.max(1.5, (value / maximum) * 100) : 0
          return (
            <div className="admin-bar-chart-row" key={item.id || item.key || `${item[labelKey]}-${index}`}>
              <div className="admin-bar-chart-meta"><span title={item[labelKey]}>{item[labelKey]}</span><strong>{formatValue(value, item)}</strong></div>
              <div className="admin-bar-chart-track" aria-hidden="true"><span style={{ width: `${width}%`, background: color }} /></div>
            </div>
          )
        })}
      </div>
      <div className="admin-bar-chart-axis"><span>0</span><span>{formatValue(maximum)}</span></div>
    </div>
  )
}

function AdminAccessPage({ onLogout }) {
  const [overview, setOverview] = useState(EMPTY_OVERVIEW)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [refreshedAt, setRefreshedAt] = useState(null)
  const [analysis, setAnalysis] = useState(EMPTY_ANALYSIS)
  const [analysisLoading, setAnalysisLoading] = useState(true)
  const [analysisRefreshing, setAnalysisRefreshing] = useState(false)
  const [analysisError, setAnalysisError] = useState('')

  const loadOverview = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true)
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/admin/overview`)
      const data = await readApiResponse(response)
      if (!response.ok) throw new Error(data.message || 'Unable to load the admin overview.')
      setOverview({
        accounts: data.accounts || EMPTY_OVERVIEW.accounts,
        dataSources: data.dataSources || EMPTY_OVERVIEW.dataSources,
        monitoring: data.monitoring || EMPTY_OVERVIEW.monitoring,
      })
      setError('')
      setRefreshedAt(new Date())
    } catch (loadError) {
      setError(loadError.message || 'The admin overview could not be loaded.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  const loadAnalysis = useCallback(async (manual = false) => {
    if (manual) setAnalysisRefreshing(true)
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/admin/analysis`)
      const data = await readApiResponse(response)
      if (!response.ok) throw new Error(data.message || 'Unable to load the 3-month analysis.')
      setAnalysis({ ...EMPTY_ANALYSIS, ...data })
      setAnalysisError('')
    } catch (loadError) {
      setAnalysisError(loadError.message || 'The 3-month analysis could not be loaded.')
    } finally {
      setAnalysisLoading(false)
      setAnalysisRefreshing(false)
    }
  }, [])

  useEffect(() => {
    loadOverview()
    const timer = window.setInterval(() => loadOverview(), 30000)
    return () => window.clearInterval(timer)
  }, [loadOverview])

  useEffect(() => {
    loadAnalysis()
    const timer = window.setInterval(() => loadAnalysis(), 5 * 60 * 1000)
    return () => window.clearInterval(timer)
  }, [loadAnalysis])

  const { accounts, dataSources, monitoring } = overview
  const { monitors } = monitoring
  const attention = monitors.down + monitors.unknown
  const upPercent = monitors.total ? (monitors.up / monitors.total) * 100 : 0
  const downPercent = monitors.total ? (monitors.down / monitors.total) * 100 : 0
  const providerMax = Math.max(1, ...dataSources.byProvider.map((provider) => provider.count))

  return (
    <div className="admin-overview-page">
      <aside className="admin-overview-sidebar">
        <div className="admin-overview-brand"><NexusLogo /></div>
        <p className="admin-sidebar-label">ADMINISTRATION</p>
        <nav aria-label="Admin navigation">
          <a className="admin-nav-item active" href="/admin" aria-current="page">
            <span className="admin-nav-symbol" aria-hidden="true">◉</span>
            Live overview
          </a>
        </nav>
        <div className="admin-sidebar-bottom">
          <span className="admin-role-pill"><span /> Administrator</span>
        </div>
      </aside>

      <main className="admin-overview-main">
        <header className="admin-overview-topbar">
          <div>
            <span className="admin-topbar-kicker">NEXUS CONTROL CENTER</span>
            <strong>Live overview</strong>
          </div>
          <button className="admin-signout-button" type="button" onClick={onLogout}>Sign out</button>
        </header>

        <section className="admin-overview-content">
          <div className="admin-page-heading">
            <div>
              <p className="admin-page-eyebrow">PLATFORM HEALTH</p>
              <h1>Your systems, at a glance.</h1>
              <p className="admin-page-description">A live view of Nexus accounts, connections, and monitoring health.</p>
            </div>
            <div className="admin-heading-actions">
              <span className="admin-live-indicator"><span /> Live · refreshes every 30 seconds</span>
              <button className="admin-refresh-button" type="button" onClick={() => loadOverview(true)} disabled={refreshing}>
                <span aria-hidden="true">↻</span> {refreshing ? 'Refreshing…' : 'Refresh'}
              </button>
            </div>
          </div>

          {error && <div className="admin-overview-error" role="alert">{error}</div>}

          <div className="admin-stat-grid">
            <article className="admin-stat-card">
              <div className="admin-stat-icon violet" aria-hidden="true">◎</div>
              <span className="admin-stat-label">Accounts</span>
              <strong>{loading ? '—' : accounts.total}</strong>
              <span className="admin-stat-caption">{accounts.admins} administrator{accounts.admins === 1 ? '' : 's'}</span>
            </article>
            <article className="admin-stat-card">
              <div className="admin-stat-icon blue" aria-hidden="true">↗</div>
              <span className="admin-stat-label">Data sources</span>
              <strong>{loading ? '—' : dataSources.total}</strong>
              <span className="admin-stat-caption">Across all accounts</span>
            </article>
            <article className="admin-stat-card">
              <div className="admin-stat-icon green" aria-hidden="true">✓</div>
              <span className="admin-stat-label">Monitors up</span>
              <strong>{loading ? '—' : monitors.up}</strong>
              <span className="admin-stat-caption">of {monitors.total} Site24x7 monitors</span>
            </article>
            <article className="admin-stat-card">
              <div className={`admin-stat-icon ${attention ? 'amber' : 'green'}`} aria-hidden="true">!</div>
              <span className="admin-stat-label">Needs attention</span>
              <strong className={attention ? 'admin-stat-attention' : ''}>{loading ? '—' : attention}</strong>
              <span className="admin-stat-caption">Down or unknown monitors</span>
            </article>
          </div>

          <div className="admin-chart-grid">
            <section className="admin-panel admin-chart-panel">
              <div className="admin-panel-heading">
                <div>
                  <p className="admin-page-eyebrow">LAST 24 HOURS</p>
                  <h2>Availability trend</h2>
                  <p className="admin-chart-subtitle">Hourly average across Site24x7 monitors</p>
                </div>
              </div>
              <TrendGraph
                data={monitoring.history?.availability || []}
                series={[{ key: 'value', label: 'Availability', color: '#006194' }]}
                kind="percent"
                emptyMessage="No availability history has been stored in the last 24 hours yet."
              />
            </section>
            <section className="admin-panel admin-chart-panel">
              <div className="admin-panel-heading">
                <div>
                  <p className="admin-page-eyebrow">LAST 24 HOURS</p>
                  <h2>Monitor status trend</h2>
                  <p className="admin-chart-subtitle">Latest status per monitor in each hour</p>
                </div>
              </div>
              <TrendGraph
                data={monitoring.history?.health || []}
                series={[
                  { key: 'up', label: 'Up', color: '#059669' },
                  { key: 'down', label: 'Down', color: '#e11d48' },
                  { key: 'unknown', label: 'Unknown', color: '#94a3b8' },
                ]}
                emptyMessage="No monitor history has been stored in the last 24 hours yet."
              />
            </section>
          </div>


          <section className="admin-analysis-section">
            <div className="admin-analysis-heading">
              <div>
                <p className="admin-page-eyebrow">HISTORICAL REVIEW</p>
                <h2>3-month analysis</h2>
                <p>{analysisLoading ? 'Checking stored history…' : formatAnalysisCoverage(analysis.summary) || 'No telemetry has been stored within the last three months yet. Charts will appear as data is collected.'}</p>
              </div>
              <button className="admin-refresh-button" type="button" onClick={() => loadAnalysis(true)} disabled={analysisRefreshing}>
                <span aria-hidden="true">↻</span> {analysisRefreshing ? 'Refreshing…' : 'Refresh analysis'}
              </button>
            </div>

            {analysisError && <div className="admin-overview-error" role="alert">{analysisError}</div>}

            <div className="admin-chart-grid admin-history-chart-grid">
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SITE24X7 · DAILY</p><h2>Availability trend</h2><p className="admin-chart-subtitle">Daily average, minimum, and maximum availability (%)</p></div></div>
                <TrendGraph
                  data={analysis.daily.availability}
                  series={[{ key: 'average', label: 'Daily average', color: '#006194' }, { key: 'minimum', label: 'Daily minimum', color: '#d89051' }, { key: 'maximum', label: 'Daily maximum', color: '#287daf' }]}
                  kind="percent"
                  interval="day"
                  periodLabel="the available history within the last three months"
                  emptyMessage="No availability history in the last three months."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SITE24X7 · DISTRIBUTION</p><h2>Availability distribution</h2><p className="admin-chart-subtitle">How often stored availability readings fall into each range</p></div></div>
                <HistogramGraph
                  data={analysis.distributions.availability}
                  color="#006194"
                  emptyMessage="No availability readings are stored yet."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SITE24X7 · DAILY</p><h2>Monitor status by day</h2><p className="admin-chart-subtitle">Daily monitor counts, stacked by status</p></div></div>
                <DailyStatusStackedGraph
                  data={analysis.daily.health}
                  emptyMessage="No monitor status history in the last three months."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SITE24X7 · DAILY</p><h2>Response time</h2><p className="admin-chart-subtitle">Daily average response time in milliseconds</p></div></div>
                <TrendGraph
                  data={analysis.daily.responseTime}
                  series={[{ key: 'averageMs', label: 'Average response', color: '#287daf' }]}
                  interval="day"
                  periodLabel="the available history within the last three months"
                  emptyMessage="No response-time history in the last three months."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SITE24X7 · DISTRIBUTION</p><h2>Response-time distribution</h2><p className="admin-chart-subtitle">Reading frequency across response-time ranges (ms)</p></div></div>
                <HistogramGraph
                  data={analysis.distributions.responseTime}
                  color="#287daf"
                  emptyMessage="No response-time readings are stored yet."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">COLLECTED DATA</p><h2>Readings by metric</h2><p className="admin-chart-subtitle">Stored readings grouped by metric type</p></div></div>
                <HorizontalBarGraph
                  items={analysis.metricTypes.map((metric) => ({ key: `${metric.name}-${metric.unit}`, label: `${metric.name} · ${metric.unit}`, value: metric.readings }))}
                  emptyMessage="No metric history is available yet."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">ALL PROVIDERS</p><h2>Readings by source</h2><p className="admin-chart-subtitle">Stored telemetry volume per configured source</p></div></div>
                <HorizontalBarGraph
                  items={analysis.sources.filter((source) => source.hasTelemetry).map((source) => ({ id: source.id, label: `${source.name} · ${source.provider}`, value: source.metricReadings }))}
                  emptyMessage="No data source telemetry has been stored yet."
                />
                {analysis.sources.some((source) => !source.hasTelemetry) && <p className="admin-chart-footnote">Some configured sources have no collected telemetry yet, so they are omitted from this comparison.</p>}
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">SOURCE HEALTH</p><h2>Availability by source</h2><p className="admin-chart-subtitle">Availability calculated from stored monitor status checks</p></div></div>
                <HorizontalBarGraph
                  items={analysis.sources.filter((source) => source.availability != null).map((source) => ({ id: source.id, label: `${source.name} · ${source.provider}`, value: source.availability }))}
                  formatValue={(value) => `${value}%`}
                  color="#059669"
                  emptyMessage="No source availability history is available yet."
                />
              </section>
              <section className="admin-panel admin-chart-panel">
                <div className="admin-panel-heading"><div><p className="admin-page-eyebrow">FOLLOW UP</p><h2>Highest down-check rates</h2><p className="admin-chart-subtitle">Monitors with the largest share of recorded down checks</p></div></div>
                <HorizontalBarGraph
                  items={analysis.topDownMonitors.map((monitor) => ({ key: `${monitor.source}-${monitor.monitorId}`, label: `${monitor.host} · ${monitor.source}`, value: monitor.downPercent }))}
                  formatValue={(value) => `${value}%`}
                  color="#e11d48"
                  emptyMessage="No down readings were stored in this period."
                />
              </section>
            </div>

            <p className="admin-analysis-note">
              Charts cover only the data Nexus has stored within the last three months. Missing days appear as gaps, not zero readings. Site24x7 currently supplies monitor history; other providers will appear as Nexus collects their telemetry. Down-check rates use recorded status checks, not inferred outage duration.
            </p>
          </section>

          <div className="admin-overview-panels">
            <section className="admin-panel admin-health-panel">
              <div className="admin-panel-heading">
                <div>
                  <p className="admin-page-eyebrow">LIVE MONITORING</p>
                  <h2>Monitor health</h2>
                </div>
                <span className="admin-panel-total">{monitors.total} total</span>
              </div>
              <div className="admin-health-meter" aria-label={`${monitors.up} up, ${monitors.down} down, ${monitors.unknown} unknown`}>
                <span className="health-meter-up" style={{ width: `${upPercent}%` }} />
                <span className="health-meter-down" style={{ width: `${downPercent}%` }} />
              </div>
              <div className="admin-health-legend">
                <span><i className="legend-dot up" /> Up <strong>{monitors.up}</strong></span>
                <span><i className="legend-dot down" /> Down <strong>{monitors.down}</strong></span>
                <span><i className="legend-dot unknown" /> Unknown <strong>{monitors.unknown}</strong></span>
              </div>
              <div className="admin-health-footer">
                <div>
                  <span>Average availability</span>
                  <strong>{monitoring.availability == null ? '—' : `${monitoring.availability}%`}</strong>
                </div>
                <div className="admin-sync-time">
                  <span>Last monitor sync</span>
                  <strong>{formatDate(monitoring.lastSyncedAt)}</strong>
                </div>
              </div>
            </section>

            <section className="admin-panel admin-provider-panel">
              <div className="admin-panel-heading">
                <div>
                  <p className="admin-page-eyebrow">INTEGRATIONS</p>
                  <h2>Connected providers</h2>
                </div>
                <span className="admin-panel-total">{dataSources.total} sources</span>
              </div>
              {dataSources.byProvider.length ? (
                <div className="admin-provider-list">
                  {dataSources.byProvider.map((provider) => (
                    <div className="admin-provider-row" key={provider.name}>
                      <div className="admin-provider-meta"><span>{provider.name}</span><strong>{provider.count}</strong></div>
                      <div className="admin-provider-track"><span style={{ width: `${(provider.count / providerMax) * 100}%` }} /></div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="admin-panel-empty">No data sources have been connected yet.</div>
              )}
            </section>
          </div>

          <section className="admin-panel admin-recent-panel">
            <div className="admin-panel-heading admin-recent-heading">
              <div>
                <p className="admin-page-eyebrow">ACROSS NEXUS</p>
                <h2>Recently updated data sources</h2>
              </div>
              <span className="admin-panel-total">Latest {dataSources.recent.length}</span>
            </div>
            {dataSources.recent.length ? (
              <div className="admin-table-scroll">
                <table className="admin-source-table">
                  <thead><tr><th>Data source</th><th>Provider</th><th>Account</th><th>Last updated</th></tr></thead>
                  <tbody>
                    {dataSources.recent.map((source, index) => (
                      <tr key={`${source.name}-${source.updatedAt}-${index}`}>
                        <td><span className="admin-source-mark">{source.name?.charAt(0)?.toUpperCase() || 'D'}</span><strong>{source.name}</strong></td>
                        <td><span className="admin-provider-tag">{source.provider}</span></td>
                        <td>{source.owner}</td>
                        <td>{formatDate(source.updatedAt)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="admin-panel-empty">When users connect data sources, they’ll appear here.</div>
            )}
          </section>

          <footer className="admin-overview-footer">
            <span>Only administrator accounts can view this overview.</span>
            <span>{refreshedAt ? `Updated ${refreshedAt.toLocaleTimeString()}` : 'Waiting for first update'}</span>
          </footer>
        </section>
      </main>
    </div>
  )
}

export default AdminAccessPage
