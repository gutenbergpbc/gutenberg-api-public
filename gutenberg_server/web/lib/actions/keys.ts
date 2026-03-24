"use server"

import { requireUserId } from "@/lib/actions/auth"
import { db } from "@/lib/db"

export async function ensureCustomerAndKey(): Promise<{
  customerId: string
  firstKey: string | null
}> {
  const userId = await requireUserId()
  return { customerId: userId, firstKey: null }
}

export async function listKeys() {
  const userId = await requireUserId()

  return db()
    .selectFrom("api_keys")
    .select(["id", "key_prefix", "name", "is_active", "created_at", "last_used_at"])
    .where("customer_id", "=", userId)
    .orderBy("created_at", "desc")
    .execute()
}

export async function createKey(name: string): Promise<string> {
  const userId = await requireUserId()

  const crypto = await import("crypto")
  const rawKey = "gtn_" + crypto.randomBytes(32).toString("hex")
  const keyHash = crypto.createHash("sha256").update(rawKey).digest("hex")
  const keyPrefix = rawKey.slice(0, 12)

  await db()
    .insertInto("api_keys")
    .values({
      customer_id: userId,
      key_hash: keyHash,
      key_prefix: keyPrefix,
      name,
    })
    .execute()

  return rawKey
}

export async function revokeKey(keyId: string) {
  const userId = await requireUserId()

  await db()
    .updateTable("api_keys")
    .set({ is_active: false })
    .where("id", "=", keyId)
    .where("customer_id", "=", userId)
    .execute()
}
