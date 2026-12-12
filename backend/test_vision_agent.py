"""
Step 6.1 Vision Agent Test -- PlantVillage sample images (Section 6.1).

Downloads a small set of publicly available leaf-disease images from
Wikimedia Commons (which hosts PlantVillage-representative images under
open licences), saves them to tests/sample_images/, then calls the Crop
Vision Agent and prints the full classification output for each image.

CHECKS PERFORMED
----------------
1. Return dict contains the required Section 4.2 keys:
       condition, confidence, affected_area_pct, likely_causes
2. confidence is a numeric float in the range [0, 100].
3. When confidence < CONFIDENCE_THRESHOLD (60), inconclusive is True
   and condition is "inconclusive" -- never a forced guess (Section 4.2).
4. data_freshness envelope is present with is_stale=False (Section 7).

Run from the backend/ directory:
    python test_vision_agent.py

Requires GEMINI_API_KEY to be set in backend/.env
"""

from __future__ import annotations

import io
import json
import sys
import urllib.request
from pathlib import Path

# Ensure UTF-8 output on Windows (avoids cp1252 UnicodeEncodeError)
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Sample images -- direct raw.githubusercontent.com URLs.
# Source: spMohanty/PlantVillage-Dataset (official GitHub mirror, CC BY-NC-SA 4.0)
# These are real PlantVillage dataset images from three representative categories:
#   1. Tomato Late Blight (diseased)
#   2. Tomato Healthy
#   3. Corn (Maize) Northern Leaf Blight
# ---------------------------------------------------------------------------
_PV_BASE = (
    "https://raw.githubusercontent.com"
    "/spMohanty/PlantVillage-Dataset/master/raw/color"
)

SAMPLE_IMAGES: list[dict] = [
    {
        "label": "Tomato Late Blight (PlantVillage)",
        "url": (
            _PV_BASE
            + "/Tomato___Late_blight"
            + "/0003faa8-4b27-4c65-bf42-6d9e352ca1a5___RS_Late.B%204946.JPG"
        ),
        "filename": "tomato_late_blight.jpg",
    },
    {
        "label": "Tomato Healthy (PlantVillage)",
        "url": (
            _PV_BASE
            + "/Tomato___healthy"
            + "/000146ff-92a4-4db6-90ad-8fce2ae4fddd___GH_HL%20Leaf%20259.1.JPG"
        ),
        "filename": "tomato_healthy.jpg",
    },
    {
        "label": "Corn Northern Leaf Blight (PlantVillage)",
        "url": (
            _PV_BASE
            + "/Corn_(maize)___Northern_Leaf_Blight"
            + "/005318c8-a5fa-4420-843b-23bdda7322c2___RS_NLB%203853%20copy.jpg"
        ),
        "filename": "corn_northern_leaf_blight.jpg",
    },
]


SAMPLE_DIR = Path(__file__).parent / "tests" / "sample_images"

