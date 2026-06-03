"""
single_image_threshold_debug.py

Prueba controlada de segmentacion simple sobre UNA imagen del subset de desarrollo.

Objetivo:
- Usar una imagen benigna facil: benign (68)
- Probar umbrales oscuros simples sobre la imagen preprocesada
- Seleccionar componentes conectadas con una heuristica clasica
- Comparar contra la mascara manual
- Guardar figuras para inspeccion visual

Este script es SOLO de calibracion.
No es todavia el modulo final de segmentacion.
"""

from pathlib import Path
from typing import Dict, Tuple

import cv2
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from data_loading import read_grayscale_image
from preprocessing import preprocess_ultrasound_image


TARGET_IMAGE_ID = "benign (68)"
PERCENTILES = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50]


def binarize_mask(mask: np.ndarray) -> np.ndarray:
    """Convierte una mascara manual en booleana."""
    return mask > 0


def fill_holes(mask: np.ndarray) -> np.ndarray:
    """Rellena huecos internos."""
    mask_u8 = (mask.astype(np.uint8)) * 255

    h, w = mask_u8.shape
    flood = mask_u8.copy()
    flood_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)

    cv2.floodFill(flood, flood_mask, (0, 0), 255)

    flood_inv = cv2.bitwise_not(flood)
    filled = cv2.bitwise_or(mask_u8, flood_inv)

    return filled > 0


def clean_mask(mask: np.ndarray) -> np.ndarray:
    """Morfologia suave."""
    mask_u8 = (mask.astype(np.uint8)) * 255

    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    closed = cv2.morphologyEx(mask_u8, cv2.MORPH_CLOSE, kernel_close)
    filled = fill_holes(closed > 0)

    opened = cv2.morphologyEx(
        (filled.astype(np.uint8)) * 255,
        cv2.MORPH_OPEN,
        kernel_open,
    )

    return opened > 0


def keep_largest_component(mask: np.ndarray) -> np.ndarray:
    """Conserva el mayor componente conectado."""
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8),
        connectivity=8,
    )

    if n_labels <= 1:
        return np.zeros_like(mask, dtype=bool)

    largest_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return labels == largest_label


def get_valid_region(image: np.ndarray) -> np.ndarray:
    """
    Region valida de ecografia.

    Solo elimina fondo externo negro. Luego rellena huecos para no excluir
    lesiones oscuras internas.
    """
    valid = image > 1

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
    valid_u8 = (valid.astype(np.uint8)) * 255
    closed = cv2.morphologyEx(valid_u8, cv2.MORPH_CLOSE, kernel) > 0

    largest = keep_largest_component(closed)

    if largest.sum() == 0:
        largest = closed

    return fill_holes(largest)


def get_perilesional_band(mask: np.ndarray, valid_region: np.ndarray, radius: int = 15) -> np.ndarray:
    """Banda perilesional = dilatacion(mask) - mask."""
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (2 * radius + 1, 2 * radius + 1),
    )

    dilated = cv2.dilate(mask.astype(np.uint8), kernel, iterations=1) > 0
    band = np.logical_and(dilated, ~mask)
    band = np.logical_and(band, valid_region)

    return band


def component_score(component: np.ndarray, image: np.ndarray, valid_region: np.ndarray) -> float:
    """
    Puntua un componente sin usar la mascara manual.

    Criterios:
    - interior oscuro respecto de banda perilesional
    - area razonable y amplia
    - no tocar borde de imagen
    - forma no excesivamente alargada
    """
    h, w = image.shape
    area = int(component.sum())

    if area < 20:
        return -np.inf

    area_fraction = area / (h * w)

    if area_fraction < 0.00005 or area_fraction > 0.80:
        return -np.inf

    band = get_perilesional_band(component, valid_region, radius=15)

    if band.sum() < 20:
        return -np.inf

    mean_inside = float(np.mean(image[component]))
    mean_peri = float(np.mean(image[band]))

    contrast = (mean_peri - mean_inside) / (mean_peri + 1e-8)
    contrast_score = max(0.0, min(1.0, 3.0 * contrast))

    ys, xs = np.where(component)
    x_min, x_max = int(xs.min()), int(xs.max())
    y_min, y_max = int(ys.min()), int(ys.max())

    bbox_w = x_max - x_min + 1
    bbox_h = y_max - y_min + 1

    aspect_ratio = max(
        bbox_w / max(bbox_h, 1),
        bbox_h / max(bbox_w, 1),
    )

    if aspect_ratio <= 4:
        aspect_score = 1.0
    elif aspect_ratio <= 7:
        aspect_score = 0.5
    else:
        aspect_score = 0.0

    touches_border = (
        x_min <= 1
        or y_min <= 1
        or x_max >= w - 2
        or y_max >= h - 2
    )

    border_penalty = 0.35 if touches_border else 0.0

    # Para esta primera calibracion, no se penaliza por posicion.
    score = (
        0.55 * contrast_score
        + 0.25 * min(1.0, area_fraction / 0.05)
        + 0.20 * aspect_score
        - border_penalty
    )

    return float(score)


