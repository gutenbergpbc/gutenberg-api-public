"use client"

import { useState } from "react"
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table"
import { TokenHighlights } from "@/components/token-highlights"
import type { ExperimentFeature, ExperimentExample } from "@/lib/actions/experiments"

interface ExperimentResultsProps {
  experimentId: string
  features: ExperimentFeature[]
  examples: ExperimentExample[]
  summary?: string | null
}

export function ExperimentResults({ experimentId, features, examples, summary }: ExperimentResultsProps) {
  const [selectedFeature, setSelectedFeature] = useState<number | null>(
    features[0]?.feature_id ?? null
  )

  const selectedFeatureData = features.find((f) => f.feature_id === selectedFeature)
  const featureExamples = examples.filter((e) => e.feature_id === selectedFeature)

  if (features.length === 0) {
    return <p className="text-sm text-muted-foreground">No results yet.</p>
  }

  return (
    <div className="space-y-6">
      {summary && (
        <div className="border rounded-lg p-4">
          <h2 className="text-sm font-medium mb-2">Summary</h2>
          <p className="text-sm text-muted-foreground whitespace-pre-wrap">{summary}</p>
        </div>
      )}

      <div className="grid grid-cols-[1fr_2fr] gap-6">
        <div>
          <h2 className="text-lg mb-2">Top features</h2>
          <div className="border rounded overflow-auto max-h-[600px]">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>#</TableHead>
                  <TableHead>Feature</TableHead>
                  <TableHead>Score</TableHead>
                  <TableHead>p</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {features.map((f) => (
                  <TableRow
                    key={f.feature_id}
                    className={`cursor-pointer ${selectedFeature === f.feature_id ? "bg-muted" : ""}`}
                    onClick={() => setSelectedFeature(f.feature_id)}
                  >
                    <TableCell className="text-muted-foreground">{f.rank}</TableCell>
                    <TableCell>
                      <span className="font-mono text-xs">{f.feature_id}</span>
                      {f.explanation && (
                        <p className="text-xs text-muted-foreground truncate max-w-48 mt-0.5">
                          {f.explanation}
                        </p>
                      )}
                    </TableCell>
                    <TableCell>{f.score.toFixed(4)}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {f.p_value != null ? f.p_value.toExponential(1) : "\u2014"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>

        <div className="space-y-6">
          {selectedFeature != null && selectedFeatureData && (
            <div>
              <h2 className="text-lg mb-2">Feature {selectedFeature}</h2>
              {selectedFeatureData.explanation && (
                <p className="text-sm text-muted-foreground mb-3">
                  {selectedFeatureData.explanation}
                </p>
              )}
            </div>
          )}
          <div>
            <h2 className="text-lg mb-2">
              Examples
              {selectedFeature != null && (
                <span className="text-muted-foreground"> — feature {selectedFeature}</span>
              )}
            </h2>
            {featureExamples.length === 0 ? (
              <p className="text-sm text-muted-foreground">No examples for this feature.</p>
            ) : (
              <div className="space-y-3 overflow-auto max-h-[600px]">
                {featureExamples.map((ex, i) => (
                  <div key={i} className="border rounded p-3 overflow-hidden">
                    <TokenHighlights tokens={ex.tokens} values={ex.values} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
