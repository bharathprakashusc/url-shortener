import axios, { AxiosError } from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// ============================================================================
// URL Shortening API
// ============================================================================

export interface ShortenRequest {
  long_url: string
}

export interface ShortenResponse {
  short_code: string
  short_url: string
  long_url: string
  created_at: string
}

export async function shortenUrl(longUrl: string): Promise<ShortenResponse> {
  try {
    const response = await apiClient.post<ShortenResponse>('/api/shorten', {
      long_url: longUrl,
    })
    return response.data
  } catch (error) {
    const axiosError = error as AxiosError<{ detail?: string }>
    if (axiosError.response?.status === 400) {
      throw new Error(axiosError.response.data?.detail || 'Invalid URL')
    }
    throw new Error('Failed to shorten URL. Please try again.')
  }
}

// ============================================================================
// Analytics API
// ============================================================================

export interface ClickDataPoint {
  timestamp: string // ISO 8601
  count: number
}

export interface CountryStats {
  country: string
  clicks: number
}

export interface DeviceStats {
  device_type: string // 'mobile', 'desktop', 'tablet'
  clicks: number
  percentage: number
}

export interface ReferrerStats {
  referrer_domain: string
  clicks: number
}

export interface AnalyticsResponse {
  short_code: string
  total_clicks: number
  created_at: string
  clicks_by_hour: ClickDataPoint[] // last 24 hours
  clicks_by_day: ClickDataPoint[] // last 30 days
  top_countries: CountryStats[]
  device_breakdown: DeviceStats[]
  top_referrers: ReferrerStats[]
}

export async function getAnalytics(shortCode: string): Promise<AnalyticsResponse> {
  try {
    const response = await apiClient.get<AnalyticsResponse>(
      `/api/${shortCode}/stats`
    )
    return response.data
  } catch (error) {
    const axiosError = error as AxiosError
    if (axiosError.response?.status === 404) {
      throw new Error('Short link not found')
    }
    throw new Error('Failed to load analytics. Please try again.')
  }
}

// ============================================================================
// Health Check (for debugging)
// ============================================================================

export async function healthCheck(): Promise<{ status: string }> {
  const response = await apiClient.get('/health')
  return response.data
}