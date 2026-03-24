"use server"

import { cookies } from "next/headers"
import { db } from "@/lib/db"

const API_BASE = process.env.API_BASE_URL || "https://api.gutenberg.ai"

export async function getUserId(): Promise<string | null> {
  const cookieStore = await cookies()
  const sessionId = cookieStore.get("gutenberg_session")?.value
  if (!sessionId) return null

  // Look up session in DB directly (server action has DB access)
  const session = await db()
    .selectFrom("sessions")
    .select("user_id")
    .where("id", "=", sessionId)
    .where("is_active", "=", true)
    .executeTakeFirst()

  return session?.user_id ?? null
}

export async function requireUserId(): Promise<string> {
  const userId = await getUserId()
  if (!userId) throw new Error("Not authenticated")
  return userId
}
