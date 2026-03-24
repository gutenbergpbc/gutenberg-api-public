"use client"

import { useState } from "react"
import { SampleList } from "@/components/sample-list"
import { SampleActivationViewer } from "@/components/sample-activation-viewer"
import type { SamplesResponse } from "@/lib/actions/runs"

interface SampleExplorerProps {
  runId: string
  modelId: string
  saeId: string
  initialSamples: SamplesResponse
}

export function SampleExplorer({ runId, modelId, saeId, initialSamples }: SampleExplorerProps) {
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null)

  return (
    <div className="grid grid-cols-[250px_1fr] gap-6">
      <div>
        <h2 className="text-lg mb-2">Samples</h2>
        <SampleList
          runId={runId}
          initialSamples={initialSamples}
          selectedSampleId={selectedSampleId}
          onSelect={setSelectedSampleId}
        />
      </div>
      <div>
        {selectedSampleId ? (
          <SampleActivationViewer
            runId={runId}
            sampleId={selectedSampleId}
            modelId={modelId}
            saeId={saeId}
          />
        ) : (
          <p className="text-sm text-muted-foreground mt-8">
            Select a sample to view token activations.
          </p>
        )}
      </div>
    </div>
  )
}
