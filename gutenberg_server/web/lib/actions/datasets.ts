"use server"

import { db } from "@/lib/db"
import { requireUserId } from "@/lib/actions/auth"

export async function fetchDatasets() {
  const customerId = await requireUserId()
  return db()
    .selectFrom("datasets")
    .selectAll()
    .where("customer_id", "=", customerId)
    .orderBy("created_at", "desc")
    .execute()
}

export async function fetchDataset(id: string) {
  const customerId = await requireUserId()
  return db()
    .selectFrom("datasets")
    .selectAll()
    .where("id", "=", id)
    .where("customer_id", "=", customerId)
    .executeTakeFirst()
}

export async function getUploadUrl(filename: string): Promise<{
  dataset_id: string
  upload_url: string
}> {
  const { S3Client, PutObjectCommand } = await import("@aws-sdk/client-s3")
  const { getSignedUrl } = await import("@aws-sdk/s3-request-presigner")

  const customerId = await requireUserId()
  const datasetId = crypto.randomUUID()
  const s3Key = `api/customers/${customerId}/datasets/${datasetId}/${filename}`

  // Insert dataset record
  await db()
    .insertInto("datasets")
    .values({
      id: datasetId,
      customer_id: customerId,
      name: filename,
      s3_key: s3Key,
    })
    .execute()

  // Generate presigned upload URL
  const client = new S3Client({
    region: process.env.S3_REGION || "us-west-1",
    credentials: {
      accessKeyId: process.env.AWS_ACCESS_KEY_ID || "",
      secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY || "",
    },
  })

  const command = new PutObjectCommand({
    Bucket: process.env.S3_BUCKET || "gutenbergdev",
    Key: s3Key,
    ContentType: "application/octet-stream",
  })

  const uploadUrl = await getSignedUrl(client, command, { expiresIn: 3600 })

  return { dataset_id: datasetId, upload_url: uploadUrl }
}

export async function fetchJobs(datasetId?: string) {
  const customerId = await requireUserId()
  let query = db()
    .selectFrom("jobs")
    .selectAll()
    .where("customer_id", "=", customerId)
    .orderBy("created_at", "desc")

  if (datasetId) {
    query = query.where("dataset_id", "=", datasetId)
  }

  return query.execute()
}
