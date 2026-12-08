
import React, { useState, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const CATEGORIES = ['Network', 'Hardware', 'Software', 'Access', 'Email'];
const PRIORITIES = ['Critical', 'High', 'Medium', 'Low'];
const STATUSES = ['Open', 'In Progress', 'Resolved', 'Closed'];

const API_URL = 'http://127.0.0.1:8000';

async function request(path, method = 'GET', body, token) {
  const response = await fetch(API_URL + path, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: 'Bearer ' + token } : {})
    },
    ...(body ? { body: JSON.stringify(body) } : {})
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : JSON.stringify(data.detail)
    );
  }

  return data;
}

function readForm(event) {
  return Object.fromEntries(new FormData(event.currentTarget));
}

function Tag({ value }) {
  return (
    <span className={'tag ' + String(value).toLowerCase().replace(/\s+/g, '-')}>
      {value}
    </span>
  );
}

function Login({ onLogin, error, busy }) {
  return (
    <div className="login-screen">
      <main className="login">
        <div className="brand-icon">RH</div>
        <h1>ResolveHub</h1>
        <p>Intelligent IT service desk</p>
        <form onSubmit={event => {
          event.preventDefault();
          onLogin(readForm(event));
        }}>
          <label>
            Email address
            <input name="email" type="email"
              placeholder="you@company.com" required />
          </label>
          <label>
            Password
            <input name="password" type="password"
              placeholder="Enter your password" required />
          </label>
          <button disabled={busy}>
            {busy ? 'Signing in...' : 'Sign in'}
          </button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
        <small>IT Service Management Platform</small>
      </main>
    </div>
  );
}

