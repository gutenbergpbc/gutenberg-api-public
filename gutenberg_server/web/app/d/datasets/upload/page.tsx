"use client"

import { useState, useCallback } from "react"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Upload, File, X, CheckCircle, AlertCircle } from "lucide-react"
import { getUploadUrl } from "@/lib/actions/datasets"

export default function UploadPage() {
  const router = useRouter()
  const [file, setFile] = useState<File | null>(null)
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    setError(null)
    const f = e.dataTransfer.files[0]
    if (f && (f.name.endsWith(".parquet") || f.name.endsWith(".csv"))) {
      setFile(f)
    } else {
      setError("Please upload a .parquet or .csv file")
    }
  }, [])

  const handleFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const f = e.target.files?.[0]
      if (f) {
        setFile(f)
        setError(null)
      }
    },
    []
  )

  async function handleUpload() {
    if (!file) return
    setUploading(true)
    setError(null)

    try {
      // 1. Get presigned URL from server
      const { dataset_id, upload_url } = await getUploadUrl(file.name)

      // 2. PUT file to S3
      const response = await fetch(upload_url, {
        method: "PUT",
        body: file,
        headers: { "Content-Type": "application/octet-stream" },
      })

      if (!response.ok) {
        throw new Error(`Upload failed: ${response.statusText}`)
      }

      // 3. Redirect to dataset detail
      router.push(`/d/datasets/${dataset_id}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed")
      setUploading(false)
    }
  }

  return (
    <div className="max-w-xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Upload Dataset</h1>
        <p className="text-muted-foreground">
          Upload a parquet or CSV file with a text column.
        </p>
      </div>

      <Card>
        <CardContent className="p-6">
          <div
            className={`border-2 border-dashed rounded-lg p-12 text-center transition-colors ${
              dragging
                ? "border-primary bg-primary/5"
                : "border-border hover:border-primary/50"
            }`}
            onDragOver={(e) => {
              e.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            {file ? (
              <div className="flex items-center justify-center gap-3">
                <File className="h-8 w-8 text-muted-foreground" />
                <div className="text-left">
                  <p className="font-medium">{file.name}</p>
                  <p className="text-sm text-muted-foreground">
                    {(file.size / 1024 / 1024).toFixed(1)} MB
                  </p>
                </div>
                <Button variant="ghost" size="sm" onClick={() => setFile(null)}>
                  <X className="h-4 w-4" />
                </Button>
              </div>
            ) : (
              <>
                <Upload className="h-10 w-10 mx-auto text-muted-foreground mb-3" />
                <p className="text-muted-foreground mb-2">
                  Drag and drop your file here, or
                </p>
                <label className="cursor-pointer">
                  <span className="text-primary hover:underline">browse</span>
                  <input
                    type="file"
                    className="hidden"
                    accept=".parquet,.csv"
                    onChange={handleFileSelect}
                  />
                </label>
                <p className="text-xs text-muted-foreground mt-2">
                  .parquet or .csv (max 500MB)
                </p>
              </>
            )}
          </div>

          {error && (
            <div className="flex items-center gap-2 mt-3 text-sm text-red-500">
              <AlertCircle className="h-4 w-4" />
              {error}
            </div>
          )}

          {file && (
            <Button
              className="w-full mt-4"
              onClick={handleUpload}
              disabled={uploading}
            >
              {uploading ? "Uploading..." : "Upload"}
            </Button>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
