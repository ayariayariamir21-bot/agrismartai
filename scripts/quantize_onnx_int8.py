"""Phase 5 — Quantification dynamique ONNX INT8 et benchmark FP32 vs INT8."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pandas as pd
from onnxruntime.quantization import QuantType, quantize_dynamic

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.preprocessing import preprocess_image_file
from agrismart.data.transforms import load_preprocessing_config


def main() -> int:
    fp32_path = PROJECT_ROOT / "mobile" / "flutter" / "assets" / "models" / "agrismart_olive_leaf.onnx"
    out_dir = PROJECT_ROOT / "models" / "mobile_export"
    out_dir.mkdir(parents=True, exist_ok=True)
    int8_path = out_dir / "agrismart_olive_leaf_int8.onnx"

    print("Quantification dynamique INT8...")
    quantize_dynamic(
        model_input=str(fp32_path),
        model_output=str(int8_path),
        weight_type=QuantType.QUInt8,
    )

    fp32_mb = fp32_path.stat().st_size / (1024 * 1024)
    int8_mb = int8_path.stat().st_size / (1024 * 1024)

    # Évaluation rapide de parité FP32 vs INT8 sur 50 vraies images de test
    prep_cfg = load_preprocessing_config(PROJECT_ROOT / "configs" / "preprocessing.yaml")
    manifest = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "benchmark_v1" / "olive_leaf" / "olive_leaf_manifest.csv"
    )
    test_df = manifest[manifest["split"] == "test"].sample(n=50, random_state=42)
    raw_root = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf"

    c2i = json.loads(
        (PROJECT_ROOT / "data" / "processed" / "benchmark_v1" / "olive_leaf" / "class_to_idx.json").read_text(encoding="utf-8")
    )

    sess_fp32 = ort.InferenceSession(str(fp32_path), providers=["CPUExecutionProvider"])
    sess_int8 = ort.InferenceSession(str(int8_path), providers=["CPUExecutionProvider"])
    in_name = sess_fp32.get_inputs()[0].name
    out_name = sess_fp32.get_outputs()[0].name

    agree = 0
    correct_fp32 = 0
    correct_int8 = 0
    t_fp32 = 0.0
    t_int8 = 0.0
    max_diffs: list[float] = []

    for _, row in test_df.iterrows():
        img_path = raw_root / str(row["source_image_path"])
        x = preprocess_image_file(img_path, prep_cfg).unsqueeze(0).numpy()
        y_true = int(c2i[str(row["class_label"])])

        t0 = time.perf_counter()
        out32 = sess_fp32.run([out_name], {in_name: x})[0]
        t_fp32 += (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        out8 = sess_int8.run([out_name], {in_name: x})[0]
        t_int8 += (time.perf_counter() - t1) * 1000.0

        p32 = int(np.argmax(out32[0]))
        p8 = int(np.argmax(out8[0]))
        agree += int(p32 == p8)
        correct_fp32 += int(p32 == y_true)
        correct_int8 += int(p8 == y_true)
        max_diffs.append(float(np.max(np.abs(out32 - out8))))

    n = len(test_df)
    report = {
        "samples_evaluated": n,
        "fp32_size_mb": round(fp32_mb, 2),
        "int8_size_mb": round(int8_mb, 2),
        "size_reduction_pct": round((1.0 - int8_mb / fp32_mb) * 100.0, 1),
        "fp32_avg_latency_ms": round(t_fp32 / n, 1),
        "int8_avg_latency_ms": round(t_int8 / n, 1),
        "fp32_accuracy_pct": round(correct_fp32 / n * 100.0, 1),
        "int8_accuracy_pct": round(correct_int8 / n * 100.0, 1),
        "prediction_agreement_pct": round(agree / n * 100.0, 1),
        "mean_max_logit_diff": round(float(np.mean(max_diffs)), 4),
        "int8_model_path": str(int8_path),
    }
    report_path = out_dir / "quantization_int8_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
