"""Download the models Docling and PaddleOCR-VL need into the models folder (about 2.6 GB)."""
from compare_pdf import ROOT  # also adds the libraries folder to the import path
from compare_extras import PADDLE_MODEL

from docling.utils.model_downloader import download_models
from huggingface_hub import snapshot_download

download_models(ROOT / "models" / "docling", progress=True, with_form_field_classifier=False, with_code_formula=False, with_picture_classifier=False)
snapshot_download("PaddlePaddle/PaddleOCR-VL-1.8", local_dir=PADDLE_MODEL)
