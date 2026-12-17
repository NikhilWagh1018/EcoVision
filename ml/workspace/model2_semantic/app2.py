"""Run from your Model2 folder: python -m streamlit run app.py"""
from pathlib import Path
from html import escape
from io import BytesIO
import os
import pandas as pd
import streamlit as st
import torch
from torch import nn
from torchvision import transforms
from torchvision.models import mobilenet_v3_small
from PIL import Image, ImageOps, ImageDraw, ImageFont


def paper_table(results, include_threshold=False):
    """Return vector SVG and lossless PNG with identical large-type layouts."""
    columns = ["Category", "Score (%)"]
    if include_threshold:
        columns.append("Threshold (%)")
    columns.append("Prediction")
    widths = [380, 250, 370] if not include_threshold else [330, 210, 210, 250]
    font_size = 42 if not include_threshold else 34
    row_height = 140
    width, height = sum(widths), row_height * (len(results) + 1)
    rows = [columns] + [[str(row[col]) if col not in ("Score (%)", "Threshold (%)")
                         else f"{row[col]:.2f}" for col in columns]
                        for _, row in results.iterrows()]
    # PNG is twice the SVG coordinate dimensions; compression is lossless.
    scale = 2
    canvas = Image.new("RGB", (width * scale, height * scale), "white")
    draw = ImageDraw.Draw(canvas)
    font_paths = [str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arialbd.ttf"),
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                  "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
    font = None
    for path in font_paths:
        try:
            font = ImageFont.truetype(path, font_size * scale)
            break
        except OSError:
            continue
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="white"/>']
    for i, row in enumerate(rows):
        x = 0
        for j, cell in enumerate(row):
            y = i * row_height
            fill = "#eeeeee" if i == 0 else "#ffffff"
            svg.append(f'<rect x="{x}" y="{y}" width="{widths[j]}" height="{row_height}" fill="{fill}" stroke="black" stroke-width="2"/>')
            draw.rectangle((x*scale, y*scale, (x+widths[j])*scale, (y+row_height)*scale), fill=fill, outline="black", width=2*scale)
            # Wrap labels and headers without shrinking the numeric values.
            lines = []
            line = ""
            max_chars = max(8, int((widths[j]-32)/(font_size*0.65)))
            for word in cell.split():
                if line and len(line)+len(word)+1 > max_chars:
                    lines.append(line)
                    line = word
                else:
                    line = (line+" "+word).strip()
            lines.append(line)
            for k, line in enumerate(lines):
                cy = y + row_height/2 + (k-(len(lines)-1)/2)*font_size*1.18
                cx = x+widths[j]/2
                svg.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central" font-family="Arial, DejaVu Sans, sans-serif" font-size="{font_size}" font-weight="700" fill="black">{escape(line)}</text>')
                if font is not None:
                    draw.text((cx*scale, cy*scale), line, font=font, fill="black", anchor="mm")
            x += widths[j]
    svg.append('</svg>')
    png = None
    if font is not None:
        buffer = BytesIO()
        canvas.save(buffer, format="PNG", optimize=True, dpi=(600, 600))
        png = buffer.getvalue()
    return "".join(svg).encode("utf-8"), png

BASE = Path(__file__).resolve().parent
st.set_page_config(page_title="Semantic Waste Assessment | Model 2", page_icon="♻️", layout="wide")
st.title("Semantic Waste Assessment — Model 2")
# st.subheader("Semantic Waste Assessment — Model 2")
st.caption("Upload a photograph to inspect five independently predicted waste characteristics.")
# st.info("200-image prototype: Burnt detection missed all 3 positive test examples; construction debris F1 was 0.353. Treat predictions as experimental.")

@st.cache_resource
def load_model(path, modified_ns):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint.get("architecture") != "mobilenet_v3_small":
        raise ValueError("Expected a MobileNetV3-Small checkpoint from the Colab notebook.")
    labels = checkpoint["label_cols"]
    if len(labels) != 5 or len(set(labels)) != 5:
        raise ValueError("Checkpoint must contain five distinct labels.")
    config = checkpoint["preprocessing"]
    if config["resize_method"] != "PIL.ImageOps.pad" or config["interpolation"] != "bilinear":
        raise ValueError("Unsupported preprocessing configuration.")
    model = mobilenet_v3_small(weights=None)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(labels))
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean=config["mean"], std=config["std"])
    ])
    thresholds = torch.tensor(checkpoint["thresholds"], dtype=torch.float32)
    if thresholds.shape != (5,) or not ((thresholds >= 0) & (thresholds <= 1)).all():
        raise ValueError("Invalid checkpoint thresholds.")
    return model, labels, config, transform, thresholds, checkpoint["epoch"]

