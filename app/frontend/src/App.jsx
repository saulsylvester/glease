import React, { useEffect, useState } from 'react'
import { apiGet, apiPost, setToken } from './api'

const SOURCES = [
  {
    key: 'slack',
    label: 'Slack',
    fields: [
      { name: 'token', label: 'Bot token', type: 'password' },
      { name: 'channels', label: 'Channels (comma-separated IDs)', type: 'text' },
    ],
  },
  {
    key: 'github',
    label: 'GitHub',
    fields: [
      { name: 'token', label: 'Personal token', type: 'password' },
      { name: 'repos', label: 'Repos owner/name', type: 'text' },
    ],
  },
  {
    key: 'jira',
    label: 'Jira',
    fields: [
      { name: 'base_url', label: 'Base URL', type: 'text' },
      { name: 'email', label: 'Email', type: 'text' },
      { name: 'token', label: 'API token', type: 'password' },
      { name: 'jql', label: 'JQL (optional)', type: 'text' },
    ],
  },
]

const SourceCard = ({ source, status, creds, onValidate, onSync, onChange }) => (
  <section className="card">
    <h3>{source.label}</h3>
    <p>
      Enabled: {status?.is_enabled ? 'Yes' : 'No'} · Valid: {status?.valid ? 'Yes' : 'No'}
      {status?.validation_error ? ` · ${status.validation_error}` : ''}
    </p>
    {source.fields.map((field) => (
      <label key={field.name}>
        {field.label}
        <input
          type={field.type}
          value={creds[field.name] || ''}
          onChange={(e) => onChange(source.key, field.name, e.target.value)}
        />
      </label>
    ))}
    <div className="row">
      <button onClick={() => onValidate(source.key)}>Validate</button>
      <button onClick={() => onSync(source.key)}>Sync now</button>
    </div>
  </section>
)

const ResultItem = ({ item }) => (
  <article className="result card">
    <div className="row between">
      <strong>{item.title || `${item.source} ${item.source_type}`}</strong>
      <span className={`pill ${item.source}`}>{item.source}</span>
    </div>
    <p>{item.snippet || (item.body || '').slice(0, 250)}</p>
    <div className="row small">
      <span>{item.source_type}</span>
      <span>{item.author || 'unknown'}</span>
      <span>{item.channel_or_repo || ''}</span>
    </div>
    {item.url ? (
      <a href={item.url} target="_blank" rel="noreferrer">
        open source
      </a>
    ) : null}
  </article>
)

export default function App() {
  const [query, setQueryText] = useState('')
  const [source, setSource] = useState('')
  const [author, setAuthor] = useState('')
  const [repo, setRepo] = useState('')
  const [state, setStateVal] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [limit, setLimit] = useState(25)
  const [results, setResults] = useState([])
  const [sources, setSources] = useState([])
  const [creds, setCreds] = useState({})
  const [tokenValue, setTokenValue] = useState(localStorage.getItem('glean_api_token') || '')

  useEffect(() => {
    refreshSources()
  }, [])

  async function refreshSources() {
    try {
      const rows = await apiGet('/api/sources')
      setSources(rows)
    } catch (error) {
      alert(`Cannot load sources: ${error.message}`)
    }
  }

  async function doSearch(e) {
    e.preventDefault()
    const params = new URLSearchParams()
    if (query) params.set('q', query)
    if (source) params.set('source', source)
    if (author) params.set('author', author)
    if (repo) params.set('channel_or_repo', repo)
    if (state) params.set('type', state)
    if (from) params.set('from_date', from)
    if (to) params.set('to_date', to)
    params.set('limit', String(limit))

    const data = await apiGet(`/api/search?${params.toString()}`)
    setResults(data.items || [])
  }

  async function onValidate(name) {
    await apiPost(`/api/sources/${name}/validate`, { credentials: creds[name] || {} })
    await refreshSources()
  }

  async function onSync(name) {
    await apiPost(`/api/sources/${name}/sync`, {})
    alert('Sync requested')
  }

  function onChangeCred(name, key, value) {
    setCreds((prev) => ({
      ...prev,
      [name]: {
        ...(prev[name] || {}),
        [key]: value,
      },
    }))
  }

  async function onSaveToken() {
    if (!tokenValue) {
      alert('Please paste API token or leave blank if auth is disabled')
      return
    }
    try {
      await apiPost('/api/auth/login', { token: tokenValue })
      setToken(tokenValue)
      alert('Token accepted')
      await refreshSources()
    } catch (error) {
      alert(`Token rejected: ${error.message}`)
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>Personal Glean Replacement</h1>
        <p>Search Slack, GitHub, and Jira from one query box.</p>
      </header>

      <section className="card">
        <label>
          API token
          <input type="password" value={tokenValue} onChange={(e) => setTokenValue(e.target.value)} />
        </label>
        <button onClick={onSaveToken}>Save token</button>
      </section>

      <form className="card" onSubmit={doSearch}>
        <div className="grid">
          <label>
            Search query
            <input value={query} onChange={(e) => setQueryText(e.target.value)} />
          </label>
          <label>
            Source
            <select value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="">All</option>
              <option value="slack">Slack</option>
              <option value="github">GitHub</option>
              <option value="jira">Jira</option>
            </select>
          </label>
          <label>
            Author
            <input value={author} onChange={(e) => setAuthor(e.target.value)} />
          </label>
          <label>
            Channel / Repo / Project
            <input value={repo} onChange={(e) => setRepo(e.target.value)} />
          </label>
          <label>
            Source type / state
            <input value={state} onChange={(e) => setStateVal(e.target.value)} />
          </label>
          <label>
            From date
            <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          </label>
          <label>
            To date
            <input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
          </label>
          <label>
            Limit
            <input
              type="number"
              min={1}
              max={100}
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value || 25))}
            />
          </label>
        </div>
        <button type="submit">Search</button>
      </form>

      <section>
        <h2>Sources</h2>
        <div className="source-grid">
          {SOURCES.map((sourceDef) => (
            <SourceCard
              key={sourceDef.key}
              source={sourceDef}
              status={sources.find((s) => s.source === sourceDef.key)}
              creds={creds[sourceDef.key] || {}}
              onValidate={onValidate}
              onSync={onSync}
              onChange={onChangeCred}
            />
          ))}
        </div>
      </section>

      <section>
        <h2>Results ({results.length})</h2>
        {results.map((result) => (
          <ResultItem key={result.id} item={result} />
        ))}
      </section>
    </div>
  )
}
