# DVR / CCTV Burnt-In Timestamp OCR — Research Report

*Researched: 2026-04-28. Scope: ~50 RTSP-sourced surveillance cameras, 10-second MP4 clips, `MM-DD-YYYY DOW HH:MM:SS` overlay in top-left corner. Current baseline: ~50% valid timestamps with EasyOCR + multi-frame sampling.*

---

## 1. Recommendation: Top 3 Things to Try Next

### Rank 1 — Fine-tune EasyOCR on synthetic DVR-style data (highest ROI, lowest effort)

The single biggest leverage point you have not yet exploited is domain-specific fine-tuning. A Medium case study ("Text overlay extraction from surveillance footage using easyOCR") reports **95% validation accuracy** after fine-tuning EasyOCR on synthetic surveillance overlay text — up from a ~50% baseline nearly identical to yours. The process is:

1. Generate synthetic training images with [TextRecognitionDataGenerator](https://github.com/Belval/TextRecognitionDataGenerator): render `MM-DD-YYYY DOW HH:MM:SS` strings with the outlined / stroke font style your cameras use, on varied backgrounds (both clean dark and noisy colour).
2. Convert to LMDB format and fine-tune using [deep-text-recognition-benchmark](https://github.com/clovaai/deep-text-recognition-benchmark).
3. Drop the resulting `.pth` + `.yaml` into EasyOCR's `custom_model.md` path.

**Expected lift**: ~50% → ~90%+ on cooperative cameras; hard cameras should also improve meaningfully because the model learns the exact font. **Effort**: ~2–3 days.

### Rank 2 — Replace EasyOCR with PaddleOCR PP-OCRv4 + targeted preprocessing (medium effort, meaningful gain on hard cameras)

PaddleOCR PP-OCRv4 consistently outperforms EasyOCR on scene text — its detection backbone handles arbitrary-orientation, low-contrast, and outlined text better than EasyOCR's CRAFT detector. In a licence-plate surveillance benchmark, PaddleOCR hit **82% accuracy** vs lower numbers for EasyOCR on real-world dynamic footage. More importantly, PP-OCRv4's recognition model was trained on a much larger corpus of scene text including signage and overlays.

Switch to `paddleocr` (Python package), crop the ROI, and apply the preprocessing chain in section 6. **Effort**: ~1 day to swap in + 1 day of preprocessing tuning.

### Rank 3 — Use a VLM (Qwen2.5-VL-7B or GOT-OCR2) for the failing ~50% (highest accuracy ceiling, GPU required)

For the cameras where EasyOCR still fails after all preprocessing, modern vision-language models have fundamentally different failure modes. Qwen2.5-VL-7B and GOT-OCR2 (580M params) both handle scene text natively and are available on HuggingFace. GOT-OCR2 specifically supports "scene text recognition" as a task type. Qwen2.5-VL outperforms GPT-4o on Chinese OCR benchmarks and handles stylised fonts well. Use as a **fallback layer only** for frames where PaddleOCR returns no valid parse — this keeps cost/latency acceptable.

**Expected lift on hard cameras**: meaningful; VLMs are far more robust to outlined text on busy backgrounds. **Effort**: ~1 day if you have a GPU; add a Triton/vLLM server if you need throughput.

---

## 2. What We've Tried vs. What's Missing

| Area | Done | Gap |
|---|---|---|
| OCR engine | Tesseract (bad), EasyOCR (50%) | PaddleOCR PP-OCRv4, VLMs as fallback |
| Preprocessing | Crop, Otsu, character whitelist | HSV desaturation mask, dual-threshold, adaptive threshold |
| Multi-frame | First valid from 10 frames | Character-level consensus voting across N frames |
| Model training | None | Fine-tuning on synthetic DVR-font data |
| Hard-camera fallback | Retry/validation only | VLM fallback layer |
| Text detection | EasyOCR internal CRAFT | PaddleOCR DBNet++ / two-stage |

The biggest gaps are: (1) no domain fine-tuning whatsoever, (2) no VLM fallback, (3) no dual-threshold / HSV preprocessing.

---

## 3. Specialized Timestamp-OCR Projects

| Name | URL | Description |
|---|---|---|
| CCTV Frame Timestamp Extractor | [SourceForge](https://sourceforge.net/projects/carvedvrtimestamps/) | Python forensic tool: frame extraction + OCR pipeline for carved DVR footage; academic paper accompanies it |
| GMDSoft MD-VIDEO | [gmdsoft.com](https://www.gmdsoft.com/blog/recognize-and-capture-the-character-using-timestamp-channel-ocr-feature-in-md-video/) | Commercial forensic video tool with built-in timestamp/channel OCR + template matching; closed-source |
| NVIDIA nvOCDR (TAO Toolkit) | [NVIDIA Docs](https://docs.nvidia.com/tao/tao-toolkit/latest/text/ds_tao/nvocdr_ds.html) | OCDNet + OCRNet trained via TAO, deployable in DeepStream; designed for surveillance pipelines; no pre-trained timestamp model exposed publicly |
| GoProTimeOCR | [GitHub](https://github.com/josmarcristello/GoProTimeOCR) | EasyOCR + OpenCV preprocessing pipeline for action-camera burned-in timestamps; directly analogous to your use case |

**Skip**: BriefCam, IBM IVA, and commercial VMS platforms do not expose timestamp OCR as a callable API — they consume proprietary metadata streams. They are not useful here.

---

## 4. Cloud OCR Comparison

| Provider | Endpoint | Cost / 1k frames | Strengths for our case | Weaknesses |
|---|---|---|---|---|
| **Google Cloud Vision** | `TEXT_DETECTION` | $1.50 (first 1k free/month) | Best at in-the-wild scene text; handles white-on-dark and dark-on-light in the same image | Not fine-tunable; no character-level confidence |
| **AWS Textract** | `DetectDocumentText` | $1.50 (→ $0.60 at >1M/mo) | Fast, good for clean overlays; strong digit accuracy | Optimized for documents, not scene/surveillance text; struggles with outlined fonts |
| **Azure AI Vision** | `Read API` (OCR) | ~$1.50 | Good multi-font support; returns bounding boxes | Older "Read v3.2" model lags behind competitors on stylized text; newer Document Intelligence ($10/1k) is overkill |
| **Azure Document Intelligence** | `prebuilt-layout` | ~$10.00 | Highest structure awareness | Complete overkill and expensive for a single timestamp crop |
| **Qwen-OCR API** (Alibaba DashScope) | `qwen-vl-ocr` | ~$0.30–$0.80 (varies) | Qwen2.5-VL backbone; excellent stylized/scene text; can be prompted | Vendor lock-in; latency higher than dedicated OCR |

**Verdict**: If you must use cloud, Google `TEXT_DETECTION` is the best fit at this price point. At 50 cameras × 10 clips/day × 10 frames = 5,000 frames/day, you'd spend ~$7.50/day — acceptable. But fine-tuning EasyOCR locally costs nothing per call, so try that first.

---

## 5. Open-Source OCR Engines

| Engine | Architecture | Strengths for our case | Weaknesses |
|---|---|---|---|
| **PaddleOCR PP-OCRv4** | DBNet++ detection + SVTR recognition | Best scene text accuracy among traditional engines; fast; fine-tunable; handles outlined text better than EasyOCR | Heavier install; Chinese-first docs (English docs improving) |
| **EasyOCR** (current) | CRAFT detection + CRNN recognition | Simple API; fine-tunable via deep-text-recognition-benchmark | CRAFT struggles with low-contrast outlined text on busy backgrounds |
| **GOT-OCR2** | 580M VLM (Qwen-VL based) | Handles scene text, formulas, arbitrary formats natively; no preprocessing needed | GPU required; ~1–2s per image on A10; not fine-tunable cheaply |
| **Qwen2.5-VL-7B** | 7B VLM | Highest accuracy ceiling; excels at stylized/scene text; HuggingFace available | 7B params; GPU required; slow on CPU |
| **TrOCR-large** | Encoder-decoder transformer (ViT + GPT-2) | Excellent on stylized fonts (>95% on clean samples); Microsoft pretrained | No built-in text detector — you must crop the ROI first; slow without GPU |
| **docTR** | DBNet detection + master/parseq recognition | Clean two-stage API; good accuracy on scene text; actively maintained | Slightly below PaddleOCR on complex scene text |
| **Surya** | Transformer; Mindee/Datalab | 90+ languages; strong document layout detection | GPL-3.0 license (watch for commercial use); not faster than PaddleOCR on single-line crops |
| **Tesseract** | LSTM | Fast on clean docs | Fails on outlined/stroke text without very clean preprocessing; you've already seen this |

**Skip**: Keras-OCR (unmaintained), MMOCR (complex setup, no clear accuracy advantage over PaddleOCR). TrOCR is worth trying on the ROI crop but don't use it as your primary detector — pair it with PaddleOCR's detection stage.

---

## 6. Preprocessing Techniques Worth Trying

**A. HSV saturation masking — try this first for the hard cameras**

The key insight: DVR timestamp text is achromatic (white/black/grey), while the camera background is chromatic (grass, sky, car paint, etc.). In HSV space, text pixels have saturation ~0; background pixels have saturation > 40.

```python
import cv2
import numpy as np

def extract_achromatic_text(roi_bgr):
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    # Mask: keep only low-saturation pixels (text)
    low_sat = cv2.inRange(hsv, (0, 0, 30), (180, 40, 255))
    result = cv2.bitwise_and(roi_bgr, roi_bgr, mask=low_sat)
    gray = cv2.cvtColor(result, cv2.COLOR_BGR2GRAY)
    return gray
```

**B. Dual-threshold (handle both white-on-dark AND dark-on-light in the same image)**

The DVR firmware alternates between white-stroke and black-stroke characters. A single Otsu threshold will miss one variant. Take the union:

```python
def dual_threshold(gray):
    _, white_on_dark = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, dark_on_white = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    combined = cv2.bitwise_or(white_on_dark, dark_on_white)
    return combined
```

**C. Adaptive thresholding (handles uneven lighting across the timestamp band)**

Better than global Otsu when the timestamp band crosses both bright and dark regions of the frame:

```python
def adaptive_thresh(gray):
    return cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=15,  # tune: ~1.5× character stroke width
        C=8
    )
```

**D. Upscale the ROI before OCR**

OCR accuracy drops sharply below 30px character height. On 352×288 cameras the timestamp is roughly 20px tall. Upscale to at least 60px:

```python
roi = cv2.resize(roi, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
```

**E. Morphological closing to reconnect stroke fragments**

Outlined text with heavy compression artifacts fractures into disconnected pixels. A small closing kernel reconnects them:

```python
kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
```

**Skip**: MSER and Stroke Width Transform are useful for *detecting* where text is (you already know — it's fixed in the top-left). Don't spend time on them. EAST/CRAFT two-stage detection similarly adds cost without benefit when the bounding box is already known.

---

## 7. Multi-Frame Consensus (beyond "first valid parse")

A 1996 paper published in *Computer Vision and Image Understanding* ([ACM link](https://dl.acm.org/doi/10.1006/cviu.1996.0502)) formalised consensus sequence voting for OCR error correction. For your case:

- Run OCR on all 10 sampled frames (keep current approach).
- For each character *position*, take the plurality vote across frames: `Counter([f[i] for f in parses]).most_common(1)`.
- Apply validity constraint after voting, not before — this recovers cases where no single frame is fully valid but position-wise majorities are.

A 2018 SPIE paper ("Optimal frame-by-frame result combination strategy for OCR in video stream") shows that **combining several experts with voting outperforms taking the single best result** specifically when localization/segmentation errors are present — exactly the outlined-text-on-noise scenario.

Your existing character-confusion normalization (`O→0`, etc.) should happen *after* voting, not per-frame.

---

## 8. Citations

- [Time and date OCR in CCTV video (ResearchGate)](https://www.researchgate.net/publication/229025164_Time_and_date_OCR_in_CCTV_video) — foundational paper on multi-frame integration and recognition-based segmentation for CCTV timestamps
- [Text overlay extraction from surveillance footage using EasyOCR (Medium)](https://medium.com/@eejared01/text-overlay-extraction-from-surveillance-footage-using-easyocr-35272df55227) — 95% accuracy with fine-tuned EasyOCR on surveillance overlays
- [How to Fine-Tune EasyOCR with a Synthetic Dataset (freeCodeCamp)](https://www.freecodecamp.org/news/how-to-fine-tune-easyocr-with-a-synthetic-dataset/) — step-by-step synthetic data fine-tuning
- [GOT-OCR 2.0 paper (arXiv)](https://arxiv.org/html/2409.01704v1) — VLM for scene text including natural/stylized formats
- [Using consensus sequence voting to correct OCR errors (ACM / CVIU 1996)](https://dl.acm.org/doi/10.1006/cviu.1996.0502) — multi-frame voting theory
- [Optimal frame-by-frame result combination for OCR in video (ADS/SPIE 2018)](https://ui.adsabs.harvard.edu/abs/2018SPIE10696E..1ZB/abstract) — practical voting strategies for video OCR
- [PaddleOCR PP-OCRv4 technical report (arXiv)](https://arxiv.org/html/2507.05595v1)
- [Best OCR Models for Text Recognition (Roboflow, 2025)](https://blog.roboflow.com/best-ocr-models-text-recognition/)
- [EasyOCR DBNet detection (DeepWiki)](https://deepwiki.com/JaidedAI/EasyOCR/5.2-dbnet-detection) — how to switch EasyOCR's detector to DBNet
- [NVIDIA nvOCDR DeepStream deployment docs](https://docs.nvidia.com/tao/tao-toolkit/latest/text/ds_tao/nvocdr_ds.html)
- [CCTV Frame Timestamp Extractor (SourceForge)](https://sourceforge.net/projects/carvedvrtimestamps/)
- [GoProTimeOCR (GitHub)](https://github.com/josmarcristello/GoProTimeOCR)
- [AWS Textract Pricing](https://aws.amazon.com/textract/pricing/)
- [Google Cloud Vision Pricing](https://cloud.google.com/vision/pricing)
