"""Boucle d'entraînement CPU-friendly EfficientNet-B0 avec barrière de finalisation (Phase 5)."""

from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import yaml
from torch import nn
from torch.utils.data import DataLoader

from agrismart.data.dataset import (
    OliveLeafDataset,
    build_weighted_sampler_from_labels,
    compute_class_weights,
)
from agrismart.data.transforms import build_eval_transform, build_train_transform
from agrismart.evaluation.metrics import (
    compute_classification_metrics,
    compute_shortcut_slice_metrics,
    save_evaluation_report,
)
from agrismart.models.efficientnet import (
    build_efficientnet_b0,
    count_parameters,
    set_backbone_trainable,
)


@dataclass
class TrainingConfig:
    """Hyperparamètres d'entraînement reproductibles orientés CPU."""

    track: str = "olive_leaf"
    epochs: int = 12
    warmup_epochs: int = 3
    batch_size: int = 16
    learning_rate: float = 1e-3
    backbone_lr: float = 1e-4
    weight_decay: float = 1e-4
    label_smoothing: float = 0.05
    loss_weighting_scheme: str = "sqrt_inv"
    effective_num_beta: float = 0.999
    use_weighted_sampler: bool = False
    early_stopping_patience: int = 4
    monitor_metric: str = "macro_f1"
    seed: int = 42
    num_workers: int = 0
    cpu_threads: int = 2
    pretrained: bool = True
    dropout: float = 0.2
    unfreeze_last_n_blocks: int = 2
    allow_provisional_benchmark: bool = False

    @classmethod
    def from_yaml(cls, path: Path) -> "TrainingConfig":
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            raise ValueError(f"Configuration YAML invalide : {path}")
        known = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in raw.items() if k in known}
        return cls(**filtered)


