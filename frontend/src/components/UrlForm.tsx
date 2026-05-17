import { useState } from 'react'
import '../styles/UrlForm.css'

interface UrlFormProps {
  onSubmit: (url: string) => void
  isLoading: boolean
  error: string | null
}

export default function UrlForm({ onSubmit, isLoading, error }: UrlFormProps) {
  const [input, setInput] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)

  const validateUrl = (url: string): boolean => {
    if (!url.trim()) {
      setValidationError('Please enter a URL')
      return false
    }

    try {
      const urlObj = new URL(url.startsWith('http') ? url : `https://${url}`)
      if (!['http:', 'https:'].includes(urlObj.protocol)) {
        setValidationError('Only HTTP and HTTPS URLs are supported')
        return false
      }
      setValidationError(null)
      return true
    } catch {
      setValidationError('Please enter a valid URL')
      return false
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()

    if (!validateUrl(input)) {
      return
    }

    const urlToShorten = input.startsWith('http') ? input : `https://${input}`
    onSubmit(urlToShorten)
  }

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInput(e.target.value)
    if (validationError) {
      setValid