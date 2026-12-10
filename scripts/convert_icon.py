from PIL import Image
import os

assets_dir = r"c:\Users\goura\gourity\ui\assets"
img_path = os.path.join(assets_dir, "logo_dark.jpg")
ico_path = os.path.join(assets_dir, "logo.ico")

if os.path.exists(img_path):
    img = Image.open(img_path)
    img.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32)])
    print(f"Created {ico_path}")
else:
    print(f"Image not found at {img_path}")
