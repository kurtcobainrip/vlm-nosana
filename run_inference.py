import os
import sys
import yaml
import argparse
from PIL import Image, ImageDraw
from client import NosanaVLMClient

def load_config(config_path="config.yaml"):
    """Load configuration from YAML file."""
    if not os.path.exists(config_path):
        print(f"Config file not found at {config_path}. Using default local settings.")
        return {
            "nosana_node_url": "http://localhost:11434",
            "model_name": "llava",
            "api_key": ""
        }
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def create_sample_image(filename="sample_image.jpg"):
    """Creates a sample image with simple shapes for demonstration if none is provided."""
    print(f"No image supplied. Creating a dummy test image: {filename}...")
    img = Image.new('RGB', (400, 400), color=(73, 109, 137))
    d = ImageDraw.Draw(img)
    # Draw a yellow circle
    d.ellipse([(150, 150), (250, 250)], fill=(255, 255, 0), outline=(255, 255, 255))
    # Draw a white rectangle
    d.rectangle([(50, 50), (100, 100)], fill=(255, 255, 255))
    # Draw some text
    d.text((10, 350), "Nosana VLM Test Image", fill=(255, 255, 255))
    img.save(filename)
    return filename

def main():
    parser = argparse.ArgumentParser(description="Run VLM inference on a Nosana node.")
    parser.add_argument("--image", type=str, help="Path to the image file to analyze.")
    parser.add_argument("--prompt", type=str, default="Describe what you see in this image in detail.", 
                        help="Prompt to ask the VLM.")
    parser.add_argument("--system", type=str, default="You are a helpful VLM assistant running on a Nosana node.",
                        help="System prompt for instructions.")
    parser.add_argument("--config", type=str, default="config.yaml", help="Path to configuration file.")
    
    args = parser.parse_args()
    
    # 1. Load config
    config = load_config(args.config)
    node_url = config.get("nosana_node_url", "http://localhost:11434")
    model_name = config.get("model_name", "llava")
    api_key = config.get("api_key", "")
    
    # 2. Get or create image
    image_path = args.image
    if not image_path:
        image_path = create_sample_image()
    elif not os.path.exists(image_path):
        print(f"Error: Specified image file not found: {image_path}", file=sys.stderr)
        sys.exit(1)
        
    print(f"\n--- VLM Job Parameters ---")
    print(f"Nosana Node URL: {node_url}")
    print(f"VLM Model Name:  {model_name}")
    print(f"Image File:      {image_path}")
    print(f"Prompt:          {args.prompt}")
    print(f"--------------------------\n")
    
    # 3. Instantiate client
    try:
        client = NosanaVLMClient(
            node_url=node_url,
            model_name=model_name,
            api_key=api_key
        )
    except Exception as e:
        print(f"Failed to initialize Nosana VLM Client: {e}", file=sys.stderr)
        sys.exit(1)
        
    # 4. Perform analysis
    print("Sending request to Nosana node... (this may take a few seconds)")
    try:
        response = client.chat(
            prompt=args.prompt,
            image_source=image_path,
            system_prompt=args.system
        )
        print("\n--- Nosana VLM Response ---")
        print(response)
        print("----------------------------\n")
    except Exception as e:
        print(f"\nError running VLM inference: {e}", file=sys.stderr)
        print("\nEnsure that:")
        print("1. Your Nosana VLM node is active and healthy.")
        print(f"2. The URL '{node_url}' is correct and reachable.")
        print(f"3. The model '{model_name}' is fully loaded on the node.")
        sys.exit(1)

if __name__ == "__main__":
    main()
