"use server"

const API_BASE = process.env.API_BASE_URL || "https://api.gutenberg.ai"

/**
 * Fetch a dataset and its jobs/experiments via the public API (no auth).
 * Returns null if the dataset is not public.
 */
export async function fetchDatasetPublic(datasetId: string) {
  try {
    const r = await fetch(`${API_BASE}/v1/datasets/${datasetId}`, {
      cache: "no-store",
    })
    if (!r.ok) return null
    const data = await r.json()
    if (data.permission !== "viewer" && data.permission !== "owner") return null

    return {
      dataset: {
        id: data.dataset_id,
        name: data.name,
        sample_count: data.sample_count,
        size_bytes: data.size_bytes,
        created_at: data.created_at,
        is_public: data.is_public,
      },
      jobs: (data.jobs || []).map((j: any) => ({
        id: j.job_id,
        model_id: j.model_id,
        sae_id: j.sae_id,
        status: j.status,
        rows_total: j.rows_total,
        rows_processed: j.rows_processed,
        created_at: j.created_at,
        completed_at: j.completed_at,
      })),
      experiments: (data.experiments || []).map((e: any) => ({
        id: e.experiment_id,
        name: e.name,
        status: e.status,
        target_column: e.target_column,
        scoring_method: e.scoring_method,
        summary: e.summary,
        created_at: e.created_at,
      })),
    }
  } catch {
    return null
  }
}

/**
 * Fetch experiment by ID via the public API (no auth).
 */
export async function fetchExperimentPublic(experimentId: string) {
  try {
    const r = await fetch(`${API_BASE}/v1/experiments/${experimentId}`, {
      cache: "no-store",
    })
    if (!r.ok) return null
    const data = await r.json()
    return {
      id: data.experiment_id,
      name: data.name,
      description: data.description,
      status: data.status,
      target_column: data.target_column,
      target_column_type: data.target_column_type,
      scoring_method: data.scoring_method,
      activation_aggregation: data.activation_aggregation,
      summary: data.summary,
      created_at: data.created_at,
    }
  } catch {
    return null
  }
}

/**
 * Fetch experiment features via the public API (no auth).
 */
export async function fetchExperimentFeaturesPublic(experimentId: string) {
  try {
    const r = await fetch(
      `${API_BASE}/v1/experiments/${experimentId}/features`,
      { cache: "no-store" }
    )
    if (!r.ok) return []
    const data = await r.json()
    return data.features || []
  } catch {
    return []
  }
}

/**
 * Fetch experiment examples via the public API (no auth).
 */
export async function fetchExperimentExamplesPublic(experimentId: string) {
  try {
    // Get features first to know which feature_ids to fetch examples for
    const features = await fetchExperimentFeaturesPublic(experimentId)
    const featureIds = features.slice(0, 20).map((f: any) => f.feature_id)

    const examples: any[] = []
    await Promise.all(
      featureIds.map(async (fid: number) => {
        const r = await fetch(
          `${API_BASE}/v1/experiments/${experimentId}/features/${fid}/examples`,
          { cache: "no-store" }
        )
        if (r.ok) {
          const data = await r.json()
          for (const ex of data.examples || []) {
            examples.push({ ...ex, feature_id: fid })
          }
        }
      })
    )
    return examples
  } catch {
    return []
  }
}