function Dashboard({ stats, tickets, onNavigate }) {
  const cards = [
    ['total', 'Total tickets'],
    ['active', 'Active tickets'],
    ['resolved', 'Resolved'],
    ['at_risk', 'At risk'],
    ['breached', 'Breached']
  ];

  return (
    <>
      <h1>Service desk overview</h1>
      <p className="subtitle">
        Monitor tickets, incidents and SLA performance.
      </p>

      <div className="stats">
        {cards.map(([key, label]) => (
          <article className={'stat-card ' + key} key={key}>
            <small>{label}</small>
            <h2>{stats[key] ?? stats[label.toLowerCase()] ??
              (key === 'at_risk' ? stats['at risk'] : undefined) ?? 0}</h2>
          </article>
        ))}
      </div>

      <section>
        <div className="section-heading">
          <h2>Recent tickets</h2>
          <button onClick={() => onNavigate('Tickets')}>
            View all tickets
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Issue</th>
                <th>Priority</th>
                <th>Status</th>
                <th>SLA</th>
              </tr>
            </thead>
            <tbody>
              {tickets.slice(0, 5).map(ticket => (
                <tr key={ticket.id}>
                  <td>#{ticket.id}</td>
                  <td>{ticket.title}</td>
                  <td><Tag value={ticket.priority} /></td>
                  <td><Tag value={ticket.status} /></td>
                  <td><Tag value={ticket.sla} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {!tickets.length && <p>No tickets available.</p>}
        </div>
      </section>
    </>
  );
}

function NewTicket({ onCreate, busy }) {
  return (
    <>
      <h1>Report an issue</h1>
      <p className="subtitle">Submit a new IT support request.</p>
      <section>
        <form onSubmit={event => {
          event.preventDefault();
          onCreate(readForm(event), event.currentTarget);
        }}>
          <label>
            Issue title
            <input name="title" minLength={3}
              placeholder="Brief summary of the issue" required />
          </label>
          <label>
            Description
            <textarea name="description" minLength={5}
              placeholder="Describe the issue in detail" required />
          </label>
          <div className="form-grid">
            <label>
              Category
              <select name="category">
                {CATEGORIES.map(value =>
                  <option key={value}>{value}</option>
                )}
              </select>
            </label>
            <label>
              Priority
              <select name="priority" defaultValue="Medium">
                {PRIORITIES.map(value =>
                  <option key={value}>{value}</option>
                )}
              </select>
            </label>
          </div>
          <button disabled={busy}>Create ticket</button>
        </form>
      </section>
    </>
  );
}

function RecommendationPanel({ data, ticket, incidents, onJoin, busy }) {
  const active = data.active_duplicates || [];
  const current = data.active_incidents || [];
  const history = data.historical_incidents || [];
  const eligible = !ticket.incident_id && ['Open', 'In Progress'].includes(ticket.status);
  const score = item => `${Math.round(item.score * 100)}% similarity`;
  return (
    <div className="duplicate-result">
      <strong>Intelligent recommendations</strong>
      {data.possible_recurring_issue && (
        <p role="status"><strong>Possible recurring issue:</strong> review related historical incidents.</p>
      )}
      <h4>Active duplicate tickets</h4>
      {active.length ? active.map(item => (
        <p key={item.ticket_id}>Ticket #{item.ticket_id}: {score(item)}</p>
      )) : <p>No active duplicate tickets found.</p>}
      <h4>Active incidents</h4>
      {current.length ? current.map(item => (
        <div key={item.incident_id}>
          <p>Incident #{item.incident_id}: {item.title} · {score(item)}</p>
          <small>Matched tickets: {(item.matched_ticket_ids || []).join(', ')}</small>
          {eligible && incidents.some(i => i.id === item.incident_id && i.status === 'Open') && (
            <div className="line">
              <button disabled={busy} onClick={() => onJoin(item.incident_id, ticket.id)}>
                Join existing incident
              </button>
            </div>
          )}
        </div>
      )) : <p>No matching active incidents found.</p>}
      <h4>Historical incidents</h4>
      {history.length ? history.map(item => (
        <div key={item.incident_id}>
          <p>Incident #{item.incident_id}: {item.title} · {score(item)} · {item.status}</p>
          <small>Matched tickets: {(item.matched_ticket_ids || []).join(', ')} · Reference only</small>
        </div>
      )) : <p>No matching historical incidents found.</p>}
    </div>
  );
}

function TicketCard({
  ticket, role, technicians, selected, onSelect,
  duplicates, onDuplicates, onStatus, onAssign, busy,
  recommendations, incidents, onRecommendations, onJoin
}) {
  const t = ticket;
  const transitions = {
    Open: ['In Progress'],
    'In Progress': ['Resolved'],
    Resolved: ['Closed', 'In Progress']
  };

  return (
    <article className="ticket">
      <div className="line">
        {role === 'admin' && !t.incident_id &&
          ['Open', 'In Progress'].includes(t.status) && (
            <input type="checkbox"
              aria-label={'Select ticket ' + t.id}
              checked={selected.includes(t.id)}
              onChange={event => onSelect(t.id, event.target.checked)}
            />
          )}
        <strong>#{t.id} {t.title}</strong>
        <Tag value={t.status} />
        <Tag value={t.sla} />
        <Tag value={t.priority} />
      </div>

      <p>{t.description}</p>

      <small>
        {t.category} · Technician #{t.assignee ?? 'Unassigned'}
        {' · Due ' + new Date(t.due + 'Z').toLocaleString()}
        {t.incident_id ? ` · Incident #${t.incident_id}` : ''}
      </small>

      {role !== 'employee' && (
        <div className="line">
          {!t.incident_id &&
            (transitions[t.status] || []).map(status => (
              <button key={status} disabled={busy}
                onClick={() => onStatus(t.id, status)}>
                {status}
              </button>
            ))}

          <button className="secondary" disabled={busy}
            onClick={() => role === 'admin' ? onRecommendations(t.id) : onDuplicates(t.id)}>
            {role === 'admin' ? 'Find recommendations' : 'Find duplicates'}
          </button>

          {role === 'admin' && (
            <select aria-label="Assign technician"
              value={t.assignee ?? ''} disabled={busy}
              onChange={event => onAssign(t.id, Number(event.target.value))}>
              <option value="" disabled>Assign technician</option>
              {technicians.map(user => (
                <option key={user.id} value={user.id}>
                  {user.email}
                </option>
              ))}
            </select>
          )}
        </div>
      )}

      {role === 'admin' && recommendations[t.id] && (
        <RecommendationPanel data={recommendations[t.id]} ticket={t}
          incidents={incidents} onJoin={onJoin} busy={busy} />
      )}

      {duplicates[t.id] && (
        <div className="duplicate-result">
          <strong>Duplicate analysis</strong>
          <p>
            {duplicates[t.id].length
              ? duplicates[t.id].map(d =>
                  `Ticket #${d.ticket_id}: ${Math.round(d.score * 100)}% similarity`
                ).join(' · ')
              : 'No potential duplicates'}
          </p>
        </div>
      )}
    </article>
  );
}

function TicketsPage(props) {
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [priority, setPriority] = useState('');
  const [status, setStatus] = useState('');

  const filtered = props.tickets.filter(t =>
    `${t.id} ${t.title} ${t.description}`.toLowerCase()
      .includes(search.toLowerCase()) &&
    (!category || t.category === category) &&
    (!priority || t.priority === priority) &&
    (!status || t.status === status)
  );

  return (
    <>
      <div className="section-heading">
        <h1>Tickets</h1>
        <button disabled={props.busy} onClick={props.onRefresh}>
          Refresh
        </button>
      </div>

      <section>
        <div className="filters">
          <input placeholder="Search tickets..."
            aria-label="Search tickets"
            value={search}
            onChange={event => setSearch(event.target.value)} />

          {[
            ['Category', category, setCategory, CATEGORIES],
            ['Priority', priority, setPriority, PRIORITIES],
            ['Status', status, setStatus, STATUSES]
          ].map(([label, value, setter, options]) => (
            <select key={label} aria-label={label}
              value={value}
              onChange={event => setter(event.target.value)}>
              <option value="">All {label.toLowerCase()}</option>
              {options.map(option =>
                <option key={option}>{option}</option>
              )}
            </select>
          ))}
        </div>

        <small>Showing {filtered.length} of {props.tickets.length} tickets</small>

        {props.role === 'admin' && (
          <form className="line incident-form" onSubmit={event => {
            event.preventDefault();
            props.onGroup(readForm(event).title);
          }}>
            <input name="title" placeholder="Shared incident title" required />
            <button disabled={props.selected.length < 2 || props.busy}>
              Group {props.selected.length} selected
            </button>
            <button type="button" className="secondary"
              onClick={props.onClearSelection}>
              Clear selection
            </button>
          </form>
        )}

        {filtered.map(ticket => (
          <TicketCard key={ticket.id} ticket={ticket} {...props} />
        ))}

        {!filtered.length && <p>No matching tickets found.</p>}
      </section>
    </>
  );
}

function IncidentsPage({ incidents, onResolve, busy }) {
  return (
    <>
      <h1>Incidents</h1>
      <p className="subtitle">Manage related tickets as shared incidents.</p>
      <section>
        {incidents.map(incident => (
          <article className="ticket" key={incident.id}>
            <div className="line">
              <strong>#{incident.id} {incident.title}</strong>
              <Tag value={incident.status} />
            </div>
            <p>{incident.tickets} linked tickets</p>
            {incident.status === 'Open' && (
              <button disabled={busy} onClick={() => onResolve(incident.id)}>
                Resolve incident
              </button>
            )}
          </article>
        ))}
        {!incidents.length && <p>No incidents available.</p>}
      </section>
    </>
  );
}

function TechniciansPage({ technicians, tickets }) {
  return (
    <>
      <h1>Technicians</h1>
      <p className="subtitle">View support staff and assigned workload.</p>
      <div className="technician-grid">
        {technicians.map(user => (
          <article key={user.id}>
            <div className="brand-icon">
              {user.email.charAt(0).toUpperCase()}
            </div>
            <h3>{user.email}</h3>
            <small>Technician #{user.id}</small>
            <p>Active tickets: {
              tickets.filter(t => t.assignee === user.id &&
                ['Open', 'In Progress'].includes(t.status)).length
            }</p>
          </article>
        ))}
      </div>
    </>
  );
}

function App() {
  const [auth, setAuth] = useState(null);
  const [page, setPage] = useState('Dashboard');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [tickets, setTickets] = useState([]);
  const [stats, setStats] = useState({});
  const [incidents, setIncidents] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [selected, setSelected] = useState([]);
  const [duplicates, setDuplicates] = useState({});
  const [recommendations, setRecommendations] = useState({});

  const api = (path, method, body) =>
    request(path, method, body, auth?.token);

  async function refresh() {
    const [ticketData, dashboardData] = await Promise.all([
      api('/tickets'), api('/dashboard')
    ]);

    setTickets(ticketData);
    setStats(dashboardData);

    if (auth.role === 'admin') {
      const [incidentData, technicianData] = await Promise.all([
        api('/incidents'), api('/technicians')
      ]);
      setIncidents(incidentData);
      setTechnicians(technicianData);
    }
  }

  async function act(fn, message = '') {
    setError('');
    setSuccess('');
    setBusy(true);
    try {
      await fn();
      setSuccess(message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!auth) return;

    act(refresh);

    const timer = setInterval(() => {
      refresh().catch(err => setError(err.message));
    }, 30000);

    return () => clearInterval(timer);
  }, [auth]);

  function signOut() {
    setAuth(null);
    setPage('Dashboard');
    setTickets([]);
    setStats({});
    setIncidents([]);
    setTechnicians([]);
    setSelected([]);
    setDuplicates({});
    setRecommendations({});
    setError('');
    setSuccess('');
  }

  if (!auth) {
    return <Login error={error} busy={busy}
      onLogin={data => act(async () => {
        setAuth(await request('/login', 'POST', data));
      })} />;
  }

  const navigation = [
    'Dashboard', 'Tickets', 'Report an issue',
    ...(auth.role === 'admin' ? ['Incidents', 'Technicians'] : [])
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">RH</div>
          <div>
            <strong>ResolveHub</strong>
            <small>IT Service Management</small>
          </div>
        </div>

        <nav>
          {navigation.map(item => (
            <button key={item}
              className={page === item ? 'nav-active' : ''}
              onClick={() => {
                setPage(item);
                setError('');
                setSuccess('');
              }}>
              {item}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <strong>{auth.role.toUpperCase()}</strong>
          <small>Service desk workspace</small>
          <button disabled={busy} onClick={signOut}>Sign out</button>
        </div>
      </aside>

      <div className="workspace">
        <header>
          <span>Service desk / {page}</span>
          <button onClick={() => setPage('Report an issue')}>
            + New ticket
          </button>
        </header>

        <main>
          {error && <p className="error" role="alert">{error}</p>}
          {success && <p className="success" role="status">{success}</p>}
          {busy && <p className="loading" role="status">Processing...</p>}

          {page === 'Dashboard' && (
            <Dashboard stats={stats} tickets={tickets}
              onNavigate={setPage} />
          )}

          {page === 'Report an issue' && (
            <NewTicket busy={busy}
              onCreate={(data, form) => act(async () => {
                await api('/tickets', 'POST', data);
                setRecommendations({});
                setDuplicates({});
                form.reset();
                await refresh();
                setPage('Tickets');
              }, 'Ticket created successfully.')} />
          )}

          {page === 'Tickets' && (
            <TicketsPage
              tickets={tickets}
              role={auth.role}
              technicians={technicians}
              selected={selected}
              duplicates={duplicates}
              recommendations={recommendations}
              incidents={incidents}
              onRecommendations={id => act(async () => {
                const data = await api(`/tickets/${id}/recommendations`);
                setRecommendations(old => ({ ...old, [id]: data }));
              })}
              onJoin={(incidentId, ticketId) => act(async () => {
                await api(`/incidents/${incidentId}/tickets?ticket_id=${ticketId}`, 'POST');
                setSelected(old => old.filter(id => id !== ticketId));
                setRecommendations({});
                setDuplicates({});
                await refresh();
              }, `Ticket #${ticketId} successfully added to incident #${incidentId}.`)}
              busy={busy}
              onRefresh={() => act(refresh)}
              onClearSelection={() => setSelected([])}
              onSelect={(id, checked) => setSelected(old =>
                checked ? [...old, id] : old.filter(i => i !== id)
              )}
              onGroup={title => act(async () => {
                await api('/incidents', 'POST', {
                  title, ticket_ids: selected
                });
                setRecommendations({});
                setDuplicates({});
                setSelected([]);
                await refresh();
              }, 'Incident created successfully.')}
              onStatus={(id, status) => act(async () => {
                await api(`/tickets/${id}/status`, 'PATCH', { status });
                setRecommendations({});
                setDuplicates({});
                await refresh();
              }, 'Ticket status updated.')}
              onAssign={(id, user_id) => act(async () => {
                await api(`/tickets/${id}/assign`, 'POST', { user_id });
                await refresh();
              }, 'Technician assigned successfully.')}
              onDuplicates={id => act(async () => {
                const data = await api(`/tickets/${id}/duplicates`);
                setDuplicates(old => ({ ...old, [id]: data }));
              })}
            />
          )}

          {page === 'Incidents' && auth.role === 'admin' && (
            <IncidentsPage incidents={incidents} busy={busy}
              onResolve={id => act(async () => {
                await api(`/incidents/${id}/resolve`, 'POST');
                setRecommendations({});
                setDuplicates({});
                await refresh();
              }, 'Incident resolved successfully.')} />
          )}

          {page === 'Technicians' && auth.role === 'admin' && (
            <TechniciansPage technicians={technicians} tickets={tickets} />
          )}
        </main>
      </div>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