def select_best_component(mask: np.ndarray, image: np.ndarray, valid_region: np.ndarray) -> np.ndarray:
    """Selecciona el componente con mayor score."""
    n_labels, labels, _, _ = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8),
        connectivity=8,
    )

    best_score = -np.inf
    best_component = np.zeros_like(mask, dtype=bool)

    for label_id in range(1, n_labels):
        component = labels == label_id
        score = component_score(component, image, valid_region)

        if score > best_score:
            best_score = score
            best_component = component

    return clean_mask(best_component)


def compute_metrics(predicted: np.ndarray, manual: np.ndarray) -> Dict[str, float]:
    """Calcula Dice, IoU, sensibilidad y precision."""
    pred = predicted.astype(bool)
    true = manual.astype(bool)

    tp = int(np.logical_and(pred, true).sum())
    fp = int(np.logical_and(pred, ~true).sum())
    fn = int(np.logical_and(~pred, true).sum())

    dice = (2 * tp) / (2 * tp + fp + fn + 1e-8)
    iou = tp / (tp + fp + fn + 1e-8)
    sensitivity = tp / (tp + fn + 1e-8)

    if tp + fp == 0:
        precision = 0.0
    else:
        precision = tp / (tp + fp + 1e-8)

    return {
        "dice": float(dice),
        "iou": float(iou),
        "sensitivity": float(sensitivity),
        "precision": float(precision),
    }


def overlay_contour(image: np.ndarray, mask: np.ndarray, color: Tuple[int, int, int]) -> np.ndarray:
    """Dibuja contorno sobre imagen."""
    rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)

    contours, _ = cv2.findContours(
        (mask.astype(np.uint8)) * 255,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    cv2.drawContours(rgb, contours, -1, color, thickness=2)
    return rgb


def save_summary_figure(
    image: np.ndarray,
    manual_mask: np.ndarray,
    results: pd.DataFrame,
    masks_by_percentile: Dict[int, np.ndarray],
    output_path: Path,
) -> None:
    """Guarda figura comparativa de todos los percentiles."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    n = len(PERCENTILES)
    fig, axes = plt.subplots(2, n, figsize=(3.2 * n, 7))

    for idx, p in enumerate(PERCENTILES):
        mask = masks_by_percentile[p]
        metrics = results.loc[results["percentile"] == p].iloc[0]

        axes[0, idx].imshow(mask, cmap="gray")
        axes[0, idx].set_title(
            f"p{p}\nDice={metrics['dice']:.2f}\nIoU={metrics['iou']:.2f}"
        )
        axes[0, idx].axis("off")

        overlay = overlay_contour(image, manual_mask, (255, 0, 0))
        overlay = overlay_contour(overlay[:, :, 0], mask, (0, 255, 0))

        axes[1, idx].imshow(overlay)
        axes[1, idx].set_title("rojo manual\nverde estimada")
        axes[1, idx].axis("off")

    fig.suptitle(f"Calibracion de umbral oscuro - {TARGET_IMAGE_ID}")
    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    subset_path = Path("outputs/tables/dev_subset.csv")

    if not subset_path.exists():
        raise FileNotFoundError(
            "No existe outputs/tables/dev_subset.csv. "
            "Primero ejecuta src/create_dev_subset.py"
        )

    subset = pd.read_csv(subset_path)
    row = subset[subset["image_id"] == TARGET_IMAGE_ID]

    if row.empty:
        raise ValueError(
            f"No se encontro {TARGET_IMAGE_ID} en dev_subset.csv. "
            "Elegir otro TARGET_IMAGE_ID dentro del subset."
        )

    row = row.iloc[0]

    raw = read_grayscale_image(row["image_path"])
    image = preprocess_ultrasound_image(raw)
    manual = binarize_mask(read_grayscale_image(row["mask_path"]))

    valid_region = get_valid_region(image)
    valid_values = image[valid_region]

    records = []
    masks_by_percentile: Dict[int, np.ndarray] = {}

    for p in PERCENTILES:
        threshold = np.percentile(valid_values, p)

        raw_mask = np.logical_and(image <= threshold, valid_region)
        raw_mask = clean_mask(raw_mask)

        selected_mask = select_best_component(raw_mask, image, valid_region)

        metrics = compute_metrics(selected_mask, manual)

        records.append({
            "image_id": TARGET_IMAGE_ID,
            "percentile": p,
            "threshold": float(threshold),
            **metrics,
        })

        masks_by_percentile[p] = selected_mask

    results = pd.DataFrame(records)
    results = results.sort_values(by=["dice", "iou"], ascending=False)

    out_table = Path("outputs/tables/single_image_threshold_debug.csv")
    out_table.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(out_table, index=False)

    out_fig = Path("outputs/figures/single_image_threshold_debug") / f"{TARGET_IMAGE_ID.replace(' ', '_').replace('(', '').replace(')', '')}.png"

    save_summary_figure(
        image=image,
        manual_mask=manual,
        results=results.sort_values("percentile"),
        masks_by_percentile=masks_by_percentile,
        output_path=out_fig,
    )

    print("\nResultados para una imagen:")
    print(results)

    print(f"\nFigura guardada en: {out_fig}")
    print(f"Tabla guardada en: {out_table}")


if __name__ == "__main__":
    main()
