import { useEffect, useState } from 'react'
import { getHealth, listCategories } from './api/client.js'
import CalendarPage from './pages/CalendarPage.jsx'
import CreateEventPage from './pages/CreateEventPage.jsx'
import EventPage from './pages/EventPage.jsx'
import LandingPage from './pages/LandingPage.jsx'
import { hasAgreed, isProtected } from './rules.js'
import './App.css'

// A plain placeholder UI for testing the backend. Not the final design.
// The real frontend can replace pages one at a time; they only use ./api/.
//
// Routes:
//   /               landing, upcoming preview, View calendar -> rules dialog
//   /rules          landing with the rules shown
//   /calendar       calendar (needs agreement)
//   /events/new     create an event (needs agreement)
//   /events/:id     event details (needs agreement)
function App() {
  const [health, setHealth] = useState('checking…')
  const [categories, setCategories] = useState([])

  useEffect(() => {
    getHealth().then((r) => setHealth(r.ok ? 'ok' : 'unreachable'))
    listCategories().then((r) => r.ok && setCategories(r.data))
  }, [])

  const path = window.location.pathname.replace(/\/$/, '') || '/'
  const target = path + window.location.search

  let page
  if (isProtected(path) && !hasAgreed()) {
    // Ask first, then continue to the page they asked for.
    page = <LandingPage gateFor={target} />
  } else if (path === '/calendar') {
    page = <CalendarPage categories={categories} />
  } else if (path === '/events/new') {
    page = <CreateEventPage categories={categories} />
  } else if (/^\/events\/\d+$/.test(path)) {
    page = <EventPage id={path.split('/').pop()} />
  } else {
    page = <LandingPage showRules={path === '/rules'} />
  }

  return (
    <main className="app">
      {path !== '/' && path !== '/rules' && (
        <p>
          <a href="/">Meetstride</a>
        </p>
      )}
      {page}
      {/* Testing helpers. Remove before launch. */}
      <footer>
        <span>API: {health} · {categories.length} categories</span>
        <a href="/api/docs/" target="_blank" rel="noreferrer">API docs</a>
        <a href="http://127.0.0.1:8000/admin/" target="_blank" rel="noreferrer">Django admin</a>
      </footer>
    </main>
  )
}

export default App
