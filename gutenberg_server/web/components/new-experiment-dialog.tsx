"use client"

import { useState, useEffect } from "react"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import { fetchDatasetColumns, createExperiment } from "@/lib/actions/experiments"

interface Job {
  id: string
  model_id: string
  sae_id: string
  status: string
}

interface NewExperimentDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  datasetId: string
  completedJobs: Job[]
}

export function NewExperimentDialog({
  open,
  onOpenChange,
  datasetId,
  completedJobs,
}: NewExperimentDialogProps) {
  const router = useRouter()
  const [name, setName] = useState("")
  const [jobId, setJobId] = useState("")
  const [targetColumn, setTargetColumn] = useState("")
  const [targetType, setTargetType] = useState("binary")
  const [positiveValue, setPositiveValue] = useState("")
  const [scoringMethod, setScoringMethod] = useState("auroc")
  const [aggregation, setAggregation] = useState("max")
  const [columns, setColumns] = useState<string[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState("")
  const [columnSearch, setColumnSearch] = useState("")

  useEffect(() => {
    if (open && datasetId) {
      fetchDatasetColumns(datasetId).then(setColumns)
    }
  }, [open, datasetId])

  useEffect(() => {
    if (completedJobs.length === 1) {
      setJobId(completedJobs[0].id)
    }
  }, [completedJobs])

  async function handleSubmit() {
    if (!name || !jobId || !targetColumn) return
    setSubmitting(true)
    setError("")

    const result = await createExperiment({
      jobId,
      name,
      targetColumn,
      targetColumnType: targetType,
      positiveValue: positiveValue || undefined,
      scoringMethod,
      activationAggregation: aggregation,
    })

    if ("error" in result) {
      setError(result.error)
      setSubmitting(false)
    } else {
      onOpenChange(false)
      router.refresh()
    }
  }

  const canSubmit = name && jobId && targetColumn && !submitting

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="overflow-y-auto">
        <SheetHeader>
          <SheetTitle>Run Experiment</SheetTitle>
          <SheetDescription>
            Score SAE features against a target column in your dataset.
          </SheetDescription>
        </SheetHeader>

        <div className="space-y-5 mt-6">
          <div className="space-y-2">
            <Label>Name</Label>
            <Input
              placeholder="e.g. Sentiment vs features"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div className="space-y-2">
            <Label>Activation run</Label>
            <Select value={jobId} onValueChange={(v) => v && setJobId(v)}>
              <SelectTrigger>
                <SelectValue placeholder="Select a completed run" />
              </SelectTrigger>
              <SelectContent>
                {completedJobs.map((j) => (
                  <SelectItem key={j.id} value={j.id}>
                    {j.sae_id || j.id.slice(0, 8)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label>Target column</Label>
            <Command className="border rounded-md">
              <CommandInput
                placeholder="Search columns..."
                value={columnSearch}
                onValueChange={setColumnSearch}
              />
              <CommandList className="max-h-40">
                <CommandEmpty>No columns found.</CommandEmpty>
                <CommandGroup>
                  {columns.map((col) => (
                    <CommandItem
                      key={col}
                      value={col}
                      onSelect={() => {
                        setTargetColumn(col)
                        setColumnSearch(col)
                      }}
                      className={targetColumn === col ? "bg-accent" : ""}
                    >
                      {col}
                    </CommandItem>
                  ))}
                </CommandGroup>
              </CommandList>
            </Command>
            {targetColumn && (
              <p className="text-xs text-muted-foreground">Selected: {targetColumn}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>Target type</Label>
              <Select value={targetType} onValueChange={(v) => v && setTargetType(v)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="binary">Binary</SelectItem>
                  <SelectItem value="continuous">Continuous</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Scoring method</Label>
              <Select value={scoringMethod} onValueChange={(v) => v && setScoringMethod(v)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auroc">AUROC</SelectItem>
                  <SelectItem value="spearman">Spearman</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>Aggregation</Label>
              <Select value={aggregation} onValueChange={(v) => v && setAggregation(v)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="max">Max</SelectItem>
                  <SelectItem value="mean">Mean</SelectItem>
                  <SelectItem value="sum">Sum</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {targetType === "binary" && (
              <div className="space-y-2">
                <Label>Positive value</Label>
                <Input
                  placeholder="e.g. 1, True"
                  value={positiveValue}
                  onChange={(e) => setPositiveValue(e.target.value)}
                />
              </div>
            )}
          </div>

          {error && (
            <p className="text-sm text-red-500">{error}</p>
          )}

          <Button
            className="w-full"
            onClick={handleSubmit}
            disabled={!canSubmit}
          >
            {submitting ? "Running..." : "Run Experiment"}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  )
}
