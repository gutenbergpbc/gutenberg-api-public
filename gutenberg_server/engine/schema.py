"""PyArrow schema for activation output. Matches datamodels/core.py::SAEFeatureActivation."""

import pyarrow as pa
import pyarrow.parquet as pq

ACTIVATION_SCHEMA = pa.schema([
    ("sample_id", pa.string()),
    ("token_pos", pa.int32()),
    ("token_str", pa.string()),
    ("sae_id", pa.string()),
    ("feature_id", pa.int32()),
    ("model_id", pa.string()),
    ("value", pa.float32()),
    ("activation_run_id", pa.string()),
])


def write_activations_parquet(activations: list[dict], output_path: str):
    """Write list of activation dicts to parquet with canonical schema."""
    if not activations:
        table = pa.table(
            {field.name: pa.array([], type=field.type) for field in ACTIVATION_SCHEMA},
            schema=ACTIVATION_SCHEMA,
        )
    else:
        arrays = {
            "sample_id": pa.array([a["sample_id"] for a in activations], type=pa.string()),
            "token_pos": pa.array([a["token_pos"] for a in activations], type=pa.int32()),
            "token_str": pa.array([a.get("token_str", "") for a in activations], type=pa.string()),
            "sae_id": pa.array([a["sae_id"] for a in activations], type=pa.string()),
            "feature_id": pa.array([a["feature_id"] for a in activations], type=pa.int32()),
            "model_id": pa.array([a["model_id"] for a in activations], type=pa.string()),
            "value": pa.array([a["value"] for a in activations], type=pa.float32()),
            "activation_run_id": pa.array(
                [a["activation_run_id"] for a in activations], type=pa.string()
            ),
        }
        table = pa.table(arrays, schema=ACTIVATION_SCHEMA)

    pq.write_table(table, output_path, compression="zstd")
    size_mb = pa.OSFile(output_path).size() / (1024 * 1024)
    print(f"Wrote {len(activations):,} activations to {output_path} ({size_mb:.1f} MB)")
