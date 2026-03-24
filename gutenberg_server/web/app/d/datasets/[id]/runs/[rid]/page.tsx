import Link from "next/link"
import { notFound } from "next/navigation"
import { fetchJob, fetchRunSamples } from "@/lib/actions/runs"
import { StatusBadge } from "@/components/status-badge"
import { SampleExplorer } from "@/components/sample-explorer"

interface RunDetailProps {
  params: Promise<{ id: string; rid: string }>
}

export default async function RunDetailPage({ params }: RunDetailProps) {
  const { id, rid } = await params

  const job = await fetchJob(rid)
  if (!job) notFound()

  const initialSamples =
    job.status === "completed" ? await fetchRunSamples(rid) : { samples: [], total: 0 }

  return (
    <div>
      <Link
        href={`/d/datasets/${id}`}
        className="text-sm text-muted-foreground hover:underline"
      >
        &larr; Dataset
      </Link>
      <div className="flex items-center gap-3 mt-2">
        <h1 className="text-xl font-bold tracking-tight">
          {job.model_id} · {job.sae_id}
        </h1>
        <StatusBadge status={job.status} />
      </div>
      <p className="text-xs text-muted-foreground mt-1">
        top-k: {job.top_k}
        {job.rows_total && ` · ${job.rows_processed}/${job.rows_total} rows`}
      </p>

      {job.status === "completed" ? (
        <div className="mt-6">
          <SampleExplorer
            runId={rid}
            modelId={job.model_id}
            saeId={job.sae_id}
            initialSamples={initialSamples}
          />
        </div>
      ) : job.status === "failed" ? (
        <div className="mt-6 border border-red-500/20 rounded-lg p-4">
          <p className="text-sm text-red-500">Error: {job.error || "Unknown error"}</p>
        </div>
      ) : (
        <div className="mt-6">
          <p className="text-sm text-muted-foreground">
            Job is {job.status}. Refresh to check progress.
          </p>
        </div>
      )}
    </div>
  )
}
