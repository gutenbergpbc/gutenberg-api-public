"use client"

import { useEffect, useMemo, useState } from "react"
import { fetchSampleActivations, fetchFeatureExplanations } from "@/lib/actions/runs"
import { FeatureTab } from "@/components/feature-tab"

type RawActivation = {
  token_pos: number
  token_str: string
  feature_id: number
  value: number
}

type DisplayFeature = { featureIndex: number; value: number }
type TokenEntry = { position: number; token: string }

type ViewerProps = {
  runId: string
  sampleId: string
  modelId: string
  saeId: string
}

export function SampleActivationViewer({ runId, sampleId, modelId, saeId }: ViewerProps) {
  const [activations, setActivations] = useState<RawActivation[]>([])
  const [descriptions, setDescriptions] = useState<Record<number, string>>({})
  const [loading, setLoading] = useState(true)
  const [selectedFeature, setSelectedFeature] = useState<number | null>(null)
  const [hoveredFeature, setHoveredFeature] = useState<number | null>(null)
  const [selectedToken, setSelectedToken] = useState<number | null>(null)
  const [hoveredToken, setHoveredToken] = useState<number | null>(null)

  // Load activations when sample changes
  useEffect(() => {
    setLoading(true)
    setSelectedFeature(null)
    setSelectedToken(null)
    setDescriptions({})
    fetchSampleActivations(runId, sampleId).then((res) => {
      setActivations(res.activations)
      setLoading(false)
    })
  }, [runId, sampleId, modelId, saeId])

  const tokens = useMemo(() => extractTokens(activations), [activations])
  const { globalFeatures, perTokenMap, perFeatureMaxAct } = useMemo(
    () => aggregateFeatures(activations),
    [activations]
  )

  const activeFeature = hoveredFeature ?? selectedFeature
  const activeToken = hoveredToken ?? selectedToken

  const displayFeatures: DisplayFeature[] =
    activeToken != null ? featuresAtToken(activeToken, perTokenMap) : globalFeatures

  // Fetch descriptions for currently displayed features (lazy, cached)
  useEffect(() => {
    const needed = displayFeatures
      .map((f) => f.featureIndex)
      .filter((id) => !(id in descriptions))
    if (needed.length === 0) return
    fetchFeatureExplanations(modelId, saeId, needed).then((newDescs) => {
      setDescriptions((prev) => ({ ...prev, ...newDescs }))
    })
  }, [displayFeatures, modelId, saeId])

  const activeTokenLabel =
    activeToken != null ? tokens.find((t) => t.position === activeToken)?.token : undefined

  const handleSelectFeature = (idx: number) => {
    setSelectedFeature((p) => (p === idx ? null : idx))
    setSelectedToken(null)
  }

  const handleSelectToken = (pos: number) => {
    setSelectedToken((p) => (p === pos ? null : pos))
    setSelectedFeature(null)
  }

  if (loading) return <p className="text-sm text-muted-foreground mt-8">Loading activations...</p>
  if (tokens.length === 0) return <p className="text-sm text-muted-foreground mt-8">No activation data.</p>

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <div className="rounded-xl border bg-card p-4">
        <p className="mb-3 text-sm font-medium">
          {activeTokenLabel != null ? (
            <span>Features at &lsquo;<strong>{activeTokenLabel.replaceAll("\u2581", " ").trim()}</strong>&rsquo;</span>
          ) : (
            "Top features by activation"
          )}
        </p>
        <div className="h-[28rem] space-y-1 overflow-y-auto">
          {displayFeatures.map((f) => (
            <FeatureTab
              key={f.featureIndex}
              featureIndex={f.featureIndex}
              description={descriptions[f.featureIndex]}
              activationValue={f.value}
              selected={selectedFeature === f.featureIndex}
              onHover={setHoveredFeature}
              onSelect={handleSelectFeature}
            />
          ))}
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          Hover to preview. Click to lock. Works on tokens too.
        </p>
      </div>

      <div className="rounded-xl border bg-card p-4">
        <p className="mb-3 text-sm font-medium">Token activations</p>
        <div className="flex flex-wrap items-baseline gap-y-1 leading-7">
          {tokens.map((t) => {
            const intensity = tokenIntensity(t.position, activeFeature, perTokenMap, perFeatureMaxAct)
            const bg =
              intensity > 0
                ? { backgroundColor: `rgba(196, 149, 106, ${(0.1 + 0.55 * intensity).toFixed(3)})` }
                : undefined
            const isActive = activeToken === t.position
            return (
              <span
                key={t.position}
                className={[
                  "inline-block cursor-pointer whitespace-pre rounded px-0.5",
                  "hover:bg-foreground/[0.06]",
                  isActive ? "ring-1 ring-foreground/30 bg-foreground/[0.06]" : "",
                ].join(" ")}
                style={bg}
                onMouseEnter={() => setHoveredToken(t.position)}
                onMouseLeave={() => setHoveredToken(null)}
                onClick={() => handleSelectToken(t.position)}
              >
                {t.token.replaceAll("\u2581", " ")}
              </span>
            )
          })}
        </div>
      </div>
    </div>
  )
}

function extractTokens(activations: RawActivation[]): TokenEntry[] {
  const map = new Map<number, string>()
  for (const a of activations) if (!map.has(a.token_pos)) map.set(a.token_pos, a.token_str)
  return Array.from(map.entries()).sort((a, b) => a[0] - b[0]).map(([position, token]) => ({ position, token }))
}

function tokenIntensity(
  position: number, active: number | null,
  perTokenMap: Map<number, Map<number, number>>,
  perFeatureMaxAct: Map<number, number>
): number {
  if (active == null) return 0
  const act = perTokenMap.get(position)?.get(active) ?? 0
  const max = Math.max(1e-6, perFeatureMaxAct.get(active) ?? 1)
  return Math.min(act / max, 1)
}

function featuresAtToken(pos: number, perTokenMap: Map<number, Map<number, number>>): DisplayFeature[] {
  const featureMap = perTokenMap.get(pos)
  if (!featureMap) return []
  return [...featureMap.entries()].map(([featureIndex, value]) => ({ featureIndex, value })).sort((a, b) => b.value - a.value)
}

function aggregateFeatures(activations: RawActivation[]) {
  const totals = new Map<number, number>()
  const perToken = new Map<number, Map<number, number>>()
  const perFeatMax = new Map<number, number>()

  for (const a of activations) {
    totals.set(a.feature_id, (totals.get(a.feature_id) ?? 0) + a.value)
    let tokenMap = perToken.get(a.token_pos)
    if (!tokenMap) { tokenMap = new Map(); perToken.set(a.token_pos, tokenMap) }
    tokenMap.set(a.feature_id, a.value)
    const cur = perFeatMax.get(a.feature_id) ?? -Infinity
    if (a.value > cur) perFeatMax.set(a.feature_id, a.value)
  }

  const globalFeatures: DisplayFeature[] = [...totals.entries()]
    .map(([featureIndex, value]) => ({ featureIndex, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 10)

  return { globalFeatures, perTokenMap: perToken, perFeatureMaxAct: perFeatMax }
}
