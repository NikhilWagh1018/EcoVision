# EcoVision AI — Model 2

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![MobileNetV3](https://img.shields.io/badge/MobileNetV3-Small-2563EB)
![Status](https://img.shields.io/badge/Status-Research%20Prototype-orange)

A lightweight multi-label image classification model for identifying the visible characteristics of urban waste. Model 2 is a component of **EcoVision AI**, a computer vision system for image-based urban waste assessment.

## Overview

Model 2 uses a pretrained MobileNetV3-Small backbone, fine-tuned on manually annotated photographs of urban waste. Each image can receive multiple semantic labels, helping describe the observed waste scene.

### Semantic labels

| Label | Description |
| --- | --- |
| Bagged | Waste contained in discarded bags or sacks |
| Loose | Waste scattered or disposed of outside containers |
| Mixed | At least two visually identifiable waste material types |
| Burnt | Visibly burnt or charred waste |
| Construction Debris | Discarded bricks, concrete, tiles, rubble or similar materials |

The five labels are independent. For example, a photograph may contain both bagged and loose waste, along with construction debris.

## Architecture

```mermaid
flowchart TD
    A[Input photograph] --> B[Image preprocessing]
    B --> C[MobileNetV3-Small]
    C --> D[Five-output classification head]
    D --> E[Sigmoid probabilities]
    E --> F[Thresholding]
    F --> G[Semantic waste tags]
```

The model uses transfer learning with ImageNet-pretrained weights. The original classification head is adapted to produce five logits. Sigmoid activation converts each logit into an independent score, and thresholding determines which labels are returned.

## Technology stack

| Component | Technology |
| --- | --- |
| Programming language | Python |
| Deep learning framework | PyTorch |
| Model architecture | Torchvision MobileNetV3-Small |
| Image processing | Pillow, Torchvision |
| Data handling | Pandas, NumPy, OpenPyXL |
| Dataset splitting | Iterative stratification |
| Training environment | Google Colab with GPU acceleration |

## Dataset and training

The initial prototype uses 200 manually annotated urban waste photographs. Each selected label is recorded as `1` when visibly present and `0` when absent. Image IDs connect photographs to their Excel annotations.

| Training parameter | Configuration |
| --- | --- |
| Training / validation / test | 140 / 30 / 30 images |
| Input resolution | 224 × 224 |
| Batch size | 16 |
| Training epochs | 15 |
| Best checkpoint | Epoch 13 |
| Optimizer | AdamW |
| Loss function | BCEWithLogitsLoss |
| Initial classification threshold | 0.5 per label |
| Feature extractor learning rate | 0.0001 |
| Classification head learning rate | 0.001 |

Preprocessing includes EXIF orientation correction, RGB conversion, aspect-ratio-preserving resizing with padding, and ImageNet normalization. Random horizontal flipping is used during training.

## Getting started

### Install dependencies

Create a Python virtual environment and install the packages.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install torch torchvision pillow numpy pandas openpyxl iterative-stratification
```

On Linux or macOS, activate the virtual environment with `source .venv/bin/activate`. For GPU training, use a PyTorch installation compatible with the available CUDA environment.

### Train the existing prototype

1. Open the Model 2 training notebook in Google Colab.
2. Select a GPU runtime.
3. Upload `Dataset.zip` and `dataset_sheet.xlsx` to `/content/`.
4. Ensure the archive contains the original 200 photographs with numeric filenames corresponding to their annotation IDs.
5. Run the notebook cells in order to validate the data, create the splits, train the network and evaluate the saved checkpoint.
6. Download the training artifacts, including `ecovision_model2_best.pt`.

The training notebook also generates CSV files containing training history, dataset splits, test metrics and predictions.

### Run inference

The following Python example loads the original MobileNetV3-Small checkpoint, applies the same preprocessing used in training and returns the predicted labels. Place the checkpoint and an input image in the working directory, or adjust their paths.

```python
import torch
from torch import nn
from torchvision import models, transforms
from PIL import Image, ImageOps

checkpoint = torch.load(
    "ecovision_model2_best.pt",
    map_location="cpu",
    weights_only=True,
)

labels = checkpoint["label_cols"]
model = models.mobilenet_v3_small(weights=None)
model.classifier[-1] = nn.Linear(
    model.classifier[-1].in_features, len(labels)
)
model.load_state_dict(checkpoint["model_state_dict"])
model.eval()

config = checkpoint["preprocessing"]
preprocess = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(config["mean"], config["std"]),
])

with Image.open("sample.jpg") as source:
    image = ImageOps.exif_transpose(source).convert("RGB")
    image = ImageOps.pad(
        image,
        tuple(config["input_size"]),
        method=Image.Resampling.BILINEAR,
        color=tuple(config["padding_color"]),
    )
    inputs = preprocess(image).unsqueeze(0)

with torch.inference_mode():
    probabilities = model(inputs).sigmoid().squeeze(0).tolist()

predicted_tags = [
    label.replace("_", " ")
    for label, score, threshold in zip(
        labels, probabilities, checkpoint["thresholds"]
    )
    if score >= threshold
]

print(predicted_tags)
```

An illustrative output is:

```text
['Bagged', 'Loose', 'Mixed']
```

The actual output depends on the input photograph and trained weights.

## Evaluation and limitations

The initial evaluation uses per-label precision, recall, F1-score and specificity. The prototype dataset is small and imbalanced, with limited negative examples for several tags. Burnt waste and construction debris require further validation and improvement. The model is currently intended for research and prototype testing.

The model assesses visually observable characteristics. It cannot reliably infer concealed materials or determine the physical composition of closed waste bags.

## Integration with EcoVision AI

| Component | Function |
| --- | --- |
| Model 1 | Waste segmentation and image-based waste coverage percentage |
| Model 2 | Multi-label semantic classification of visible waste characteristics |

Together, the models provide complementary visual information about urban waste scenes.

## Future development

- Expand and improve the labelled dataset.
- Compare MobileNetV3-Small, MobileNetV4-Conv-Small and EfficientNet-B0 under consistent evaluation conditions.
- Improve performance on underrepresented labels.
- Evaluate CPU inference efficiency and deployment readiness.
- Integrate the validated classifier into the EcoVision AI application.

The MobileNetV4 and EfficientNet experiments are planned comparisons. The implemented and previously trained prototype uses MobileNetV3-Small.

## Project

**EcoVision AI**  
Final-year Bachelor of Engineering project, Computer Engineering  
Keystone School of Engineering, Pune
