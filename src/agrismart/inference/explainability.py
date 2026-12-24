"""Explicabilité Grad-CAM légère pour EfficientNet-B0 (100 % CPU & hors-ligne)."""

from __future__ import annotations

import base64
import io

import numpy as np
import torch
from PIL import Image
from torch import nn

from agrismart.data.preprocessing import (
    DEFAULT_NEUTRAL_RGB,
    convert_to_rgb_deterministic,
    resize_with_aspect_ratio_and_pad,
)


def _jet_like_colormap(cam: np.ndarray) -> np.ndarray:
    """Palette thermique [0, 1] -> RGB uint8 (bleu -> cyan -> jaune -> rouge), sans dépendance externe."""
    x = np.clip(cam, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def compute_gradcam_overlay_base64(
    model: nn.Module,
    input_tensor: torch.Tensor,
    pil_img: Image.Image,
    target_class_idx: int | None = None,
    target_size: tuple[int, int] = (224, 224),
    bg_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
    alpha: float = 0.42,
) -> tuple[str, int]:
    """Calcule la carte Grad-CAM sur la dernière couche conv d'EfficientNet-B0.

    Retourne `(png_base64_data_uri, predicted_or_target_idx)`.
    """
    if not hasattr(model, "features"):
        raise ValueError("Le modèle doit exposer un attribut `features` (ex. EfficientNet-B0).")

    target_layer = model.features[-1]
    activations: list[torch.Tensor] = []
    gradients: list[torch.Tensor] = []

    def fwd_hook(_module: nn.Module, _inp: object, out: torch.Tensor) -> None:
        activations.append(out.detach())

    def bwd_hook(_module: nn.Module, _grad_in: object, grad_out: tuple[torch.Tensor, ...]) -> None:
        gradients.append(grad_out[0].detach())

    h_fwd = target_layer.register_forward_hook(fwd_hook)
    h_bwd = target_layer.register_full_backward_hook(bwd_hook)
    try:
        model.eval()
        model.zero_grad(set_to_none=True)
        inp = input_tensor.clone().detach().requires_grad_(True)
        logits = model(inp)
        cls_idx = int(target_class_idx) if target_class_idx is not None else int(logits.argmax(dim=1).item())
        score = logits[0, cls_idx]
        score.backward()
    finally:
        h_fwd.remove()
        h_bwd.remove()

    if not activations or not gradients:
        raise RuntimeError("Impossible de capturer les activations ou gradients Grad-CAM.")

    act = activations[0][0]  # (C, H, W)
    grad = gradients[0][0]   # (C, H, W)
    weights = grad.mean(dim=(1, 2), keepdim=True)
    cam = torch.relu((weights * act).sum(dim=0)).cpu().numpy()

    cam_max = float(cam.max())
    if cam_max > 1e-8:
        cam = cam / cam_max
    else:
        cam = np.zeros_like(cam, dtype=np.float32)

    cam_img = Image.fromarray((cam * 255.0).astype(np.uint8), mode="L").resize(
        target_size, resample=Image.Resampling.BILINEAR
    )
    cam_norm = np.asarray(cam_img, dtype=np.float32) / 255.0
    heatmap_rgb = _jet_like_colormap(cam_norm).astype(np.float32)

    base_rgb = convert_to_rgb_deterministic(pil_img, bg_rgb=bg_rgb)
    base_canvas = resize_with_aspect_ratio_and_pad(
        base_rgb, target_size=target_size, pad_fill_rgb=bg_rgb
    )
    base_arr = np.asarray(base_canvas, dtype=np.float32)

    blend = np.clip((1.0 - alpha) * base_arr + alpha * heatmap_rgb, 0.0, 255.0).astype(np.uint8)
    out_img = Image.fromarray(blend, mode="RGB")

    buf = io.BytesIO()
    out_img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}", cls_idx