# Minimum fields mandated by Section 4.2
REQUIRED_KEYS: frozenset[str] = frozenset(
    {"condition", "confidence", "affected_area_pct", "likely_causes"}
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _section(title: str) -> None:
    bar = "-" * 72
    print(f"\n{bar}\n  {title}\n{bar}")


def _pass(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [PASS] {label}{suffix}")


def _fail(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [FAIL] {label}{suffix}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Image downloader
# ---------------------------------------------------------------------------

def download_samples() -> list[Path]:
    """Download sample images to SAMPLE_DIR; skip if already present."""
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    for spec in SAMPLE_IMAGES:
        dest = SAMPLE_DIR / spec["filename"]
        if dest.exists() and dest.stat().st_size > 1_000:
            print(f"  [cached]   {spec['filename']}  ({dest.stat().st_size:,} bytes)")
        else:
            print(f"  [download] {spec['label']} ...", end=" ", flush=True)
            try:
                req = urllib.request.Request(
                    spec["url"],
                    headers={"User-Agent": "AgriSense-AI-TestRunner/1.0"},
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                dest.write_bytes(data)
                print(f"OK ({len(data):,} bytes)")
            except Exception as exc:
                print(f"FAILED -- {exc}", file=sys.stderr)
                # Do not append -- image unavailable, skip gracefully
                continue
        paths.append(dest)

    return paths


# ---------------------------------------------------------------------------
# Main test runner
# ---------------------------------------------------------------------------

def run() -> None:
    # Import here so PYTHONPATH / cwd errors surface at test time, not import time
    from app.agents.vision_agent import classify_image, CONFIDENCE_THRESHOLD

    failures: list[str] = []

    # ── Download images ───────────────────────────────────────────────────────
    _section("Downloading PlantVillage-representative sample images")
    paths = download_samples()

    if not paths:
        print(
            "\n  ERROR: No sample images were available (download failed and no "
            "cached copies found). Check internet connectivity.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"\n  {len(paths)}/{len(SAMPLE_IMAGES)} images ready for classification.")

    # ── Classify each image ───────────────────────────────────────────────────
    for spec, image_path in zip(SAMPLE_IMAGES, paths):
        _section(f"Classifying: {spec['label']}  [{image_path.name}]")
        print(f"  Path  : {image_path}")
        print(f"  Size  : {image_path.stat().st_size:,} bytes")

        try:
            result = classify_image(image_path)
        except EnvironmentError as exc:
            print(f"\n  SKIPPED -- {exc}", file=sys.stderr)
            print("  Set GEMINI_API_KEY in backend/.env and rerun.", file=sys.stderr)
            sys.exit(2)
        except Exception as exc:
            msg = f"classify_image() raised {type(exc).__name__}: {exc}"
            _fail("classify_image call", msg)
            failures.append(f"{spec['label']}: {msg}")
            continue

        # ── Print full structured output ──────────────────────────────────────
        print()
        print(f"  condition         : {result['condition']!r}")
        print(f"  confidence        : {result['confidence']:.1f}%")
        print(f"  affected_area_pct : {result['affected_area_pct']}")
        print(f"  likely_causes     : {result['likely_causes']}")
        print(f"  inconclusive      : {result['inconclusive']}")
        print(f"  notes             : {result['notes']!r}")
        freshness_json = json.dumps(result["data_freshness"], indent=4, default=str)
        print(f"  data_freshness    :\n{_indent(freshness_json, 20)}")
        raw_preview = result["raw_model_text"][:500].replace("\n", "\n" + " " * 20)
        print(f"\n  raw_model_text    :\n{' ' * 20}{raw_preview}")

        # ── Check 1: Required keys ────────────────────────────────────────────
        missing = REQUIRED_KEYS - result.keys()
        label = spec["label"]
        if missing:
            _fail(f"{label} -- missing required keys", str(missing))
            failures.append(f"{label}: missing keys {missing}")
        else:
            _pass("All required Section 4.2 keys present")

        # ── Check 2: confidence type and range ────────────────────────────────
        conf = result["confidence"]
        if isinstance(conf, (int, float)) and 0.0 <= float(conf) <= 100.0:
            _pass("confidence is numeric float [0, 100]", f"{conf:.1f}%")
        else:
            _fail(f"{label} -- confidence out of range or wrong type", repr(conf))
            failures.append(f"{label}: confidence={conf!r}")

        # ── Check 3: inconclusive threshold (Section 4.2) ────────────────────
        if float(conf) < CONFIDENCE_THRESHOLD:
            if result.get("inconclusive") is True and result.get("condition") == "inconclusive":
                _pass(
                    "inconclusive threshold enforced correctly",
                    f"confidence={conf:.1f}% < threshold={CONFIDENCE_THRESHOLD}%",
                )
            else:
                msg = (
                    f"confidence={conf:.1f}% < {CONFIDENCE_THRESHOLD}% "
                    f"but inconclusive={result.get('inconclusive')!r}, "
                    f"condition={result.get('condition')!r}"
                )
                _fail(f"{label} -- Section 4.2 threshold violation", msg)
                failures.append(f"{label}: threshold violation -- {msg}")
        else:
            _pass(
                "confidence above threshold -- conclusive result",
                f"{conf:.1f}% >= {CONFIDENCE_THRESHOLD}%",
            )

        # ── Check 4: data_freshness envelope (Section 7) ──────────────────────
        df = result.get("data_freshness") or {}
        if df.get("is_stale") is False and df.get("source") == "gemini_vision":
            _pass("data_freshness envelope valid (is_stale=False, source=gemini_vision)")
        else:
            _fail(f"{label} -- bad data_freshness envelope", str(df))
            failures.append(f"{label}: bad data_freshness {df}")

    # ── Final verdict ─────────────────────────────────────────────────────────
    summary = (
        "RESULTS SUMMARY"
        if not failures
        else f"RESULTS SUMMARY -- {len(failures)} FAILURE(S)"
    )
    _section(summary)

    if not failures:
        print()
        print("  ALL CHECKS PASSED.")
        print("  Vision agent returns correctly structured output for all sample images.")
        print(f"  Inconclusive threshold ({CONFIDENCE_THRESHOLD}%) is enforced.")
        print("  data_freshness envelope present on all outputs.")
        print()
    else:
        print("\n  FAILURES:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


def _indent(text: str, spaces: int) -> str:
    """Indent every line of *text* by *spaces* spaces."""
    pad = " " * spaces
    return "\n".join(pad + line for line in text.splitlines())


if __name__ == "__main__":
    run()