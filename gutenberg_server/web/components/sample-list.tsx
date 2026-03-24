"use client"

import { useState, useTransition } from "react"
import { Button } from "@/components/ui/button"
import { fetchRunSamples } from "@/lib/actions/runs"
import type { SamplesResponse } from "@/lib/actions/runs"

interface SampleListProps {
  runId: string
  initialSamples: SamplesResponse
  selectedSampleId: string | null
  onSelect: (sampleId: string) => void
}

const PAGE_SIZE = 25

export function SampleList({ runId, initialSamples, selectedSampleId, onSelect }: SampleListProps) {
  const [data, setData] = useState(initialSamples)
  const [page, setPage] = useState(0)
  const [pending, startTransition] = useTransition()

  function goToPage(newPage: number) {
    startTransition(async () => {
      const result = await fetchRunSamples(runId, newPage * PAGE_SIZE, PAGE_SIZE)
      setData(result)
      setPage(newPage)
    })
  }

  const totalPages = Math.ceil(data.total / PAGE_SIZE)

  return (
    <div>
      <div className="border rounded overflow-auto max-h-[600px]">
        {data.samples.length === 0 ? (
          <p className="px-3 py-8 text-sm text-muted-foreground text-center">
            No samples available.
          </p>
        ) : (
          data.samples.map((s) => (
            <div
              key={s.sample_id}
              className={`px-3 py-2 cursor-pointer border-b last:border-b-0 text-sm hover:bg-muted/50 ${
                selectedSampleId === s.sample_id ? "bg-muted" : ""
              }`}
              onClick={() => onSelect(s.sample_id)}
            >
              <p className="truncate">{s.text_preview || `Sample ${s.sample_id}`}</p>
              <p className="text-xs text-muted-foreground">{s.token_count} tokens</p>
            </div>
          ))
        )}
      </div>
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-2 text-sm">
          <span className="text-muted-foreground">
            Page {page + 1} of {totalPages} ({data.total} samples)
          </span>
          <div className="flex gap-1">
            <Button variant="outline" size="sm" disabled={page === 0 || pending} onClick={() => goToPage(page - 1)}>
              Prev
            </Button>
            <Button variant="outline" size="sm" disabled={page >= totalPages - 1 || pending} onClick={() => goToPage(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
