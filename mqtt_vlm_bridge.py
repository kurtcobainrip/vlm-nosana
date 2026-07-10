import os
import sys
import json
import yaml
import base64
import logging
import time
from datetime import datetime
import paho.mqtt.client as mqtt

# Ensure directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from client import NosanaVLMClient

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class MQTTToNosanaVLMBridge:
    def __init__(self, config_path="config.yaml"):
        # 1. Load config
        self.config_path = config_path
        self.config = self.load_config()
        
        # 2. Extract settings
        self.vlm_url = self.config.get("nosana_node_url", "http://localhost:11434")
        self.model_name = self.config.get("model_name", "llava")
        self.api_key = self.config.get("api_key", "")
        
        mqtt_cfg = self.config.get("mqtt", {})
        self.broker = mqtt_cfg.get("broker", "localhost")
        self.port = mqtt_cfg.get("port", 1883)
        self.username = mqtt_cfg.get("username", "")
        self.password = mqtt_cfg.get("password", "")
        self.client_id = mqtt_cfg.get("client_id", "nosana_vlm_bridge")
        self.input_topic = mqtt_cfg.get("input_topic", "tapway/raw_event/#")
        self.output_topic = mqtt_cfg.get("output_topic", "vlm/response")
        # Determine active VLM task prompts from config
        self.active_task = self.config.get("active_task", "lorry_container")
        tasks_cfg = self.config.get("tasks", {})
        task_info = tasks_cfg.get(self.active_task, {})
        
        self.vlm_prompt = task_info.get("vlm_prompt", "Describe the image.")
        self.system_prompt = task_info.get("system_prompt", "")
        
        logging.info(f"Active Task: {self.active_task}")
        logging.info(f"Active Prompt: {self.vlm_prompt}")
        
        # 3. Initialize VLM Client
        logging.info("Initializing Nosana VLM Client...")
        self.vlm_client = NosanaVLMClient(
            node_url=self.vlm_url,
            model_name=self.model_name,
            api_key=self.api_key
        )
        
        # 4. Setup MQTT Client
        # Use CallbackAPIVersion.VERSION2 for compatibility with paho-mqtt 2.x
        self.mqtt_client = mqtt.Client(
            client_id=self.client_id,
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2
        )
        
        if self.username and self.password:
            self.mqtt_client.username_pw_set(self.username, self.password)
            
        self.mqtt_client.on_connect = self.on_connect
        self.mqtt_client.on_message = self.on_message
        self.mqtt_client.on_disconnect = self.on_disconnect

    def load_config(self):
        if not os.path.exists(self.config_path):
            logging.error(f"Config file not found: {self.config_path}")
            sys.exit(1)
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)

    def on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            logging.info(f"Connected to MQTT Broker: {self.broker}:{self.port}")
            self.mqtt_client.subscribe(self.input_topic)
            logging.info(f"Subscribed to input topic: {self.input_topic}")
        else:
            logging.error(f"Failed to connect to MQTT Broker, return code {rc}")

    def on_disconnect(self, client, userdata, flags, rc, properties=None):
        logging.warning("Disconnected from MQTT Broker. Attempting reconnect...")

    def extract_image_frame(self, event_data):
        """
        Extracts base64-encoded frame from event payload.
        Looks at the top-level 'frame', and falls back to nesting inside model fields.
        """
        # Look in top level
        if "frame" in event_data and isinstance(event_data["frame"], str):
            return event_data["frame"]
            
        # Search nested models (e.g. model-0, model-1, etc.)
        for key, value in event_data.items():
            if key.startswith("model-") and isinstance(value, dict):
                if "frame" in value and isinstance(value["frame"], str):
                    return value["frame"]
        return None

    def on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload.decode('utf-8', errors='ignore')
        
        logging.info(f"Received message on topic: {topic}")
        
        try:
            event_data = json.loads(payload)
        except json.JSONDecodeError:
            logging.error("Failed to decode payload as JSON. Skipping message.")
            return

        # Extract base64 image frame
        frame_b64 = self.extract_image_frame(event_data)
        if not frame_b64:
            logging.warning("No image frame found in MQTT payload. Skipping VLM processing.")
            return
            
        # Decode base64 frame to raw bytes for the VLM client
        try:
            # Strip header if base64 URI scheme exists (e.g. 'data:image/jpeg;base64,')
            if ',' in frame_b64:
                frame_b64 = frame_b64.split(',')[1]
            image_bytes = base64.b64decode(frame_b64)
        except Exception as e:
            logging.error(f"Failed to decode base64 frame: {str(e)}")
            return

        # Perform analysis via Nosana VLM Node
        logging.info("Sending decoded frame to Nosana VLM node...")
        start_time = time.time()
        try:
            vlm_response = self.vlm_client.chat(
                prompt=self.vlm_prompt,
                image_source=image_bytes,
                system_prompt=self.system_prompt
            )
            duration = time.time() - start_time
            logging.info(f"VLM analysis complete in {duration:.2f} seconds.")
        except Exception as e:
            logging.error(f"VLM node invocation failed: {str(e)}")
            return

        # Construct and publish VLM Response
        response_payload = {
            "eventTimeStamp": event_data.get("eventTimeStamp", datetime.now().isoformat()),
            "siteID": event_data.get("siteID", "unknown"),
            "cameraID": event_data.get("cameraID", "unknown"),
            "original_topic": topic,
            "vlm_response": vlm_response,
            "processedTimeStamp": datetime.now().isoformat(),
            "inference_duration_sec": round(duration, 3)
        }
        
        try:
            self.mqtt_client.publish(
                self.output_topic,
                json.dumps(response_payload, indent=2),
                qos=1
            )
            logging.info(f"Published response to topic: {self.output_topic}")
        except Exception as e:
            logging.error(f"Failed to publish VLM response to MQTT: {str(e)}")

    def start(self):
        try:
            logging.info(f"Connecting to MQTT Broker {self.broker}:{self.port}...")
            self.mqtt_client.connect(self.broker, self.port, 60)
            self.mqtt_client.loop_forever()
        except KeyboardInterrupt:
            logging.info("Stopping MQTT to Nosana VLM Bridge...")
        except Exception as e:
            logging.error(f"MQTT Bridge crash error: {str(e)}")
        finally:
            self.mqtt_client.disconnect()

if __name__ == "__main__":
    bridge = MQTTToNosanaVLMBridge()
    bridge.start()
