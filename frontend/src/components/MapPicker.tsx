import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MapPin, Search } from 'lucide-react'

/**
 * Interactive map picker using Leaflet + OpenStreetMap tiles (free, no API key).
 * Loaded from CDN at runtime to keep the bundle lean. Structured so a
 * commercial provider (Google/MapmyIndia) can be swapped in via env later.
 */
export default function MapPicker({
  lat,
  lon,
  onPick,
  markers = [],
  height = 320,
}: {
  lat?: number | null
  lon?: number | null
  onPick?: (lat: number, lon: number) => void
  /** Extra pins (e.g. competitor locations resolved via geocoding). */
  markers?: { lat: number; lon: number; label: string }[]
  height?: number
}) {
  const { t } = useTranslation()
  const containerRef = useRef<HTMLDivElement>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapRef = useRef<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const markerRefs = useRef<any[]>([])
  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')

  // Load Leaflet once
  useEffect(() => {
    if ((window as unknown as { L?: unknown }).L) {
      setReady(true)
      return
    }
    const css = document.createElement('link')
    css.rel = 'stylesheet'
    css.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'
    document.head.appendChild(css)
    const js = document.createElement('script')
    js.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'
    js.onload = () => setReady(true)
    js.onerror = () => setError('Map tiles failed to load (offline?)')
    document.head.appendChild(js)
  }, [])

  // Init map
  useEffect(() => {
    if (!ready || !containerRef.current || mapRef.current) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const L = (window as any).L
    const startLat = lat ?? 22.9734
    const startLon = lon ?? 78.6569 // India centroid
    const map = L.map(containerRef.current, { scrollWheelZoom: false }).setView([startLat, startLon], lat ? 14 : 5)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map)
    map.on('click', (e: { latlng: { lat: number; lng: number } }) => {
      onPick?.(e.latlng.lat, e.latlng.lng)
    })
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready])

  // Sync primary pin + extra markers
  useEffect(() => {
    if (!ready || !mapRef.current) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const L = (window as any).L
    markerRefs.current.forEach((m) => m.remove())
    markerRefs.current = []
    if (lat != null && lon != null) {
      const m = L.marker([lat, lon]).addTo(mapRef.current)
      markerRefs.current.push(m)
      mapRef.current.setView([lat, lon], 14)
    }
    for (const mk of markers) {
      const m = L.marker([mk.lat, mk.lon]).addTo(mapRef.current)
      m.bindTooltip(mk.label)
      markerRefs.current.push(m)
    }
  }, [ready, lat, lon, markers])

  const search = async () => {
    if (!query.trim()) return
    setSearching(true)
    setError('')
    try {
      // Nominatim geocoding (free, keyless). One request per explicit search.
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(query)}`,
      )
      const data = await res.json()
      if (data?.[0]) {
        onPick?.(Number(data[0].lat), Number(data[0].lon))
      } else {
        setError(t('common.no_data'))
      }
    } catch {
      setError(t('common.error'))
    } finally {
      setSearching(false)
    }
  }

  return (
    <div>
      <div className="mb-2 flex gap-2">
        <div className="relative flex-1">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <input
            className="input !py-2 !pl-9 text-sm"
            placeholder={t('market.map_search_ph')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && search()}
          />
        </div>
        <button type="button" className="btn-secondary !py-2 text-sm" onClick={search} disabled={searching}>
          {t('market.map_pick')}
        </button>
      </div>
      <div
        ref={containerRef}
        style={{ height, borderRadius: 'var(--radius)' }}
        className="w-full overflow-hidden border bg-muted"
      />
      <p className="mt-1.5 flex items-center gap-1.5 text-xs text-muted-foreground">
        <MapPin size={12} />
        {t('market.map_hint')}
      </p>
      {error && <p className="mt-1 text-xs text-destructive">{error}</p>}
    </div>
  )
}
