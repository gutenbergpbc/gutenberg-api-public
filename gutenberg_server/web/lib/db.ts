import { Pool } from "pg"
import { Generated, Kysely, PostgresDialect } from "kysely"

let _db: Kysely<Database> | null = null

export function db(): Kysely<Database> {
  if (!_db) {
    if (!process.env.DATABASE_URL) {
      throw new Error("DATABASE_URL env var is required")
    }
    _db = new Kysely<Database>({
      dialect: new PostgresDialect({
        pool: new Pool({ connectionString: process.env.DATABASE_URL, ssl: { rejectUnauthorized: false } }),
      }),
    })
  }
  return _db
}

interface Database {
  users: {
    id: Generated<string>
    email: string
    name: string | null
    credits_balance: Generated<number>
    password_hash: string | null
    is_anonymous: Generated<boolean>
    created_at: Generated<Date>
  }
  sessions: {
    id: Generated<string>
    user_id: string
    expires_at: Date
    is_active: Generated<boolean>
    created_at: Generated<Date>
  }
  api_keys: {
    id: Generated<string>
    customer_id: string
    key_hash: string
    key_prefix: string
    name: Generated<string>
    is_active: Generated<boolean>
    created_at: Generated<Date>
    last_used_at: Date | null
  }
  datasets: {
    id: Generated<string>
    customer_id: string
    name: string | null
    s3_key: string
    sample_count: number | null
    size_bytes: number | null
    created_at: Generated<Date>
  }
  jobs: {
    id: Generated<string>
    customer_id: string
    dataset_id: string | null
    model_id: string
    sae_id: string
    top_k: Generated<number>
    status: Generated<string>
    error: string | null
    activations_path: string | null
    rows_total: number | null
    rows_processed: Generated<number>
    created_at: Generated<Date>
    completed_at: Date | null
  }
  experiments: {
    id: Generated<string>
    customer_id: string
    job_id: string | null
    dataset_id: string | null
    name: string | null
    description: string | null
    target_column: string
    target_column_type: Generated<string>
    positive_value: string | null
    activation_aggregation: Generated<string>
    scoring_method: Generated<string>
    status: Generated<string>
    error: string | null
    summary: string | null
    created_at: Generated<Date>
  }
  experiment_features: {
    id: Generated<string>
    experiment_id: string
    feature_id: number
    score: number | null
    p_value: number | null
    rank: number | null
    n_samples: number | null
    explanation: string | null
    created_at: Generated<Date>
  }
  experiment_feature_examples: {
    id: Generated<string>
    experiment_id: string
    feature_id: number
    sample_id: string | null
    tokens: string[]
    values: number[]
  }
}
