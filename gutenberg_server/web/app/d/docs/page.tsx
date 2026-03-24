import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"

export default function DocsPage() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">API Reference</h1>
        <p className="text-muted-foreground">
          Base URL:{" "}
          <code className="bg-muted px-1.5 py-0.5 rounded text-sm">
            https://api.gutenberg.ai
          </code>
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Authentication</CardTitle>
          <CardDescription>
            All requests require an API key in the Authorization header.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="bg-muted p-4 rounded text-sm font-mono">
{`curl https://api.gutenberg.ai/v1/models \\
  -H "Authorization: Bearer gtn_your_key_here"`}
          </pre>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">POST /v1/activations</CardTitle>
          <CardDescription>
            Extract SAE activations for a text string (synchronous).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <p className="text-sm font-medium mb-2">Request</p>
            <pre className="bg-muted p-4 rounded text-sm font-mono">
{`{
  "text": "The cat sat on the mat",
  "model_id": "google/gemma-3-12b-it",
  "top_k": 10
}`}
            </pre>
          </div>
          <div>
            <p className="text-sm font-medium mb-2">Response</p>
            <pre className="bg-muted p-4 rounded text-sm font-mono">
{`{
  "tokens": [
    {
      "pos": 0,
      "token": "The",
      "features": [
        {"id": 4712, "value": 8.34},
        {"id": 891, "value": 6.21}
      ]
    }
  ],
  "model_id": "google/gemma-3-12b-it",
  "sae_id": "layer_24_width_262k_l0_medium",
  "token_count": 6
}`}
            </pre>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">GET /v1/models</CardTitle>
          <CardDescription>
            List supported model + SAE combinations.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="bg-muted p-4 rounded text-sm font-mono">
{`curl https://api.gutenberg.ai/v1/models`}
          </pre>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">POST /v1/interpret</CardTitle>
          <CardDescription>
            Interpret a feature from token/activation examples.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="bg-muted p-4 rounded text-sm font-mono">
{`{
  "examples": [
    {
      "tokens": ["I", " like", " cats"],
      "activations": [0.0, 10.2, 0.0]
    }
  ]
}`}
          </pre>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Python SDK</CardTitle>
          <CardDescription>pip install gutenberg-python</CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="bg-muted p-4 rounded text-sm font-mono">
{`from gutenberg import gutenberg

client = gutenberg(api_key="gtn_your_key")

# Sync activations
result = client.activations(
    "Hello world",
    model_id="google/gemma-3-12b-it",
)

# Batch job
ds = client.datasets.upload("data.parquet")
job = client.jobs.create(dataset_id=ds.dataset_id)
client.jobs.wait(job.job_id)
client.jobs.download(job.job_id, "output.parquet")`}
          </pre>
        </CardContent>
      </Card>
    </div>
  )
}
