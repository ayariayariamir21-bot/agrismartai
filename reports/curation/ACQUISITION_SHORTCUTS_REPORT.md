# Acquisition Shortcuts Analysis — Persistent Risks After Preprocessing

**Scope:** Classification subset (`12,157` images). Analysis based on Phase 3/4 measurements and `configs/preprocessing.yaml` (`224x224` bicubic letterbox + neutral-gray `(124, 116, 104)` alpha compositing and padding).

> **Key conclusion:** **Resizing all images to `224x224` does NOT eliminate acquisition shortcuts.** Several source- and class-specific artifacts remain directly observable in the preprocessed `(3, 224, 224)` tensors.

---

## 1. The `739` Images at `224x224`

### Source × Class Distribution **[Measured]**

| Source dataset | `deficiencia_nutricional` | `virosis` | `fumagina` | All other 6 classes | Total |
|---|---:|---:|---:|---:|---:|
| `Olive Leaf Disease — Clean Unified Dataset` | **253** (100%) | **249** (100%) | **237** (100%) | **0** | **739** |
| All other 3 sources | 0 | 0 | 0 | 0 | 0 |

### Why Resizing to `224x224` Does **NOT** Solve This Shortcut

1. **Frequency-spectrum / interpolation mismatch:** The `739` native `224x224` images undergo a **`1.0×` pass-through** (no downsampling anti-aliasing), retaining their original JPEG block/sharpness signature, whereas `640x640` images (`8,108`) are downsampled by `0.35×` and `800x600` images (`2,989`) by `0.28×` with bicubic smoothing.
2. **Border padding mismatch:** `224x224` (`1:1`) and `640x640` (`1:1`) produce **`0 px`** of letterbox padding, while `800x600` (`4:3`) produces **`28 px` of neutral gray padding** at top and bottom.
3. **Color-cast / studio background persistence:** As measured in Phase 3, all three minority classes share a distinct blue-shifted studio background (`mean_b = 220.5–223.6`, `brightness_mean = 206.2–217.4`, `B > G > R`), which survives letterboxing and ImageNet normalization intact.
4. **Absence of black rotation corners:** `0 / 739` of these images have black rotation corners, unlike `1,865` images across the other 6 classes.

---

## 2. The `321` Panoramic `RGBA` PNG Images

### Source × Class × Resolution Distribution **[Measured]**

| Upstream source | Class | `1912x536` | `1920x540` | Total |
|---|---|---:|---:|---:|
| `Olive Leaf Disease (Edincik)` | `sano` | 34 | 83 | **117** |
| `Olive Leaf Disease — Clean Unified Dataset` | `sano` | 67 | 129 | **196** |
| `Olive Leaf Disease — Clean Unified Dataset` | `repilo` | 0 | 8 | **8** |
| **Total** | | **101** | **220** | **321** |

- **Alpha-compositing behavior [Measured]:** **All `321 / 321` RGBA images have actual transparency (`alpha_min < 255`) AND non-white hidden RGB pixels beneath `alpha == 0`.** Blind `.convert("RGB")` would inject corrupted background pixels.
- **Residual shortcut after preprocessing:** Explicit alpha compositing onto ImageNet-mean neutral gray `(124, 116, 104)` prevents corrupt RGB leakage and avoids hard canvas seams, **but** aspect-ratio-preserving letterboxing maps `1920x540` (`3.56:1`) to a narrow **`224x63`** horizontal band. Thus **`71.9%` of the `224x224` input tensor consists of constant `~0.0` normalized gray pixels** — an unmistakable geometric signature present almost exclusively in **`sano` (`313 / 321 = 97.5%`)**.

---

## 3. The `1,865` Images with Baked-In Black Rotation Padding Corners (`15.34%`)

### Breakdown by Class and Source **[Measured]**

- **By source:** `Clean Unified Dataset`: **`1,422`**, `Roboflow`: **`443`**, `Olive Leaf Image Dataset`: **`0`**, `Edincik`: **`0`**.
- **By class:** `repilo`: `566`, `aculus_olearius`: `442`, `cochinilla_tizne`: `402`, `sano`: `349`, `antracnosis`: `55`, `tuberculosis`: `51`, `deficiencia_nutricional`: **`0`**, `fumagina`: **`0`**, `virosis`: **`0`**.
- **Residual shortcut after preprocessing:** Because original pixels are intentionally preserved (not destructively cropped), those dark triangular corners remain **fully visible** in `224x224` tensors during training, validation, and testing. Meanwhile, `DynamicTrainTransform` fills *new* rotations with neutral gray `(124, 116, 104)`, so **baked-in black triangles remain strictly correlated with the `Clean Unified` and `Roboflow` sources** and absent from the 3 `224x224` minority classes and `Edincik`.

---

## 4. Mitigations Recommended for Future Modeling (Do Not Apply Yet)

1. **Slice-based evaluation:** Report metrics separately by resolution (`224x224` vs `640x640` vs `800x600` vs panoramic RGBA), by source, and by `has_black_padding_corners`.
2. **Shortcut audit probes (Phase 5 diagnostic):** Test a simple metadata/background baseline (e.g., padding fraction + border RGB) alongside EfficientNet-B0 to quantify how much accuracy is explained by acquisition shortcuts alone.
3. **Additional real-world data:** Collecting native field/leaf images for minority classes (`deficiencia_nutricional`, `virosis`, `fumagina`, `antracnosis`, `tuberculosis`) is the only true fix for the `224x224` and organ-mismatch shortcuts.
