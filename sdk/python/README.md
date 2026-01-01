# EurW&B Python SDK

Python SDK for EurW&B - European Weights & Biases experiment tracking platform.

## Installation

```bash
pip install eurwb
```

## Quick Start

```python
import eurwb

# Initialize a run
run = eurwb.init(
    project="my-org/my-project",
    config={
        "learning_rate": 0.001,
        "batch_size": 32,
        "epochs": 10,
    }
)

# Log metrics during training
for epoch in range(10):
    loss = train_epoch()
    run.log({"loss": loss, "epoch": epoch})

# Log an artifact (model, dataset, etc.)
run.log_artifact("model.pt", name="trained-model", type="model")

# Finish the run
run.finish()
```

## Configuration

Set your API key and endpoint:

```python
eurwb.login(api_key="your-api-key")
```

Or via environment variables:

```bash
export EURWB_API_KEY=your-api-key
export EURWB_API_URL=https://api.eurwb.io
```

## Features

- **Experiment Tracking**: Log metrics, hyperparameters, and system info
- **Artifacts**: Version datasets, models, and files with lineage
- **EU-First**: Data residency in EU by default, GDPR compliant
- **Compatible API**: Familiar W&B-style interface

## License

Apache 2.0
