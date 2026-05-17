import { useState } from 'react'
import { useMutation } from 'react-query'
import { shortenUrl, ShortenResponse } from '../api'
import UrlForm from '../components/UrlForm'
import ShortenedLinkDisplay from '../components/ShortenedLinkDisplay'
import '../styles/HomePage.css'

export default function HomePage() {
  const [result, setResult] = useState<ShortenResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation(shortenUrl, {
    onSuccess: (data) => {
      setResult(data)
      setError(null)
    },
    onError: (err: Error) => {
      setError(err.message)
      setResult(null)
    },
  })

  const handleSubmit = (longUrl: string) => {
    mutation.mutate(longUrl)
  }

  return (
    <div className="home-page">
      <header className="header">
        <h1>Short Link</h1>
        <p className="tagline">Fast URL shortener with click analytics. No signup required.</p>
      </header>

      <main className="main-content">
        <section className="form-section">
          <UrlForm
            onSubmit={handleSubmit}
            isLoading={mutation.isLoading}
            error={error}
          />
        </section>

        {result && (
          <section className="result-section">
            <ShortenedLinkDisplay
              shortUrl={result.short_url}
              shortCode={result.short_code}
              longUrl={result.long_url}
            />
          </section>
        )}

        <section className="info-section">
          <h2>How it works</h2>
          <ol>
            <li>Paste your long URL above</li>
            <li>Get a short link instantly</li>
            <li>Share it anywhere</li>
            <li>View click analytics at <code>/stats</code></li>
          </ol>
          <p className="privacy-note">
            <strong>Privacy:</strong> We don't store IP addresses. Analytics include country, device type, and referrer domain only.{' '}
            <a href="/privacy" target="_blank" rel="noopener noreferrer">
              Privacy Policy
            </a>
          </p>
        </section>
      </main>

      <footer className="footer">
        <p>&copy; 2024 Short Link. Built with speed and simplicity in mind.</p>
      </footer>
    </div>
  )
}