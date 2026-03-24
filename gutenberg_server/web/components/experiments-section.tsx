"use client"

import { useState } from "react"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { StatusBadge } from "@/components/status-badge"
import { NewExperimentDialog } from "@/components/new-experiment-dialog"
import { FlaskConical } from "lucide-react"
import type { Experiment } from "@/lib/actions/experiments"

interface Job {
  id: string
  model_id: string
  sae_id: string
  status: string
}

interface ExperimentsSectionProps {
  datasetId: string
  experiments: Experiment[]
  completedJobs: Job[]
  readOnly?: boolean
}

export function ExperimentsSection({ datasetId, experiments, completedJobs, readOnly = false }: ExperimentsSectionProps) {
  const [dialogOpen, setDialogOpen] = useState(false)

  return (
    <>
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-lg">Experiments</CardTitle>
          {!readOnly && (
            <Button
              size="sm"
              onClick={() => setDialogOpen(true)}
              disabled={completedJobs.length === 0}
            >
              <FlaskConical className="h-4 w-4 mr-1" />
              Run Experiment
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {completedJobs.length === 0 && experiments.length === 0 ? (
            <p className="text-sm text-muted-foreground text-center py-8">
              No completed activation runs yet. Run activations first, then create an experiment.
            </p>
          ) : experiments.length === 0 ? (
            <p className="text-sm text-muted-foreground text-center py-8">
              No experiments yet. Click "Run Experiment" to score features against a target.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Target</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Method</TableHead>
                  <TableHead>Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {experiments.map((e) => (
                  <TableRow key={e.id}>
                    <TableCell>
                      <Link
                        href={`/d/datasets/${datasetId}/exp/${e.id}`}
                        className="font-medium hover:underline"
                      >
                        {e.name || "Untitled"}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted-foreground text-sm">
                      {e.target_column}
                    </TableCell>
                    <TableCell><StatusBadge status={e.status} /></TableCell>
                    <TableCell className="text-muted-foreground text-sm">{e.scoring_method}</TableCell>
                    <TableCell className="text-muted-foreground text-sm">
                      {new Date(e.created_at).toLocaleDateString()}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <NewExperimentDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        datasetId={datasetId}
        completedJobs={completedJobs}
      />
    </>
  )
}