candidates = sorted(set(BASE.glob("ecovision_model2_best.pt")) | set(BASE.glob("EcoVision_Model2_*/ecovision_model2_best.pt")))
if not candidates:
    st.error("Checkpoint not found. Place ecovision_model2_best.pt beside app.py, or keep it inside your extracted EcoVision_Model2_* folder beside app.py.")
    st.stop()

selected = st.sidebar.selectbox("Checkpoint", candidates, format_func=lambda p: str(p.relative_to(BASE)))
try:
    model, labels, config, transform, thresholds, epoch = load_model(str(selected), selected.stat().st_mtime_ns)
except Exception as error:
    st.error(f"Could not load checkpoint: {error}")
    st.stop()

st.sidebar.success(f"Loaded epoch {epoch} checkpoint")
st.sidebar.caption("Runs on CPU. No training or pretrained-weight download is needed.")
st.sidebar.write("Decision thresholds", dict(zip(labels, thresholds.tolist())))

uploaded = st.file_uploader("Choose a photograph", type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"])
if uploaded is not None:
    try:
        with Image.open(uploaded) as original:
            if getattr(original, "n_frames", 1) != 1:
                raise ValueError("Please upload a single photograph.")
            image = ImageOps.exif_transpose(original) if config["exif_transpose"] else original.copy()
            image = image.convert(config["color_mode"])
        padded = ImageOps.pad(image, tuple(config["input_size"]), method=Image.Resampling.BILINEAR, color=tuple(config["padding_color"]))
        tensor = transform(padded).unsqueeze(0)
        with torch.inference_mode():
            scores = torch.sigmoid(model(tensor))[0].cpu()
        if not torch.isfinite(scores).all():
            raise ValueError("Model returned invalid scores.")
    except Exception as error:
        st.error(f"Could not analyze photograph: {error}")
        st.stop()
    detected = scores >= thresholds
    left, right = st.columns(2)
    with left:
        st.image(image, caption=uploaded.name, width="stretch")
        with st.expander("View the model input"):
            st.image(padded, caption="224 × 224 with padding", width=224)
    with right:
        st.subheader("Predictions")
        present = [label.replace("_", " ") for label, flag in zip(labels, detected.tolist()) if flag]
        st.write("Predicted labels: " + (", ".join(present) if present else "None exceeded the thresholds."))
        results = pd.DataFrame({
            "Category": [label.replace("_", " ") for label in labels],
            "Score (%)": [round(value * 100, 2) for value in scores.tolist()],
            "Threshold (%)": [round(value * 100, 2) for value in thresholds.tolist()],
            "Prediction": ["Present" if flag else "Not detected" for flag in detected.tolist()]
        })
    # Keep the result table outside the photo/prediction columns.
    st.subheader("Semantic tags — enlarged table")
    st.markdown("""<style>
    .semantic-table {width:100%; border-collapse:collapse; background:white; color:black;
                     font-family:Arial,sans-serif; table-layout:fixed;}
    .semantic-table th {font-size:clamp(18px,2.2vw,32px); background:#eee;}
    .semantic-table td {font-size:clamp(20px,2.7vw,40px); font-weight:700;}
    .semantic-table th,.semantic-table td {border:2px solid #222; padding:22px 12px;
                                         text-align:center; overflow-wrap:anywhere;}
    </style>""", unsafe_allow_html=True)
    display = results.copy()
    for column in ["Score (%)", "Threshold (%)"]:
        display[column] = display[column].map(lambda value: f"{value:.2f}")
    st.markdown(display.to_html(index=False, escape=True, classes="semantic-table", border=0),
                unsafe_allow_html=True)
    st.caption("Scores are not waste coverage percentages or calibrated probabilities. Not detected does not prove absence. This model has no separate non-waste rejection check.")
    st.subheader("Download table for your paper")
    include_threshold = st.checkbox("Include thresholds in the paper table", value=False)
    svg, png = paper_table(results, include_threshold)
    a, b, c = st.columns(3)
    with a:
        st.download_button("Download sharp SVG", svg, file_name="semantic_tags.svg", mime="image/svg+xml")
    with b:
        if png is not None:
            st.download_button("Download high-resolution PNG", png, file_name="semantic_tags.png", mime="image/png")
            st.caption(f"PNG size: {len(png)/1024:.0f} KB · lossless · 2000 px wide")
        else:
            st.info("PNG export needs Arial or DejaVu Sans. SVG export is available.")
    with c:
        st.download_button("Download prediction CSV", results.to_csv(index=False).encode("utf-8"), file_name="ecovision_prediction.csv", mime="text/csv")
    st.caption("Insert the table download instead of a screenshot. SVG stays sharp when resized. PNG uses lossless compression; avoid converting it to JPEG. The three-column export gives larger text at one-column paper width. The complete paper's size depends on its other images too.")
