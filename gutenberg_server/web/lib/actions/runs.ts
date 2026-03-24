"use server"

import { requireUserId } from "@/lib/actions/auth"
import { db } from "@/lib/db"

const API_BASE = process.env.API_BASE_URL || "https://api.gutenberg.ai"


async function getApiKey(customerId: string): Promise<string | null> {
  // Console can't reconstruct raw keys from hashes.
  // For data endpoints, we call the API with an internal mechanism.
  // For now, the console reads directly from DB / S3 where possible.
  return null
}

export async function fetchJobs(datasetId: string) {
  const customerId = await requireUserId()
  return db()
    .selectFrom("jobs")
    .selectAll()
    .where("customer_id", "=", customerId)
    .where("dataset_id", "=", datasetId)
    .orderBy("created_at", "desc")
    .execute()
}

export async function fetchJob(jobId: string) {
  const customerId = await requireUserId()
  return db()
    .selectFrom("jobs")
    .selectAll()
    .where("id", "=", jobId)
    .where("customer_id", "=", customerId)
    .executeTakeFirst()
}

export type SamplesResponse = {
  samples: Array<{ sample_id: string; text_preview: string; token_count: number }>
  total: number
}

export async function fetchRunSamples(
  jobId: string,
  offset = 0,
  limit = 25
): Promise<SamplesResponse> {
  // Call the API explorer endpoint
  const customerId = await requireUserId()
  // We need to call the API with auth — use internal fetch with a service key
  // For now, call the API directly (same host)
  const r = await fetch(
    `${API_BASE}/v1/jobs/${jobId}/samples?offset=${offset}&limit=${limit}`,
    {
      headers: await getAuthHeaders(),
    }
  )
  if (!r.ok) return { samples: [], total: 0 }
  return r.json()
}

export async function fetchSampleActivations(
  jobId: string,
  sampleId: string
): Promise<{ activations: Array<{ token_pos: number; token_str: string; feature_id: number; value: number }> }> {
  const r = await fetch(
    `${API_BASE}/v1/jobs/${jobId}/samples/${sampleId}/activations`,
    {
      headers: await getAuthHeaders(),
    }
  )
  if (!r.ok) return { activations: [] }
  return r.json()
}

export async function fetchFeatureExplanations(
  modelId: string,
  saeId: string,
  featureIds: number[]
): Promise<Record<number, string>> {
  if (featureIds.length === 0) return {}
  try {
    const params = new URLSearchParams({
      model_id: modelId,
      sae_id: saeId,
      feature_indices: featureIds.join(","),
    })
    const r = await fetch(`${API_BASE}/v1/explanations?${params}`)
    if (!r.ok) return {}
    const data = await r.json()
    return data.descriptions || {}
  } catch {
    return {}
  }
}

// Helper: get an auth header by finding an active API key for this customer
async function getAuthHeaders(): Promise<Record<string, string>> {
  // The console server actions run server-side — they share the DB with the API.
  // But the API requires a Bearer token. We'll use a special internal header
  // that the API recognizes, or find the user's key prefix and reconstruct.
  //
  // Simplest approach: the console .env has an admin API key for internal calls.
  const adminKey = process.env.ADMIN_API_KEY
  if (adminKey) {
    return { Authorization: `Bearer ${adminKey}` }
  }
  // Fallback: no auth (won't work for protected endpoints)
  return {}
}
