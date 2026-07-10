import base64
import os
import logging
from io import BytesIO
from PIL import Image
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class NosanaVLMClient:
    """
    Client for interacting with a Vision-Language Model (VLM) running on a Nosana node.
    Supports OpenAI-compatible APIs served by backends like Ollama or vLLM.
    """
    def __init__(self, node_url: str, model_name: str = "llava", api_key: str = "nosana"):
        """
        Initialize the Nosana VLM Client.
        
        :param node_url: Base URL of the Nosana node (e.g. 'https://<node-id>.node.k8s.prd.nos.ci' 
                         or local 'http://localhost:11434')
        :param model_name: Name of the VLM model deployed (e.g., 'llava', 'phi3:vision')
        :param api_key: API Key if authentication is required by a proxy/gateway (default: 'nosana')
        """
        # Ensure the node URL has a proper suffix for OpenAI compatibility.
        # Ollama's OpenAI endpoint is at /v1. vLLM also serves /v1.
        self.node_url = node_url.strip()
        
        # Strip trailing slash if present
        if self.node_url.endswith('/'):
            self.node_url = self.node_url[:-1]
            
        # Append /v1 if not present in the URL, unless it already contains it
        if not self.node_url.endswith('/v1') and '/v1' not in self.node_url:
            self.base_url = f"{self.node_url}/v1"
        else:
            self.base_url = self.node_url
            
        self.model_name = model_name
        self.api_key = api_key or "nosana"
        
        logging.info(f"Connecting Nosana VLM client to: {self.base_url}")
        logging.info(f"Target VLM Model: {self.model_name}")
        
        # Initialize OpenAI client pointing to the Nosana node base URL
        self.client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key
        )

    @staticmethod
    def encode_image(image_source) -> str:
        """
        Encode an image to a base64 string.
        
        :param image_source: Can be a filepath (str), PIL.Image, or bytes.
        :return: Base64 encoded string of the image.
        """
        if isinstance(image_source, str):
            if not os.path.exists(image_source):
                raise FileNotFoundError(f"Image file not found: {image_source}")
            with open(image_source, "rb") as image_file:
                image_bytes = image_file.read()
        elif isinstance(image_source, bytes):
            image_bytes = image_source
        elif isinstance(image_source, Image.Image):
            buffered = BytesIO()
            # Default to JPEG format for encoding
            image_source.save(buffered, format="JPEG")
            image_bytes = buffered.getvalue()
        else:
            raise TypeError("Unsupported image source type. Must be file path, bytes, or PIL Image.")

        return base64.b64encode(image_bytes).decode('utf-8')

    @staticmethod
    def get_mime_type(image_source) -> str:
        """
        Determine the MIME type of the image. Default to image/jpeg if unknown.
        """
        if isinstance(image_source, str):
            ext = os.path.splitext(image_source)[1].lower()
            if ext in ['.png']:
                return "image/png"
            elif ext in ['.gif']:
                return "image/gif"
            elif ext in ['.webp']:
                return "image/webp"
        return "image/jpeg"

    def chat(self, prompt: str, image_source, system_prompt: str = None, temperature: float = 0.2, max_tokens: int = 512) -> str:
        """
        Send a multimodal chat completion request to the VLM node.
        
        :param prompt: The instruction or query about the image.
        :param image_source: The image input (filepath, PIL.Image, or raw bytes).
        :param system_prompt: Optional system instructions for the VLM.
        :param temperature: Sampling temperature (default 0.2).
        :param max_tokens: Maximum tokens to generate (default 512).
        :return: String response from the VLM.
        """
        try:
            # 1. Encode image to base64
            base64_image = self.encode_image(image_source)
            mime_type = self.get_mime_type(image_source)
            
            # Create the data URI for the image
            image_data_url = f"data:{mime_type};base64,{base64_image}"
            
            # 2. Build messages payload
            messages = []
            
            if system_prompt:
                messages.append({
                    "role": "system",
                    "content": system_prompt
                })
                
            messages.append({
                "role": "user",
                "content": [
                    {
                        "type": "text", 
                        "text": prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_data_url
                        }
                    }
                ]
            })
            
            logging.info(f"Sending VLM request to model '{self.model_name}'...")
            
            # 3. Create chat completion
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            # Extract response text
            result_text = response.choices[0].message.content
            return result_text
            
        except Exception as e:
            logging.error(f"Error communicating with Nosana VLM node: {str(e)}")
            raise e
