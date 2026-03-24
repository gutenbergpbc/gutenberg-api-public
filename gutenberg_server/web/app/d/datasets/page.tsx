import { getUserId } from "@/lib/actions/auth"
import { redirect } from "next/navigation"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
} from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Plus, Database } from "lucide-react"
import { fetchDatasets } from "@/lib/actions/datasets"

export default async function DatasetsPage() {
  const userId = await getUserId()
  if (!userId) redirect("/")
  const datasets = await fetchDatasets()

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Datasets</h1>
          <p className="text-muted-foreground">
            Upload and manage your text datasets.
          </p>
        </div>
        <Link href="/d/datasets/upload">
          <Button size="sm">
            <Plus className="h-4 w-4 mr-1" />
            Upload
          </Button>
        </Link>
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Samples</TableHead>
                <TableHead>Size</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {datasets.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={4}
                    className="text-center text-muted-foreground py-12"
                  >
                    <Database className="h-8 w-8 mx-auto mb-2 opacity-50" />
                    No datasets yet. Upload your first one.
                  </TableCell>
                </TableRow>
              ) : (
                datasets.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell>
                      <Link
                        href={`/d/datasets/${d.id}`}
                        className="font-medium hover:underline"
                      >
                        {d.name || "Untitled"}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {d.sample_count?.toLocaleString() ?? "—"}
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {d.size_bytes
                        ? `${(d.size_bytes / 1024 / 1024).toFixed(1)} MB`
                        : "—"}
                    </TableCell>
                    <TableCell className="text-muted-foreground text-sm">
                      {new Date(d.created_at).toLocaleDateString()}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}
