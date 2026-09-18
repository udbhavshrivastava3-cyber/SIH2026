import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Crosshair, MapPin, Search, X } from 'lucide-react'
import { api } from '../api/client'

export interface GeoResult {
  label: string
  lat: number
  lon: number
  type?: string | null
}

export interface MapMarker {
  lat: number
  lon: number
  label: string
  /** Visual distinction: business (primary) vs competitors (default). */
  kind?: 'primary' | 'competitor' | 'picked'
  /** Optional identifier reported back via onMarkerClick. */
  id?: number | string
}

/**
 * Interactive map picker using Leaflet + OpenStreetMap tiles (free, no API key).
 * Leaflet is loaded from CDN at runtime to keep the bundle lean.
 *
 * Behaviour:
 * - Search queries the backend /geo/search proxy (User-Agent compliant).
 *   Results show in a dropdown; picking one calls onPick and flies the map there.
 * - Clicking the map calls onPick with the clicked coordinates.
 * - `markers` are rendered every time they change (business pin + competitors).
 * - "Locate me" uses the browser geolocation API when onPick is available.
 */
export default function MapPicker({
  lat,
  lon,
  onPick,
  markers = [],
  height = 320,
  showLocateMe = true,
  onMarkerClick,
}: {
  lat?: number | null
  lon?: number | null
  /** Called when the user searches+picks a result, clicks the map, or uses locate-me. */
  onPick?: (lat: number, lon: number) => void
  markers?: MapMarker[]
  height?: number
  showLocateMe?: boolean
  /** Optional: called when a marker pin is clicked (marker selection UX). */
  onMarkerClick?: (id: number | string) => void
}) {
  const { t } = useTranslation()
  const containerRef = useRef<HTMLDivElement>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapRef = useRef<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const markerRefs = useRef<Map<string, any>>(new Map())
  // Keep the latest callbacks/props reachable from the map click handler
  // without re-initialising Leaflet (avoids the classic stale-closure bug).
  const onPickRef = useRef(onPick)
  useEffect(() => {
    onPickRef.current = onPick
  }, [onPick])
  const onMarkerClickRef = useRef(onMarkerClick)
  useEffect(() => {
    onMarkerClickRef.current = onMarkerClick
  }, [onMarkerClick])

  const [query, setQuery] = useState('')
  const [results, setResults] = useState<GeoResult[]>([])
  const [searching, setSearching] = useState(false)
  const [open, setOpen] = useState(false)
  const [ready, setReady] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [locating, setLocating] = useState(false)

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
    js.onerror = () => setLoadError(t('market.map_load_error'))
    document.head.appendChild(js)
  }, [t])

  // Init map once
  useEffect(() => {
    if (!ready || !containerRef.current || mapRef.current) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const L = (window as any).L
    const startLat = lat ?? 22.9734
    const startLon = lon ?? 78.6569 // India centroid
    const map = L.map(containerRef.current, { scrollWheelZoom: true }).setView(
      [startLat, startLon],
      lat != null && lon != null ? 14 : 5,
    )
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map)
    map.on('click', (e: { latlng: { lat: number; lng: number } }) => {
      onPickRef.current?.(e.latlng.lat, e.latlng.lng)
    })
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
      markerRefs.current.clear()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready])

  // Keep view centred on the controlled pin when it changes externally
  useEffect(() => {
    if (!ready || !mapRef.current || lat == null || lon == null) return
    mapRef.current.setView([lat, lon], Math.max(mapRef.current.getZoom(), 13))
  }, [ready, lat, lon])

  // Sync all markers (diff by key so pins don't flicker)
  useEffect(() => {
    if (!ready || !mapRef.current) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const L = (window as any).L
    const map = mapRef.current
    const nextKeys = new Set<string>()

    const upsert = (key: string, mLat: number, mLon: number, label: string, kind?: string, id?: number | string) => {
      nextKeys.add(key)
      const existing = markerRefs.current.get(key)
      if (existing) {
        existing.setLatLng([mLat, mLon])
        existing.setTooltipContent(label)
        return
      }
      const color = kind === 'primary' ? '#087443' : kind === 'picked' ? '#d97706' : '#4759e4'
      const icon = L.divIcon({
        className: '',
        html: `<div style="transform:translate(-50%,-100%);filter:drop-shadow(0 2px 2px rgba(0,0,0,.35))">
                <svg width="26" height="34" viewBox="0 0 26 34" xmlns="http://www.w3.org/2000/svg">
                  <path d="M13 0C5.8 0 0 5.8 0 13c0 9.4 11.4 19.6 12 20.2a1.5 1.5 0 0 0 2 0C14.6 32.6 26 22.4 26 13 26 5.8 20.2 0 13 0z" fill="${color}"/>
                  <circle cx="13" cy="13" r="5" fill="white"/>
                </svg>
              </div>`,
        iconSize: [26, 34],
        iconAnchor: [13, 34],
      })
      const marker = L.marker([mLat, mLon], { icon }).addTo(map)
      marker.bindTooltip(label, { direction: 'top', offset: [0, -30] })
      if (id !== undefined) {
        marker.on('click', () => onMarkerClickRef.current?.(id))
      }
      markerRefs.current.set(key, marker)
    }

    if (lat != null && lon != null) {
      upsert('__primary__', lat, lon, t('market.map_you_are_here'), 'primary')
    } else {
      const p = markerRefs.current.get('__primary__')
      if (p) {
        p.remove()
        markerRefs.current.delete('__primary__')
      }
    }

    for (const mk of markers) {
      upsert(`${mk.lat.toFixed(5)},${mk.lon.toFixed(5)}`, mk.lat, mk.lon, mk.label, mk.kind, mk.id)
    }

    // Remove stale markers (e.g. deleted competitors)
    for (const [key, marker] of markerRefs.current) {
      if (!nextKeys.has(key)) {
        marker.remove()
        markerRefs.current.delete(key)
      }
    }
  }, [ready, lat, lon, markers, t]) // eslint-disable-line react-hooks/exhaustive-deps -- onMarkerClick is read via ref

  const search = useCallback(async () => {
    const q = query.trim()
    if (q.length < 2) return
    setSearching(true)
    setError('')
    try {
      const res = await api.get('/geo/search', { params: { q, limit: 6 } })
      const found: GeoResult[] = res.data?.results ?? []
      setResults(found)
      setOpen(found.length > 0)
      if (found.length === 0) setError(t('market.map_no_results'))
    } catch {
      setError(t('common.error'))
      setResults([])
      setOpen(false)
    } finally {
      setSearching(false)
    }
  }, [query, t])

  const choose = (r: GeoResult) => {
    setOpen(false)
    setQuery(r.label.split(',')[0])
    setResults([])
    mapRef.current?.flyTo([r.lat, r.lon], 14, { duration: 0.8 })
    onPick?.(r.lat, r.lon)
  }

  const locateMe = () => {
    if (!navigator.geolocation) {
      setError(t('market.map_geolocation_unavailable'))
      return
    }
    setLocating(true)
    setError('')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        const { latitude, longitude } = pos.coords
        mapRef.current?.flyTo([latitude, longitude], 15, { duration: 0.8 })
        onPick?.(latitude, longitude)
      },
      () => {
        setLocating(false)
        setError(t('market.map_geolocation_denied'))
      },
      { enableHighAccuracy: true, timeout: 10000 },
    )
  }

  return (
    <div className="relative">
      <div className="mb-2 flex gap-2">
        <div className="relative flex-1">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <input
            className="input !py-2 !pl-9 text-sm"
            placeholder={t('market.map_search_ph')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                search()
              } else if (e.key === 'Escape') {
                setOpen(false)
              }
            }}
            onFocus={() => results.length > 0 && setOpen(true)}
          />
          {open && (
            <button
              type="button"
              aria-label={t('common.cancel')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
              onClick={() => setOpen(false)}
            >
              <X size={15} />
            </button>
          )}
          {open && results.length > 0 && (
            <ul className="absolute z-[1100] mt-1 max-h-56 w-full overflow-auto rounded-lg border bg-card py-1 shadow-lg">
              {results.map((r, i) => (
                <li key={`${r.lat},${r.lon},${i}`}>
                  <button
                    type="button"
                    className="flex w-full items-start gap-2 px-3 py-2 text-left text-sm hover:bg-muted"
                    onClick={() => choose(r)}
                  >
                    <MapPin size={14} className="mt-0.5 shrink-0 text-primary" />
                    <span className="line-clamp-2">{r.label}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <button type="button" className="btn-secondary !py-2 text-sm" onClick={search} disabled={searching}>
          {searching ? '…' : t('market.map_search')}
        </button>
        {showLocateMe && onPick && (
          <button type="button" className="btn-secondary !py-2 text-sm" onClick={locateMe} disabled={locating}
                  title={t('market.map_locate_me')}>
            <Crosshair size={15} className={locating ? 'animate-spin' : ''} />
          </button>
        )}
      </div>
      <div
        ref={containerRef}
        style={{ height, borderRadius: 'var(--radius)' }}
        className="w-full overflow-hidden border bg-muted"
      />
      <p className="mt-1.5 flex items-center gap-1.5 text-xs text-muted-foreground">
        <MapPin size={12} />
        {onPick ? t('market.map_hint') : t('market.map_hint_view')}
      </p>
      {(error || loadError) && <p className="mt-1 text-xs text-destructive">{error || loadError}</p>}
    </div>
  )
}
