"use server"

import { db } from "@/lib/db"
import { requireUserId } from "@/lib/actions/auth"

export interface Experiment {
  id: string
  name: string | null
  description: string | null
  status: string
  target_column: string | null
  target_column_type: string | null
  scoring_method: string | null
  activation_aggregation: string | null
  summary: string | null
  created_at: string
}

export interface ExperimentFeature {
  feature_id: number
  score: number
  p_value: number | null
  rank: number | null
  n_samples: number | null
  explanation: string | null
}

export interface ExperimentExample {
  feature_id: number | null
  sample_id: string | null
  tokens: string[]
  values: number[]
}

export async function fetchExperiments(datasetId: string): Promise<Experiment[]> {
  const customerId = await requireUserId()
  const rows = await db()
    .selectFrom("experiments")
    .selectAll()
    .where("customer_id", "=", customerId)
    .where("dataset_id", "=", datasetId)
    .orderBy("created_at", "desc")
    .execute()

  return rows.map((r) => ({
    id: r.id,
    name: r.name,
    description: r.description,
    status: r.status,
    target_column: r.target_column,
    target_column_type: r.target_column_type,
    scoring_method: r.scoring_method,
    activation_aggregation: r.activation_aggregation,
    summary: r.summary,
    created_at: r.created_at instanceof Date ? r.created_at.toISOString() : String(r.created_at),
  }))
}

export async function fetchExperimentById(experimentId: string): Promise<Experiment | null> {
  const customerId = await requireUserId()
  const r = await db()
    .selectFrom("experiments")
    .selectAll()
    .where("id", "=", experimentId)
    .where("customer_id", "=", customerId)
    .executeTakeFirst()

  if (!r) return null
  return {
    id: r.id,
    name: r.name,
    description: r.description,
    status: r.status,
    target_column: r.target_column,
    target_column_type: r.target_column_type,
    scoring_method: r.scoring_method,
    activation_aggregation: r.activation_aggregation,
    summary: r.summary,
    created_at: r.created_at instanceof Date ? r.created_at.toISOString() : String(r.created_at),
  }
}

export async function fetchExperimentFeatures(experimentId: string): Promise<ExperimentFeature[]> {
  const rows = await db()
    .selectFrom("experiment_features")
    .select(["feature_id", "score", "p_value", "rank", "n_samples", "explanation"])
    .where("experiment_id", "=", experimentId)
    .orderBy("rank", "asc")
    .execute()

  return rows as ExperimentFeature[]
}

export async function fetchExperimentExamples(experimentId: string): Promise<ExperimentExample[]> {
  const rows = await db()
    .selectFrom("experiment_feature_examples")
    .select(["feature_id", "sample_id", "tokens", "values"])
    .where("experiment_id", "=", experimentId)
    .execute()

  return rows.map((r) => ({
    feature_id: r.feature_id,
    sample_id: r.sample_id,
    tokens: Array.isArray(r.tokens) ? r.tokens : [],
    values: Array.isArray(r.values) ? r.values : [],
  }))
}

const API_BASE = process.env.API_BASE_URL || "https://api.gutenberg.ai"

async function getAuthHeaders(): Promise<Record<string, string>> {
  const key = process.env.ADMIN_API_KEY
  if (key) return { Authorization: `Bearer ${key}` }
  return {}
}

export async function fetchDatasetColumns(datasetId: string): Promise<string[]> {
  try {
    const r = await fetch(`${API_BASE}/v1/datasets/${datasetId}/columns`, {
      headers: await getAuthHeaders(),
    })
    if (!r.ok) return []
    const data = await r.json()
    return (data.columns || []).filter((c: string) => c !== "sample_id" && c !== "text")
  } catch {
    return []
  }
}

export async function createExperiment(params: {
  jobId: string
  name: string
  targetColumn: string
  targetColumnType: string
  positiveValue?: string
  scoringMethod: string
  activationAggregation: string
}): Promise<{ experimentId: string } | { error: string }> {
  try {
    const r = await fetch(`${API_BASE}/v1/experiments`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(await getAuthHeaders()),
      },
      body: JSON.stringify({
        job_id: params.jobId,
        name: params.name,
        target_column: params.targetColumn,
        target_column_type: params.targetColumnType,
        positive_value: params.positiveValue,
        scoring_method: params.scoringMethod,
        activation_aggregation: params.activationAggregation,
      }),
    })
    if (!r.ok) {
      const data = await r.json().catch(() => ({}))
      return { error: data.detail || `HTTP ${r.status}` }
    }
    const data = await r.json()
    return { experimentId: data.experiment_id }
  } catch (e) {
    return { error: String(e) }
  }
}
