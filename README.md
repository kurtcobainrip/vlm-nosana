# Nosana VLM Integration Client

A lightweight, robust Python toolkit for deploying and calling Vision-Language Models (VLM) running on a decentralized **Nosana Node**.

Nosana is a decentralized GPU compute network built on Solana. This repository provides a job definition file to launch an Ollama instance serving a LLaVA model on a GPU provider node, alongside a Python client to query it via an OpenAI-compatible API.

---

## Folder Contents
- **`job-definition.json`**: The Nosana Job Configuration that launches the containerized Ollama VLM instance on the GPU network.
- **`docker-compose.yml`**: Docker/Podman compose configuration to run and test the VLM node locally.
- **`start_local.bat`**: Windows batch helper script to automatically detect and run the VLM container using either Docker or Podman.
- **`mqtt_vlm_bridge.py`**: Python script that bridges MQTT raw events (subscribes to `tapway/raw_event/#`), processes frames using the Nosana VLM node, and publishes answers to `vlm/response`.
- **`evaluate.py`**: Batch evaluation script to analyze and extract ISO container details (Container ID, ISO Code, Owner, Door Status, Color) from images in a target directory (like `/images/model/containerimages`).
- **`create_dummy_containers.py`**: Helper script to generate mock shipping container images for local evaluation.
- **`client.py`**: A Python module containing `NosanaVLMClient`, which interfaces with the VLM on the node.
- **`run_inference.py`**: A command-line script to test VLM inference on images using local files or dummy images.
- **`config.yaml`**: Configuration settings file containing the node URL and model parameters.
- **`requirements.txt`**: Package dependencies (`openai`, `pillow`, `pyyaml`, `requests`).

---

## 1. Quick Setup & Installation

Before running the client, ensure you have Python 3.8+ installed, then run:

```bash
pip install -r requirements.txt
```

---

## 2. Running Locally with Docker or Podman

Before deploying to the decentralized Nosana network, you can run and test the VLM service locally.

### Automated Local Startup (Windows)
We provide a helper batch script that automatically detects whether you have Docker or Podman installed, configures the environment, and launches the container for you:
```cmd
start_local.bat
```

### Manual Configuration

#### Using Docker Compose
1. Ensure Docker and the Nvidia Container Toolkit are installed if you want GPU acceleration.
2. Spin up the container:
   ```bash
   docker compose up -d
   ```
3. Once running, the service exposes the endpoint locally at `http://localhost:11434`.

### Using Podman
For Podman setups (such as in secure or rootless environments), you can run it via `podman-compose` or directly:

1. **Using Podman Compose:**
   ```bash
   podman-compose up -d
   ```
2. **Using the Podman CLI directly (with GPU support):**
   ```bash
   podman volume create ollama_storage
   podman run -d --name nosana-vlm-local \
     -p 11434:11434 \
     --device nvidia.com/gpu=all \
     -v ollama_storage:/root/.ollama \
     docker.io/ollama/ollama:latest \
     /bin/sh -c "ollama serve & sleep 5 && ollama pull llava && wait"
   ```

*Note: In `config.yaml`, the default `nosana_node_url` is set to `"http://localhost:11434"`, which routes directly to this local Docker/Podman node.*

---

## 3. Deploying a VLM Node on Nosana

To run the VLM on the Nosana Network, you need to submit the job definition.

