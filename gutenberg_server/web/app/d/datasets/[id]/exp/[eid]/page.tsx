import Link from "next/link"
import { notFound } from "next/navigation"
import {
  fetchExperimentById,
  fetchExperimentFeatures,
  fetchExperimentExamples,
} from "@/lib/actions/experiments"
import {
  fetchExperimentPublic,
  fetchExperimentFeaturesPublic,
  fetchExperimentExamplesPublic,
} from "@/lib/actions/public"
import { getUserId } from "@/lib/actions/auth"
import { StatusBadge } from "@/components/status-badge"
import { ExperimentResults } from "@/components/experiment-results"

interface ExperimentDetailProps {
  params: Promise<{ id: string; eid: string }>
}

export default async function ExperimentDetailPage({ params }: ExperimentDetailProps) {
  const { id, eid } = await params
  const userId = await getUserId()
  const isLoggedIn = !!userId

  let experiment: any = null
  let features: any[] = []
  let examples: any[] = []

  if (isLoggedIn) {
    experiment = await fetchExperimentById(eid)
    if (experiment) {
      ;[features, examples] = await Promise.all([
        fetchExperimentFeatures(eid),
        fetchExperimentExamples(eid),
      ])
    }
  }

  // Fallback: public access
  if (!experiment) {
    experiment = await fetchExperimentPublic(eid)
    if (experiment) {
      features = await fetchExperimentFeaturesPublic(eid)
      examples = await fetchExperimentExamplesPublic(eid)
    }
  }

  if (!experiment) notFound()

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
          {experiment.name ?? "Untitled experiment"}
        </h1>
        <StatusBadge status={experiment.status} />
      </div>
      {experiment.description && (
        <p className="text-sm text-muted-foreground mt-1">{experiment.description}</p>
      )}
      <p className="text-xs text-muted-foreground mt-1">
        {experiment.scoring_method} · {experiment.target_column} ({experiment.target_column_type}) · agg: {experiment.activation_aggregation}
      </p>

      <div className="mt-6">
        <ExperimentResults
          experimentId={eid}
          features={features}
          examples={examples}
          summary={experiment.summary}
        />
      </div>
    </div>
  )
}
