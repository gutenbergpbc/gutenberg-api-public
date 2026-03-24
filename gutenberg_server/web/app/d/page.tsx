import { getUserId } from "@/lib/actions/auth"
import { redirect } from "next/navigation"
import Link from "next/link"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Database, KeyRound, Terminal } from "lucide-react"

export default async function DashboardPage() {
  const userId = await getUserId()
  if (!userId) redirect("/")
  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Welcome to Gutenberg
        </h1>
        <p className="text-muted-foreground mt-1">
          Extract and explore SAE activations from language models.
        </p>
      </div>

      {/* Get Started */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Terminal className="h-5 w-5 text-muted-foreground" />
              <CardTitle className="text-base">1. Install the SDK</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <code className="block bg-muted px-3 py-2 rounded text-sm font-mono">
              pip install gutenberg-python
            </code>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Database className="h-5 w-5 text-muted-foreground" />
              <CardTitle className="text-base">2. Upload a dataset</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <CardDescription>
              Upload a parquet or CSV with a text column.
            </CardDescription>
            <Link href="/d/datasets/upload">
              <Button variant="outline" size="sm" className="mt-3">
                Upload dataset
              </Button>
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <KeyRound className="h-5 w-5 text-muted-foreground" />
              <CardTitle className="text-base">3. Get your API key</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <CardDescription>
              Use your key with the SDK or CLI.
            </CardDescription>
            <Link href="/d/keys">
              <Button variant="outline" size="sm" className="mt-3">
                View API keys
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Quick example */}
      <Card>
        <CardHeader>
          <CardTitle>Quick start</CardTitle>
          <CardDescription>
            Extract activations with a single API call
          </CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="bg-muted p-4 rounded-md text-sm font-mono overflow-x-auto">
{`from gutenberg import gutenberg

client = gutenberg(api_key="gtn_your_key_here")

result = client.activations(
    "The cat sat on the mat",
    model_id="google/gemma-3-12b-it",
    top_k=10,
)

for token in result.tokens:
    top = token.features[0]
    print(f"{token.token:>10}  feature={top.id}  value={top.value:.1f}")`}
          </pre>
        </CardContent>
      </Card>
    </div>
  )
}