1. **Install the Nosana CLI:**
   Refer to the [Nosana Installation Guide](https://learn.nosana.com) to set up the CLI and your Solana wallet.

2. **Acquire GPU Compute on the Marketplace:**
   Post your job to the appropriate market using the CLI:
   ```bash
   nosana job post --file job-definition.json --market <MARKET_ADDRESS>
   ```
   *(Replace `<MARKET_ADDRESS>` with the correct GPU market address obtained from the Nosana Dashboard).*

3. **Get the Endpoint URL:**
   Once a GPU provider takes the job and sets up the container, the Nosana Dashboard or the CLI command output will show your node's URL (e.g., `https://<node-id>.node.k8s.prd.nos.ci`).

4. **Update Configuration:**
   Open `config.yaml` and set the `nosana_node_url` to the URL provided by your Nosana node.
   ```yaml
   nosana_node_url: "https://<your-node-id>.node.k8s.prd.nos.ci"
   model_name: "llava"
   ```

---

## 4. Running VLM Inference

You can run VLM queries using the CLI script.

### Simple Test (Creates a Dummy Image Automatically)
```bash
python run_inference.py --prompt "What is this image and what shapes are inside it?"
```

### Run on a Real Image
```bash
python run_inference.py --image path/to/your/image.jpg --prompt "Describe the colors and objects present."
```

### Overriding System Instructions
```bash
python run_inference.py --image scene.jpg --prompt "Is anyone in this scene not wearing a helmet?" --system "You are a safety officer. Scan the image for headgear violations."
```

---

## 5. Running the MQTT to Nosana VLM Bridge

The bridge script subscribes to an MQTT input topic (e.g. `tapway/raw_event/#`), processes base64 image frames, sends them to the Nosana VLM node, and publishes the VLM response to an output topic (`vlm/response`).

### Running the Bridge:
1. Ensure your MQTT Broker (like Mosquitto) is running and reachable.
2. Configure settings under the `mqtt:` section in `config.yaml` (broker host, port, credentials, input/output topics, prompt).
3. Start the bridge program:
   ```bash
   python mqtt_vlm_bridge.py
   ```

### Event Payload Structure (Subscribed on `tapway/raw_event/#`):
The bridge expects raw events with a base64 image frame:
```json
{
  "eventTimeStamp": "2026-07-09T23:00:00.000Z",
  "siteID": "Site-A",
  "cameraID": "Camera-01",
  "frame": "data:image/jpeg;base64,/9j/4AAQSkZJR..."
}
```

### Analysis Payload Structure (Published on `vlm/response`):
The bridge outputs analysis results:
```json
{
  "eventTimeStamp": "2026-07-09T23:00:00.000Z",
  "siteID": "Site-A",
  "cameraID": "Camera-01",
  "original_topic": "tapway/raw_event/camera-01",
  "vlm_response": "The image shows a worker in a warehouse. The worker is wearing a high-visibility yellow vest and a white safety helmet.",
  "processedTimeStamp": "2026-07-09T23:00:05.123Z",
  "inference_duration_sec": 1.234
}
```

---

---

## 6. Evaluating Container Images in Batch (/images/model/containerimages)

To evaluate if an open-source VLM running on a Nosana node can successfully extract container numbers, ISO codes, owner codes, and door statuses, you can run the batch evaluation tool.

### Running with Mock Data
1. Generate test images representing different container setups (colors, IDs, doors):
   ```bash
   python create_dummy_containers.py
   ```
   This creates a local `images/` directory containing three generated shipping container images.

2. Run the evaluation script targeting this local directory:
   ```bash
   python evaluate.py images
   ```

### Running with Production Data on `/images/model/containerimages`
If you are running the evaluation on the system storing your target container images at `/images/model/containerimages`:
1. Execute the evaluation script directly (it defaults to `/images/model/containerimages`):
   ```bash
   python evaluate.py
   ```
   *Alternatively, pass the path explicitly:*
   ```bash
   python evaluate.py /images/model/containerimages
   ```

2. **Result Analysis**: The script outputs step-by-step progress and writes a detailed file: `evaluation_results.csv` containing:
   - File Name
   - Execution Latency (seconds)
   - Extracted Container Number
   - Extracted Owner Code (e.g. MSK)
   - Extracted ISO Code (e.g. 45G1)
   - Container Color
   - Door status (Open/Closed)
   - Raw model response (for qualitative error analysis)

---

## 7. Programmatic Usage in Python

You can easily integrate the VLM client into your existing Python applications (e.g., alert engines, notifications):

```python
from client import NosanaVLMClient

# Initialize client
client = NosanaVLMClient(
    node_url="https://<node-id>.node.k8s.prd.nos.ci",
    model_name="llava"
)

# Run VLM query with local image path
result = client.chat(
    prompt="Does the person in this image wear a high-visibility safety vest?",
    image_source="worker.jpg"
)

print("VLM Answer:", result)
```



