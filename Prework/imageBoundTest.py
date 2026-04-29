import cv2
from PIL import Image
import numpy as np

linkedin_padding = {
    "top": 0.35,
    "bottom": 0.60,
    "left": 0.30,
    "right": 0.30
}


avatar_padding = {
    "top": 0.20,
    "bottom": 0.30,
    "left": 0.20,
    "right": 0.20
}

def main():
    file_path = "input.jpg"
    
    draw_debug_overlay(
        file_path,
        face_box,
        linkedin_padding,
        "debug_linkedin.jpg"
    )

    draw_debug_overlay(
        file_path,
        face_box,
        avatar_padding,
        "debug_avatar.jpg"
    )

def draw_debug_overlay(
    image_path,
    face_box,              # (x, y, w, h)
    padding_profile,       # dict with top/bottom/left/right multipliers
    output_path
):
    img = cv2.imread(image_path)
    h_img, w_img = img.shape[:2]

    x, y, w, h = face_box

    # --- Face box (red) ---
    cv2.rectangle(
        img,
        (x, y),
        (x + w, y + h),
        (0, 0, 255),
        2
    )

    # --- Compute padded crop ---
    pad_top = int(h * padding_profile["top"])
    pad_bottom = int(h * padding_profile["bottom"])
    pad_left = int(h * padding_profile["left"])
    pad_right = int(h * padding_profile["right"])

    crop_x1 = max(0, x - pad_left)
    crop_y1 = max(0, y - pad_top)
    crop_x2 = min(w_img, x + w + pad_right)
    crop_y2 = min(h_img, y + h + pad_bottom)

    # --- Padded crop box (green) ---
    cv2.rectangle(
        img,
        (crop_x1, crop_y1),
        (crop_x2, crop_y2),
        (0, 255, 0),
        2
    )

    # --- Center crosshair (yellow) ---
    cx = (crop_x1 + crop_x2) // 2
    cy = (crop_y1 + crop_y2) // 2

    cv2.drawMarker(
        img,
        (cx, cy),
        (0, 255, 255),
        markerType=cv2.MARKER_CROSS,
        markerSize=30,
        thickness=2
    )

    cv2.imwrite(output_path, img)