import os
import sys
import json
import csv
import time
import yaml
import logging
from datetime import datetime

# Ensure directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from client import NosanaVLMClient

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def load_config(config_path="config.yaml"):
    if not os.path.exists(config_path):
        logging.error(f"Config file not found: {config_path}")
        sys.exit(1)
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def run_evaluation():
    # 1. Load config
    config = load_config()
    node_url = config.get("nosana_node_url", "http://localhost:11434")
    model_name = config.get("model_name", "llava")
    api_key = config.get("api_key", "")
    
    # Check default directory from command line or config
    default_dir = "/images/model/containerimages"
    # Fallback to local 'images' directory if the default does not exist
    image_dir = sys.argv[1] if len(sys.argv) > 1 else default_dir
    
    if not os.path.exists(image_dir):
        logging.warning(f"Target directory '{image_dir}' does not exist.")
        # Attempt to find standard Windows/local equivalent for user convenience
        local_fallback = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
        if os.path.exists(local_fallback):
            image_dir = local_fallback
            logging.info(f"Using local fallback directory: {image_dir}")
        else:
            logging.error(f"No valid image directory found. Please create '{default_dir}' or specify a path as an argument.")
            sys.exit(1)

    logging.info(f"Target directory for evaluation: {image_dir}")
    
    # 2. Find all images
    valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
    image_files = [f for f in os.listdir(image_dir) if f.lower().endswith(valid_extensions)]
    
    if not image_files:
        logging.warning(f"No image files found in '{image_dir}'. Exiting.")
        sys.exit(0)
        
    logging.info(f"Found {len(image_files)} images to evaluate.")

    # 3. Initialize Nosana VLM Client
    logging.info(f"Connecting to Nosana VLM Node at: {node_url}")
    client = NosanaVLMClient(
        node_url=node_url,
        model_name=model_name,
        api_key=api_key
    )

    # 4. Formulate specific structured prompt for container information
    system_prompt = (
        "You are an expert container terminal logistics assistant. "
        "Your task is to accurately read and extract ISO container details from images."
    )
    
    user_prompt = (
        "Analyze the shipping container in this image and extract the following details. "
        "You must return ONLY a JSON block with the following keys, and no other text or explanation:\n"
        "{\n"
        "  \"container_number\": \"ISO container number (4 letters prefix, 6 digits + 1 check digit, e.g. MSKU1234567)\",\n"
        "  \"owner_code\": \"The 3-letter owner code (the first 3 letters of the container number, e.g. MSK)\",\n"
        "  \"iso_code\": \"The 4-character ISO type/size code if visible (e.g. 22G1, 45G1, 45R1)\",\n"
        "  \"container_color\": \"Color of the container\",\n"
        "  \"door_status\": \"Are the container doors Open, Closed, or Not Visible?\"\n"
        "}"
    )

    # 5. Process images
    results = []
    output_csv = "evaluation_results.csv"
    
    print("\n--- Starting Batch VLM Evaluation ---")
    
    for idx, filename in enumerate(image_files, start=1):
        file_path = os.path.join(image_dir, filename)
        logging.info(f"[{idx}/{len(image_files)}] Processing: {filename}")
        
        start_time = time.time()
        vlm_raw_response = None
        parsed_data = {
            "container_number": "N/A",
            "owner_code": "N/A",
            "iso_code": "N/A",
            "container_color": "N/A",
            "door_status": "N/A"
        }
        
        status = "Success"
        try:
            # Query VLM node
            vlm_raw_response = client.chat(
                prompt=user_prompt,
                image_source=file_path,
                system_prompt=system_prompt,
                temperature=0.1  # Low temperature for extraction accuracy
            )
            
            # Clean and parse JSON
            clean_text = vlm_raw_response.strip()
            if clean_text.startswith("```json"):
                clean_text = clean_text[7:-3].strip()
            elif clean_text.startswith("```"):
                clean_text = clean_text[3:-3].strip()
                
            parsed_data = json.loads(clean_text)
            
        except json.JSONDecodeError:
            logging.warning(f"VLM did not return valid JSON for {filename}. Storing raw response.")
            status = "JSON Parsing Failure"
        except Exception as e:
            logging.error(f"Inference failed for {filename}: {e}")
            status = f"Inference Error: {str(e)}"
            
        latency = time.time() - start_time
        
        # Collect result row
        row = {
            "filename": filename,
            "status": status,
            "latency_seconds": round(latency, 3),
            "container_number": parsed_data.get("container_number", "N/A"),
            "owner_code": parsed_data.get("owner_code", "N/A"),
            "iso_code": parsed_data.get("iso_code", "N/A"),
            "container_color": parsed_data.get("container_color", "N/A"),
            "door_status": parsed_data.get("door_status", "N/A"),
            "raw_response": vlm_raw_response or "N/A"
        }
        results.append(row)
        
        # Immediate print results
        print(f"  > Status: {status} | Latency: {latency:.2f}s")
        if status == "Success":
            print(f"  > Extracted Container No: {row['container_number']} | Owner: {row['owner_code']} | ISO: {row['iso_code']}")
        print()

    # 6. Save results to CSV
    csv_headers = ["filename", "status", "latency_seconds", "container_number", "owner_code", "iso_code", "container_color", "door_status", "raw_response"]
    try:
        with open(output_csv, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=csv_headers)
            writer.writeheader()
            writer.writerows(results)
        logging.info(f"Saved evaluation results to: {output_csv}")
    except Exception as e:
        logging.error(f"Failed to write CSV results: {e}")

    # 7. Print summary statistics
    successful_runs = [r for r in results if r["status"] == "Success"]
    success_rate = (len(successful_runs) / len(results)) * 100 if results else 0
    avg_latency = sum(r["latency_seconds"] for r in results) / len(results) if results else 0
    
    print("\n================ EVALUATION SUMMARY ================")
    print(f"Total Images Evaluated: {len(results)}")
    print(f"Successful Extractions: {len(successful_runs)} ({success_rate:.1f}%)")
    print(f"Average Latency:        {avg_latency:.2f} seconds")
    print(f"Report Location:        {os.path.abspath(output_csv)}")
    print("====================================================")

if __name__ == "__main__":
    run_evaluation()
