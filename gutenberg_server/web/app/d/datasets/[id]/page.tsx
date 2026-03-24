import Link from "next/link"
import { notFound } from "next/navigation"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { StatusBadge } from "@/components/status-badge"
import { fetchDataset, fetchJobs } from "@/lib/actions/datasets"
import { fetchExperiments } from "@/lib/actions/experiments"
import { fetchDatasetPublic } from "@/lib/actions/public"
import { ExperimentsSection } from "@/components/experiments-section"
import { getUserId } from "@/lib/actions/auth"

interface DatasetDetailProps {
  params: Promise<{ id: string }>
}

export default async function DatasetDetailPage({ params }: DatasetDetailProps) {
  const { id } = await params
  const userId = await getUserId()
  const isLoggedIn = !!userId

  let dataset: any = null
  let jobs: any[] = []
  let experiments: any[] = []
  let readOnly = false

  if (isLoggedIn) {
    dataset = await fetchDataset(id)
    if (dataset) {
      ;[jobs, experiments] = await Promise.all([fetchJobs(id), fetchExperiments(id)])
    }
  }

  // Fallback: try public access
  if (!dataset) {
    const publicData = await fetchDatasetPublic(id)
    if (publicData) {
      dataset = publicData.dataset
      jobs = publicData.jobs
      experiments = publicData.experiments
      readOnly = true
    }
  }

  if (!dataset) notFound()

  const completedJobs = jobs
    .filter((j: any) => j.status === "completed")
    .map((j: any) => ({ id: j.id || j.job_id, model_id: j.model_id, sae_id: j.sae_id, status: j.status }))

  return (
    <div className="space-y-8">
      <div>
        <Link href="/d/datasets" className="text-sm text-muted-foreground hover:underline">
          &larr; Datasets
        </Link>
        <h1 className="text-2xl font-bold tracking-tight mt-2">{dataset.name || "Untitled"}</h1>
        <p className="text-sm text-muted-foreground">
          {dataset.sample_count?.toLocaleString() ?? "?"} samples
          {dataset.size_bytes ? ` · ${(dataset.size_bytes / 1024 / 1024).toFixed(1)} MB` : ""}
        </p>
      </div>

      {/* Activation Runs */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-lg">Activation Runs</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Model</TableHead>
                <TableHead>SAE</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="text-center text-muted-foreground py-8">
                    No activation runs yet.
                  </TableCell>
                </TableRow>
              ) : (
                jobs.map((j) => (
                  <TableRow key={j.id}>
                    <TableCell>
                      <Link
                        href={`/d/datasets/${id}/runs/${j.id}`}
                        className="font-medium hover:underline"
                      >
                        {j.model_id}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted-foreground text-sm">{j.sae_id}</TableCell>
                    <TableCell><StatusBadge status={j.status} /></TableCell>
                    <TableCell className="text-muted-foreground text-sm">
                      {new Date(j.created_at).toLocaleDateString()}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Experiments */}
      <ExperimentsSection
        datasetId={id}
        experiments={experiments}
        completedJobs={completedJobs}
        readOnly={readOnly}
      />
    </div>
  )
}
