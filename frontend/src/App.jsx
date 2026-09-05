import { useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function DayCard({ day }) {
  return (
    <article className="day-card">
      <header><span>Day {day.day}</span><time>{day.date}</time></header>
      <div className="schedule"><b>Morning</b><p>{day.morning || 'Free time to explore at your own pace.'}</p></div>
      <div className="schedule"><b>Afternoon</b><p>{day.afternoon || 'Enjoy the destination.'}</p></div>
      <div className="schedule"><b>Evening</b><p>{day.evening || 'Relax and enjoy your evening.'}</p></div>
      {day.notes && <p className="day-note">✦ {day.notes}</p>}
    </article>
  )
}

function Itinerary({ itinerary }) {
  return (
    <section className="itinerary" aria-live="polite">
      <div className="result-heading"><span className="eyebrow">Your itinerary</span><h2>{itinerary.destination}</h2></div>
      <div className="trip-details">
        <div><span>📅</span><small>Dates</small><strong>{itinerary.dates}</strong></div>
        <div><span>⌛</span><small>Duration</small><strong>{itinerary.duration_days} days</strong></div>
      </div>
      <div className="summary-grid">
        <article><span>✈️</span><div><h3>Flights</h3><p>{itinerary.flight_summary}</p></div></article>
        <article><span>🏨</span><div><h3>Stay</h3><p>{itinerary.hotel_summary}</p></div></article>
      </div>
      <h3 className="day-title">Day-by-day plan</h3>
      <div className="days">{(itinerary.day_schedules || []).map((day, index) => <DayCard key={`${day.day}-${index}`} day={day} />)}</div>
      {itinerary.closing_notes && <p className="closing-note">{itinerary.closing_notes}</p>}
    </section>
  )
}

export default function App() {
  const [prompt, setPrompt] = useState('')
  const [answer, setAnswer] = useState('')
  const [threadId, setThreadId] = useState(null)
  const [question, setQuestion] = useState(null)
  const [itinerary, setItinerary] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function callApi(path, body) {
    let response
    try {
      response = await fetch(`${API_URL}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    } catch {
      throw new Error('We could not reach the planner. Check that the FastAPI server is running.')
    }
    const data = await response.json().catch(() => null)
    if (!response.ok) throw new Error(data?.detail || 'The planner returned an unexpected response.')
    if (!data || !['interrupted', 'completed'].includes(data.status) || !data.thread_id) throw new Error('The planner returned an invalid response.')
    return data
  }

  function handleResult(data) {
    setThreadId(data.thread_id)
    if (data.status === 'interrupted') {
      if (!data.question) throw new Error('The planner needs more information, but its question was unavailable.')
      setQuestion(data.question)
      setItinerary(null)
    } else {
      if (!data.itinerary) throw new Error('The completed trip did not include an itinerary.')
      setQuestion(null)
      setItinerary(data.itinerary)
    }
  }

  async function startTrip(event) {
    event.preventDefault()
    if (!prompt.trim()) return setError('Tell us a little about the trip you want to take.')
    setLoading(true); setError(''); setQuestion(null); setItinerary(null); setThreadId(null)
    try { handleResult(await callApi('/api/trips', { prompt })) } catch (err) { setError(err.message) } finally { setLoading(false) }
  }

  async function continueTrip(event) {
    event.preventDefault()
    if (!answer.trim()) return setError('Please enter an answer before continuing.')
    setLoading(true); setError('')
    try { handleResult(await callApi(`/api/trips/${threadId}/resume`, { answer })); setAnswer('') } catch (err) { setError(err.message) } finally { setLoading(false) }
  }

  function startOver() { setPrompt(''); setAnswer(''); setThreadId(null); setQuestion(null); setItinerary(null); setError('') }

  return <main className="page"><div className="container">
    <header className="hero"><div className="brand">✦ Trip Genie</div><h1>Plan your perfect trip<br />with AI</h1><p>Thoughtful travel ideas, shaped around your dates and interests.</p></header>
    {!itinerary && <section className="planner-card">
      {!question ? <form onSubmit={startTrip}>
        <label htmlFor="prompt">Where do you want to go?</label>
        <textarea id="prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Plan a 5-day trip to Paris in October..." disabled={loading} />
        <button disabled={loading}>{loading ? 'Planning your trip…' : 'Plan My Trip'} <span>→</span></button>
      </form> : <form onSubmit={continueTrip} className="question-form">
        <span className="eyebrow">A quick question</span><h2>{question}</h2>
        <input autoFocus value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type your answer here" disabled={loading} />
        <button disabled={loading}>{loading ? 'Updating your plan…' : 'Continue'} <span>→</span></button>
      </form>}
      {loading && <p className="progress"><i /> Your itinerary is being prepared. This can take a moment.</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>}
    {itinerary && <><Itinerary itinerary={itinerary} /><button className="secondary" onClick={startOver}>Plan another trip</button>{error && <p className="error">{error}</p>}</>}
  </div></main>
}
