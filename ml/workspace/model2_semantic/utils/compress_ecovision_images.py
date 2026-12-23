"""EcoVision AI: compress a folder of photos without changing originals.

Windows setup: py -m pip install Pillow
Run: py compress_ecovision_images.py
Or:  py compress_ecovision_images.py "C:\\Users\\YourName\\Pictures\\Waste"

Only images directly inside the selected folder are processed.
Names (including leading zeros) are preserved; extensions become .jpg.
EXIF orientation is applied. Other metadata, including GPS, is not retained:
keep originals for future hotspot-history work.
"""

import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys
import zipfile

try:
    from PIL import Image, ImageOps
except ImportError:
    raise SystemExit("Install Pillow first: py -m pip install Pillow")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", help="Folder containing original images")
    args = parser.parse_args()
    source_text = args.source or input("Paste your original images folder path: ").strip().strip('"')
    source = Path(source_text).expanduser().resolve()
    if not source.is_dir():
        raise ValueError(f"Folder does not exist: {source}")

    extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
    files = sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in extensions)
    if not files:
        raise ValueError("No supported images found directly inside this folder.")
    unsupported = [p.name for p in source.iterdir() if p.suffix.lower() in {".heic", ".heif", ".avif"}]
    if unsupported:
        raise ValueError("Convert these unsupported images to JPEG first: " + ", ".join(unsupported))

    # Detect collisions before any conversion, including Windows case-insensitivity.
    seen = set()
    for path in files:
        key = path.stem.casefold()
        if key in seen:
            raise ValueError(f"Duplicate output ID: {path.stem}. Resolve duplicate filenames first.")
        seen.add(key)

    # Unique sibling output folder: no originals or previous results are overwritten.
    run = source.parent / ("EcoVision_Compressed_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    run.mkdir(exist_ok=False)
    images = run / "images"
    images.mkdir()
    rows = []
    errors = []
    print(f"Found {len(files)} images. Output: {run}")
    for index, path in enumerate(files, 1):
        target = images / (path.stem + ".jpg")
        try:
            with Image.open(path) as original:
                if getattr(original, "n_frames", 1) != 1:
                    raise ValueError("Multi-frame image; export one photograph first")
                image = ImageOps.exif_transpose(original)
                original_size = image.size
                image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    image = Image.new("RGB", rgba.size, "white")
                    image.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    image = image.convert("RGB")
                image.save(target, "JPEG", quality=85, optimize=True)
                rows.append([path.name, target.name, *original_size, *image.size,
                             path.stat().st_size, target.stat().st_size])
            print(f"[{index}/{len(files)}] {path.name} -> {target.name}")
        except Exception as exc:
            target.unlink(missing_ok=True)
            errors.append(f"{path.name}: {exc}")

    with (run / "filename_mapping.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["original_filename", "compressed_filename", "original_width",
                         "original_height", "width", "height", "original_bytes", "compressed_bytes"])
        writer.writerows(rows)

    if errors:
        (run / "errors.txt").write_text("\n".join(errors), encoding="utf-8")
        raise ValueError(f"{len(errors)} images failed. See {run / 'errors.txt'}. "
                         "No ZIP created; fix the files and rerun.")

    archive = run / "EcoVision_Model2_images.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as zipped:
        for row in rows:
            zipped.write(images / row[1], arcname="images/" + row[1])
    original_bytes = sum(row[6] for row in rows)
    compressed_bytes = sum(row[7] for row in rows)
    print(f"\nDone: {len(rows)} images, maximum dimension 1024 px, JPEG quality 85.")
    print(f"Image size: {original_bytes / 1024**2:.2f} MB -> {compressed_bytes / 1024**2:.2f} MB")
    print(f"Upload this ZIP to Colab: {archive}")
    print("Upload dataset_sheet.xlsx separately. Original photographs are unchanged.")
    print("The filename mapping CSV is beside the ZIP; Excel matching is checked later.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        sys.exit(1)
