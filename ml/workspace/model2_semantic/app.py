"""Run from your Model2 folder: python -m streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st
import torch
from torch import nn
from torchvision import transforms
from torchvision.models import mobilenet_v3_small
from PIL import Image, ImageOps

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
        st.dataframe(results, hide_index=True, width="stretch")
        st.caption("Scores are not waste coverage percentages or calibrated probabilities. Not detected does not prove absence. This model has no separate non-waste rejection check.")
        st.download_button("Download prediction CSV", results.to_csv(index=False).encode("utf-8"), file_name="ecovision_prediction.csv", mime="text/csv")