def set_deterministic_seed(seed: int, cpu_threads: int = 2) -> None:
    """Fixe les graines aléatoires et le nombre de threads CPU PyTorch."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if cpu_threads > 0:
        torch.set_num_threads(cpu_threads)


def _train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    epoch_idx: int = 0,
    log_every: int = 50,
) -> float:
    model.train()
    running_loss = 0.0
    total = 0
    num_batches = len(loader)
    t_ep = time.perf_counter()
    for batch_idx, (inputs, targets) in enumerate(loader, start=1):
        inputs = inputs.to(device)
        targets = targets.to(device)
        optimizer.zero_grad(set_to_none=True)
        outputs = model(inputs)
        loss = criterion(outputs, targets)
        loss.backward()
        optimizer.step()
        bs = int(targets.size(0))
        running_loss += float(loss.item()) * bs
        total += bs
        if log_every > 0 and num_batches >= log_every and (batch_idx % log_every == 0 or batch_idx == num_batches):
            elapsed = time.perf_counter() - t_ep
            print(
                f"  [Epoch {epoch_idx}] batch {batch_idx}/{num_batches} "
                f"avg_loss={running_loss / max(total, 1):.4f} elapsed={elapsed:.1f}s",
                flush=True,
            )
    return running_loss / max(total, 1)


def evaluate_loader(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    class_names: list[str],
) -> tuple[float, dict[str, Any], list[int], list[int]]:
    """Évalue un DataLoader et retourne (loss, métriques, y_true, y_pred)."""
    model.eval()
    running_loss = 0.0
    total = 0
    y_true: list[int] = []
    y_pred: list[int] = []
    with torch.no_grad():
        for inputs, targets in loader:
            inputs = inputs.to(device)
            targets = targets.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, targets)
            preds = outputs.argmax(dim=1)
            bs = int(targets.size(0))
            running_loss += float(loss.item()) * bs
            total += bs
            y_true.extend(int(x) for x in targets.cpu().tolist())
            y_pred.extend(int(x) for x in preds.cpu().tolist())
    avg_loss = running_loss / max(total, 1)
    metrics = compute_classification_metrics(y_true, y_pred, class_names)
    return avg_loss, metrics, y_true, y_pred


def train_classifier(
    manifest_csv: Path,
    raw_root: Path,
    output_dir: Path,
    config: TrainingConfig,
    preprocessing_config: dict[str, Any] | None = None,
    class_to_idx: dict[str, int] | None = None,
    state_json: Path | None = None,
    features_csv: Path | None = None,
    resume_from: Path | None = None,
) -> dict[str, Any]:
    """Entraîne EfficientNet-B0 sur CPU avec barrière de finalisation explicite."""
    manifest_csv = Path(manifest_csv).resolve()
    raw_root = Path(raw_root).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    # Barrière de finalisation : interdit de s'entraîner sur un jeu non finalisé sans opt-in
    resolved_state_path = (
        Path(state_json).resolve()
        if state_json is not None
        else manifest_csv.parent / f"{config.track}_state.json"
    )
    dataset_state = "UNKNOWN"
    is_finalized = False
    if resolved_state_path.is_file():
        state_data = json.loads(resolved_state_path.read_text(encoding="utf-8"))
        is_finalized = bool(state_data.get("finalized", False))
        dataset_state = str(state_data.get("dataset_state", state_data.get("status", "UNKNOWN")))
        if not is_finalized and not config.allow_provisional_benchmark:
            raise RuntimeError(
                f"Entraînement bloqué : le jeu de données '{resolved_state_path}' n'est pas finalisé "
                f"(finalized={is_finalized}, state={dataset_state}). "
                "Effectuez la validation humaine ou activez explicitement allow_provisional_benchmark=True."
            )
    elif not config.allow_provisional_benchmark:
        raise RuntimeError(
            f"Fichier d'état introuvable ({resolved_state_path}). "
            "Fournissez un state.json finalisé ou activez allow_provisional_benchmark=True."
        )

    set_deterministic_seed(config.seed, cpu_threads=config.cpu_threads)
    device = torch.device("cpu")
    prep_cfg = preprocessing_config or {}
    apply_exif = bool(prep_cfg.get("image", {}).get("apply_exif_transpose", True))

    df_all = pd.read_csv(manifest_csv)
    if class_to_idx is None:
        c2i_path = manifest_csv.parent / "class_to_idx.json"
        if c2i_path.is_file():
            class_to_idx = json.loads(c2i_path.read_text(encoding="utf-8"))
        else:
            classes = sorted(df_all["class_label"].astype(str).unique().tolist())
            class_to_idx = {c: i for i, c in enumerate(classes)}
    class_to_idx = {str(k): int(v) for k, v in class_to_idx.items()}
    class_names = [c for c, _ in sorted(class_to_idx.items(), key=lambda kv: kv[1])]

    train_tf = build_train_transform(prep_cfg, seed=config.seed)
    eval_tf = build_eval_transform(prep_cfg)

    train_ds = OliveLeafDataset(
        manifest_csv=manifest_csv,
        raw_root=raw_root,
        split="train",
        class_to_idx=class_to_idx,
        transform=train_tf,
        apply_exif_transpose=apply_exif,
    )
    val_ds = OliveLeafDataset(
        manifest_csv=manifest_csv,
        raw_root=raw_root,
        split="val",
        class_to_idx=class_to_idx,
        transform=eval_tf,
        apply_exif_transpose=apply_exif,
    )
    test_ds = OliveLeafDataset(
        manifest_csv=manifest_csv,
        raw_root=raw_root,
        split="test",
        class_to_idx=class_to_idx,
        transform=eval_tf,
        apply_exif_transpose=apply_exif,
    )

    if len(train_ds) == 0 or len(val_ds) == 0:
        raise ValueError(
            f"Splits vides interdits pour l'entraînement : train={len(train_ds)}, val={len(val_ds)}"
        )

    if config.use_weighted_sampler and config.loss_weighting_scheme in {"balanced", "sqrt_inv"}:
        sampler = build_weighted_sampler_from_labels(
            train_ds.targets,
            scheme=config.loss_weighting_scheme,
            seed=config.seed,
        )
        train_loader = DataLoader(
            train_ds,
            batch_size=config.batch_size,
            sampler=sampler,
            num_workers=config.num_workers,
        )
    else:
        gen = torch.Generator()
        gen.manual_seed(config.seed)
        train_loader = DataLoader(
            train_ds,
            batch_size=config.batch_size,
            shuffle=True,
            generator=gen,
            num_workers=config.num_workers,
        )

    val_loader = DataLoader(
        val_ds,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
    )
    test_loader = (
        DataLoader(
            test_ds,
            batch_size=config.batch_size,
            shuffle=False,
            num_workers=config.num_workers,
        )
        if len(test_ds) > 0
        else None
    )

    if config.loss_weighting_scheme != "none" and not config.use_weighted_sampler:
        class_weights = compute_class_weights(
            train_ds.get_class_counts(),
            class_to_idx,
            scheme=config.loss_weighting_scheme,
            effective_num_beta=config.effective_num_beta,
        ).to(device)
    else:
        class_weights = None

    criterion = nn.CrossEntropyLoss(
        weight=class_weights,
        label_smoothing=config.label_smoothing,
    )

    ckpt_path = output_dir / "best_model.pt"
    resume_path = Path(resume_from).resolve() if resume_from is not None else None
    resume_ckpt: dict[str, Any] | None = None
    if resume_path is not None:
        if not resume_path.is_file():
            raise FileNotFoundError(f"Checkpoint de reprise introuvable : {resume_path}")
        resume_ckpt = torch.load(resume_path, map_location="cpu", weights_only=False)
        if not ckpt_path.is_file():
            torch.save(resume_ckpt, ckpt_path)

    start_epoch = int(resume_ckpt.get("best_epoch", 0)) + 1 if resume_ckpt is not None else 1
    in_finetune_at_start = resume_ckpt is not None and start_epoch > config.warmup_epochs
    start_frozen = (config.warmup_epochs > 0) and not in_finetune_at_start

    model = build_efficientnet_b0(
        num_classes=len(class_names),
        pretrained=(config.pretrained and resume_ckpt is None),
        dropout=config.dropout,
        freeze_backbone=start_frozen,
        unfreeze_last_n_blocks=0,
    ).to(device)
    if resume_ckpt is not None:
        model.load_state_dict(resume_ckpt["state_dict"])

    model_cfg = {
        "architecture": "efficientnet_b0",
        "num_classes": len(class_names),
        "dropout": config.dropout,
        "pretrained": config.pretrained,
    }

    if in_finetune_at_start:
        if config.unfreeze_last_n_blocks < 0:
            set_backbone_trainable(model, trainable=True, unfreeze_last_n_blocks=0)
        else:
            set_backbone_trainable(
                model,
                trainable=False,
                unfreeze_last_n_blocks=config.unfreeze_last_n_blocks,
            )
        feature_params = [p for p in model.features.parameters() if p.requires_grad]
        clf_params = [p for p in model.classifier.parameters() if p.requires_grad]
        param_groups = [{"params": clf_params, "lr": config.learning_rate * 0.5}]
        if feature_params:
            param_groups.insert(0, {"params": feature_params, "lr": config.backbone_lr})
        optimizer = torch.optim.AdamW(param_groups, weight_decay=config.weight_decay)
        remaining = max(1, config.epochs - start_epoch + 1)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=remaining)
    elif start_frozen:
        optimizer = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad],
            lr=config.learning_rate,
            weight_decay=config.weight_decay,
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max(1, config.warmup_epochs - start_epoch + 1)
        )
    else:
        optimizer = torch.optim.AdamW(
            [
                {"params": list(model.features.parameters()), "lr": config.backbone_lr},
                {"params": list(model.classifier.parameters()), "lr": config.learning_rate},
            ],
            weight_decay=config.weight_decay,
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max(1, config.epochs - start_epoch + 1)
        )

    best_score = float(resume_ckpt.get("best_score", -1.0)) if resume_ckpt is not None else -1.0
    best_val_loss = float("inf")
    best_epoch = int(resume_ckpt.get("best_epoch", 0)) if resume_ckpt is not None else 0
    epochs_no_improve = 0
    history: list[dict[str, Any]] = []

    if resume_ckpt is not None:
        print(
            f"[Resume] Loaded {resume_path.name} (best_epoch={best_epoch}, "
            f"best_score={best_score:.4f}) -> continuing at epoch {start_epoch}/{config.epochs} "
            f"(in_finetune={in_finetune_at_start}, trainable_params={count_parameters(model)['trainable']})",
            flush=True,
        )

    for epoch in range(start_epoch, config.epochs + 1):
        # Passage phase warm-up -> fine-tuning progressif
        if start_frozen and not in_finetune_at_start and epoch == config.warmup_epochs + 1:
            if config.unfreeze_last_n_blocks < 0:
                set_backbone_trainable(model, trainable=True, unfreeze_last_n_blocks=0)
            else:
                set_backbone_trainable(
                    model,
                    trainable=False,
                    unfreeze_last_n_blocks=config.unfreeze_last_n_blocks,
                )
            feature_params = [p for p in model.features.parameters() if p.requires_grad]
            clf_params = [p for p in model.classifier.parameters() if p.requires_grad]
            param_groups = [{"params": clf_params, "lr": config.learning_rate * 0.5}]
            if feature_params:
                param_groups.insert(0, {"params": feature_params, "lr": config.backbone_lr})
            optimizer = torch.optim.AdamW(param_groups, weight_decay=config.weight_decay)
            remaining = max(1, config.epochs - config.warmup_epochs)
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=remaining)

        t0 = time.perf_counter()
        train_loss = _train_one_epoch(
            model,
            train_loader,
            criterion,
            optimizer,
            device,
            epoch_idx=epoch,
            log_every=50,
        )
        val_loss, val_metrics, _, _ = evaluate_loader(
            model, val_loader, criterion, device, class_names
        )
        scheduler.step()
        ep_elapsed = time.perf_counter() - t0
        print(
            f"[Epoch {epoch}/{config.epochs}] "
            f"train_loss={train_loss:.4f} val_loss={val_loss:.4f} "
            f"val_macro_f1={val_metrics['macro_f1']:.4f} "
            f"val_bal_acc={val_metrics['balanced_accuracy']:.4f} "
            f"elapsed={ep_elapsed:.1f}s",
            flush=True,
        )

        score = float(val_metrics.get(config.monitor_metric, val_metrics["macro_f1"]))
        param_stats = count_parameters(model)
        record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "val_loss": round(val_loss, 4),
            "val_accuracy": val_metrics["accuracy"],
            "val_balanced_accuracy": val_metrics["balanced_accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
            "val_weighted_f1": val_metrics["weighted_f1"],
            "trainable_params": param_stats["trainable"],
            "lr_head": round(float(optimizer.param_groups[-1]["lr"]), 7),
        }
        history.append(record)

        improved = (score > best_score) or (
            score == best_score and val_loss < best_val_loss
        )
        if improved:
            best_score = score
            best_val_loss = val_loss
            best_epoch = epoch
            epochs_no_improve = 0
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "class_to_idx": class_to_idx,
                    "class_names": class_names,
                    "model_config": model_cfg,
                    "preprocessing_config": prep_cfg,
                    "training_config": asdict(config),
                    "dataset_state": dataset_state,
                    "is_finalized": is_finalized,
                    "best_epoch": best_epoch,
                    "best_score": round(best_score, 4),
                },
                ckpt_path,
            )
        else:
            epochs_no_improve += 1
            if (
                config.early_stopping_patience > 0
                and epochs_no_improve >= config.early_stopping_patience
            ):
                break

    # Recharge le meilleur checkpoint pour l'évaluation finale val / test
    best_ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    model.load_state_dict(best_ckpt["state_dict"])
    val_loss_best, val_metrics_best, _, _ = evaluate_loader(
        model, val_loader, criterion, device, class_names
    )
    eval_dir = output_dir / "evaluation"
    val_artifacts = save_evaluation_report(val_metrics_best, eval_dir, split_name="val")

    test_summary: dict[str, Any] | None = None
    test_artifacts: dict[str, Path] = {}
    if test_loader is not None:
        test_loss_best, test_metrics_best, y_test_true, y_test_pred = evaluate_loader(
            model, test_loader, criterion, device, class_names
        )
        shortcut_slices: dict[str, Any] | None = None
        if features_csv is not None and Path(features_csv).is_file():
            feat_df = pd.read_csv(features_csv).set_index("relative_path")
            paths = test_ds.df["source_image_path"].astype(str).tolist()
            native_mask: list[bool] = []
            non_native_mask: list[bool] = []
            rgba_mask: list[bool] = []
            non_rgba_mask: list[bool] = []
            for rel_p in paths:
                if rel_p in feat_df.index:
                    row = feat_df.loc[rel_p]
                    is_224 = int(row["width"]) == 224 and int(row["height"]) == 224
                    is_rgba = str(row["color_mode"]) == "RGBA"
                else:
                    is_224 = False
                    is_rgba = False
                native_mask.append(is_224)
                non_native_mask.append(not is_224)
                rgba_mask.append(is_rgba)
                non_rgba_mask.append(not is_rgba)
            shortcut_slices = compute_shortcut_slice_metrics(
                y_test_true,
                y_test_pred,
                class_names,
                {
                    "native_224x224": native_mask,
                    "non_224x224": non_native_mask,
                    "rgba_panoramic": rgba_mask,
                    "non_rgba": non_rgba_mask,
                },
            )
            test_metrics_best["shortcut_slices"] = shortcut_slices

        test_artifacts = save_evaluation_report(test_metrics_best, eval_dir, split_name="test")
        test_summary = {
            "loss": round(test_loss_best, 4),
            "accuracy": test_metrics_best["accuracy"],
            "balanced_accuracy": test_metrics_best["balanced_accuracy"],
            "macro_f1": test_metrics_best["macro_f1"],
            "weighted_f1": test_metrics_best["weighted_f1"],
            "num_samples": test_metrics_best["num_samples"],
        }
        if shortcut_slices is not None:
            test_summary["shortcut_slices"] = shortcut_slices

    (output_dir / "training_history.json").write_text(
        json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    pd.DataFrame(history).to_csv(output_dir / "training_history.csv", index=False, encoding="utf-8")

    summary: dict[str, Any] = {
        "track": config.track,
        "dataset_state": dataset_state,
        "is_finalized": is_finalized,
        "epochs_completed": len(history),
        "best_epoch": best_epoch,
        "monitor_metric": config.monitor_metric,
        "best_val_score": round(best_score, 4),
        "best_val_metrics": {
            "loss": round(val_loss_best, 4),
            "accuracy": val_metrics_best["accuracy"],
            "balanced_accuracy": val_metrics_best["balanced_accuracy"],
            "macro_f1": val_metrics_best["macro_f1"],
            "weighted_f1": val_metrics_best["weighted_f1"],
            "num_samples": val_metrics_best["num_samples"],
        },
        "test_metrics": test_summary,
        "class_names": class_names,
        "train_samples": len(train_ds),
        "val_samples": len(val_ds),
        "test_samples": len(test_ds),
        "checkpoint_path": str(ckpt_path),
        "resumed_from": str(resume_path) if resume_path is not None else None,
        "evaluation_artifacts": {
            **{f"val_{k}": str(v) for k, v in val_artifacts.items()},
            **{f"test_{k}": str(v) for k, v in test_artifacts.items()},
        },
    }
    (output_dir / "training_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary
