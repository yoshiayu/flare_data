from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont
from flask import Flask, send_file, redirect

NASA_API_KEY = "rxfkzoAbcn5SnbhXgrRckhY4M2XNzT017Y6PX7XQ"

FONT_PATH = Path(__file__).parent / "ipag.ttf"
FONT_CANDIDATES = [
    FONT_PATH,
    Path("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"),
    Path("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc"),
    Path("/System/Library/Fonts/AppleGothic.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/Library/Fonts/Arial Unicode.ttf"),
]

app = Flask(__name__)


def get_solar_flare_data():
    today = datetime.now()
    yesterday = today - timedelta(days=1)
    start_date = yesterday.strftime("%Y-%m-%d")
    end_date = today.strftime("%Y-%m-%d")
    url = (
        "https://api.nasa.gov/DONKI/FLR"
        f"?startDate={start_date}&endDate={end_date}&api_key={NASA_API_KEY}"
    )
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        print(f"API Error: {e}")
        return []


def get_solar_image():
    url = "https://soho.nascom.nasa.gov/data/realtime/eit_284/512/latest.jpg"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        img = Image.open(BytesIO(response.content))
        img = img.resize((400, 400), Image.Resampling.LANCZOS)
        return img
    except Exception as e:
        print(f"Image Error: {e}")
        return Image.new("RGB", (400, 400), color=(0, 0, 0))


def analyze_flare_data(flare_data):
    class_count = {"C": 0, "M": 0, "X": 0, "Other": 0}
    for flare in flare_data:
        cls = flare.get("classType", "Other")
        key = cls[0] if cls and cls[0] in "CMX" else "Other"
        class_count[key] += 1
    return class_count


def load_japanese_font(size):
    for font_path in FONT_CANDIDATES:
        if not font_path.exists():
            continue
        try:
            return ImageFont.truetype(str(font_path), size)
        except Exception:
            continue
    print("Font Error: no usable Japanese font found; using default font.")
    return ImageFont.load_default()


def create_flare_info_image(flare_data, width=540, height=540):
    total_flares = len(flare_data)
    class_count = analyze_flare_data(flare_data)

    img = Image.new("RGB", (width, height), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_japanese_font(18)
    text_color = (255, 255, 255)
    draw.rectangle([(0, 0), (width, 50)], fill=(50, 50, 50))
    y_pos = 15
    draw.text((140, y_pos), f"⚫太陽フレアの情報", fill=text_color, font=font)
    y_pos += 70
    draw.text((20, y_pos), f"⚫発生件数: {total_flares}回", fill=text_color, font=font)
    y_pos += 40
    draw.text((20, y_pos), f"⚫クラス毎の件数:", fill=text_color, font=font)
    y_pos += 40
    bar_colors = [(0, 255, 0), (255, 165, 0), (255, 0, 0)]
    class_info = ["[C]小規模", "[M]中規模", "[X]大規模"]
    bar_height = 20
    bar_width_unit = 500 / 10

    for i, class_name in enumerate(["C", "M", "X"]):
        graph_y = y_pos + 30

        draw.text((20, y_pos), f"   {class_info[i]}", fill=text_color, font=font)

        v = class_count[class_name]

        bar_width = v * bar_width_unit
        draw.rectangle(
            [(40, graph_y), (50 + bar_width, graph_y + bar_height)], fill=bar_colors[i]
        )
        draw.text(
            (50 + bar_width + 10, graph_y + 2), f"{v}回", fill=text_color, font=font
        )
        y_pos += 70
    draw.text((20, y_pos), "⚫詳細:", fill=text_color, font=font)
    y_pos += 40
    for flare in flare_data[:3]:
        begin_time = flare.get("beginTime", "N/A").replace("T", " ").replace("Z", "")
        classification = flare.get("classType", "N/A")
        info_text = f" -{begin_time} {classification}"
        draw.text((20, y_pos), info_text, fill=text_color, font=font)
        y_pos += 40
    return img


def create_combined_image(solar_image, flare_info_image):

    final_img = Image.new("RGB", (960, 540), color=(0, 0, 0))

    y_offset = (540 - 400) // 2
    final_img.paste(solar_image, (20, y_offset))
    final_img.paste(flare_info_image, (460, 0))
    return final_img


@app.route("/image.jpg")
def get_image():
    try:
        flare_data, solar_image = [get_solar_flare_data(), get_solar_image()]
        flare_info_img = create_flare_info_image(flare_data, width=500, height=540)
        combined_image = create_combined_image(solar_image, flare_info_img)
        img_io = BytesIO()
        combined_image.save(img_io, "JPEG", quality=85)
        img_io.seek(0)
        return send_file(img_io, mimetype="image/jpeg")
    except Exception as e:
        print(f"Error: {e}")
        return "Error generating image", 500


@app.route("/")
def root():
    return redirect("/image.jpg")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5555, debug=True)
