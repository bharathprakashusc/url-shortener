import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from 'react-query'
import { getAnalytics } from '../api'
import AnalyticsDashboard from '../components/AnalyticsDashboard'
import LoadingSpinner from '../components/LoadingSpinner'
import '../styles/StatsPage.css'

export default function StatsPage() {
  const { shortCode } = useParams<{ shortCode: string }>()
  const navigate = useNavigate()

  if (!shortCode) {
    return <NotFoundMessage message="Invalid short code" />
  }

  const { data, isLoading, error, refetch } = useQuery(
    ['analytics', shortCode],
    () => getAnalytics(shortCode),
    {
      enabled: !!shortCode,
      refetchInterval: 1000 * 60 * 5, // Refetch every 5 minutes
    }
  )

  if (isLoading) {
    return (
      <div className="stats-page">
        <LoadingSpinner message="Loading analytics..." />
      </div>
    )
  }

  if (error instanceof Error) {
    if (error.message === 'Short link not found') {
      return <NotFoundMessage message="Short link not found" />
    }
    return (
      <div className="stats-page">
        <div className="error-container">
          <h1>Error</h1>
          <p>{error.message}</p>
          <button onClick={() => refetch()} className="btn btn-primary">
            Try Again
          </button>
          <button onClick={() => navigate('/')} className="btn btn-secondary">
            Back to Home
          </button>
        </div>
      </div>
    )
  }

  if (!data) {
    return <NotFoundMessage message="No data available" />
  }

  return (
    <div className="stats-page">
      <header className="stats-header">
        <button onClick={() => navigate('/')} className="back-button" aria-label="Back to home">
          ← Back
        </button>
        <h1>Analytics for /{shortCode}</h1>
        <button onClick={() => refetch()} className="refresh-button" aria-label="Refresh analytics">
          🔄 Refresh
        </button>
      </header>

      <main className="stats-content">
        <AnalyticsDashboard analytics={data} />
      </main>

      <footer className="stats-footer">
        <p>Data updates every 5 minutes. Last updated: {new Date().toLocaleTimeString()}</p>
      </footer>
    </div>
  )
}

function NotFoundMessage({ message }: { message: string }) {
  const navigate = useNavigate()
  return (
    <div className="stats-page">
      <div className="not-found-container">
        <h1>404</h1>
        <p>{message}</p>
        <button onClick={() => navigate('/')} className="btn btn-primary">
          Back to Home
        </button>
      </div>
    </div>
  )
}