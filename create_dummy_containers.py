import os
from PIL import Image, ImageDraw

def create_container_image(filename, container_no, owner_code, iso_code, color, door_status):
    """Generates a dummy container image for testing VLM extraction capabilities."""
    os.makedirs("images", exist_ok=True)
    filepath = os.path.join("images", filename)
    
    # 1. Create base background image
    img = Image.new('RGB', (800, 600), color=color)
    d = ImageDraw.Draw(img)
    
    # 2. Draw container doors/lines
    # Left door outline
    d.rectangle([(50, 50), (395, 550)], outline=(30, 30, 30), width=5)
    # Right door outline
    d.rectangle([(405, 50), (750, 550)], outline=(30, 30, 30), width=5)
    
    # Draw hinges
    for y in [100, 300, 500]:
        # Left hinges
        d.rectangle([(30, y-10), (50, y+10)], fill=(128, 128, 128))
        # Right hinges
        d.rectangle([(750, y-10), (770, y+10)], fill=(128, 128, 128))
        
    # Draw locking bars
    d.rectangle([(200, 30), (215, 570)], fill=(192, 192, 192))
    d.rectangle([(600, 30), (615, 570)], fill=(192, 192, 192))
    
    # 3. Draw container text markings
    # Draw Owner Code and Serial Number
    d.text((430, 100), f"OWNER: {owner_code}", fill=(255, 255, 255))
    d.text((430, 140), f"ID: {container_no}", fill=(255, 255, 255))
    d.text((430, 180), f"ISO: {iso_code}", fill=(255, 255, 255))
    
    # Draw door status indication if open
    if door_status.lower() == "open":
        # Draw a gap/black rectangle showing open doors
        d.rectangle([(250, 100), (550, 500)], fill=(0, 0, 0))
        d.text((270, 280), "INSIDE CARGO AREA", fill=(100, 100, 100))
    else:
        d.text((430, 220), f"STATUS: DOORS CLOSED", fill=(255, 255, 255))
        
    img.save(filepath)
    print(f"Generated test container image: {filepath}")

def main():
    # Generate 3 dummy container images with different attributes
    create_container_image(
        filename="container_blue_closed.jpg",
        container_no="MSKU 491024 8",
        owner_code="MSK",
        iso_code="45G1",
        color=(0, 51, 102),  # Dark Blue
        door_status="closed"
    )
    
    create_container_image(
        filename="container_red_open.jpg",
        container_no="MAEU 952014 0",
        owner_code="MAE",
        iso_code="22G1",
        color=(153, 0, 0),  # Dark Red
        door_status="open"
    )
    
    create_container_image(
        filename="container_yellow_closed.jpg",
        container_no="TGBU 220194 5",
        owner_code="TGB",
        iso_code="45R1",
        color=(204, 153, 0),  # Yellow/Gold
        door_status="closed"
    )

if __name__ == "__main__":
    main()
