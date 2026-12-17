"""Shared camera calibration, laser extraction, and triangulation utilities."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION_DIR = ROOT / "docs" / "calibracion"
WORK_DIR = ROOT / "_work"
BOARD_SIZE = (9, 6)
LaserAxis = Literal["horizontal", "vertical"]


def laser_plane_path(axis: LaserAxis) -> Path:
    if axis not in ("horizontal", "vertical"):
        raise ValueError("La orientación del láser debe ser horizontal o vertical.")
    return CALIBRATION_DIR / f"laser_{axis}.yml"


def checkerboard_points(square_mm: float = 25.0) -> np.ndarray:
    points = np.zeros((BOARD_SIZE[0] * BOARD_SIZE[1], 3), np.float32)
    points[:, :2] = np.mgrid[0 : BOARD_SIZE[0], 0 : BOARD_SIZE[1]].T.reshape(
        -1, 2
    )
    return points * np.float32(square_mm)


def find_checkerboard(gray: np.ndarray) -> np.ndarray | None:
    flags = cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY
    found, corners = cv2.findChessboardCornersSB(gray, BOARD_SIZE, flags)
    if found:
        return corners.astype(np.float32)

    found, corners = cv2.findChessboardCorners(
        gray,
        BOARD_SIZE,
        cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE,
    )
    if not found:
        return None
    return cv2.cornerSubPix(
        gray,
        corners,
        (11, 11),
        (-1, -1),
        (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001),
    )


def checkerboard_mask(corners: np.ndarray, image_shape: tuple[int, ...]) -> np.ndarray:
    mask = np.zeros(image_shape[:2], dtype=np.uint8)
    hull = cv2.convexHull(corners.astype(np.float32))
    cv2.fillConvexPoly(mask, np.rint(hull).astype(np.int32), 255)
    return mask


def open_camera(index: int, width: int, height: int) -> cv2.VideoCapture:
    camera = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not camera.isOpened():
        camera.release()
        camera = cv2.VideoCapture(index)
    if not camera.isOpened():
        raise RuntimeError(
            f"No se pudo abrir la cámara {index}. Comprueba conexión y permisos."
        )
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return camera


def read_camera_calibration(path: Path | None = None) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
    source = path or CALIBRATION_DIR / "camara.yml"
    if not source.is_file():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_camara.py primero."
        )
    storage = cv2.FileStorage(str(source), cv2.FILE_STORAGE_READ)
    if not storage.isOpened():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_camara.py primero."
        )
    matrix = storage.getNode("camera_matrix").mat()
    distortion = storage.getNode("dist_coeffs").mat()
    width = int(storage.getNode("image_width").real())
    height = int(storage.getNode("image_height").real())
    storage.release()
    if matrix is None or distortion is None or width <= 0 or height <= 0:
        raise ValueError(f"Archivo de calibración inválido: {source}")
    return matrix, distortion, (width, height)


def read_laser_plane(
    path: Path | None = None, axis: LaserAxis = "vertical"
) -> tuple[np.ndarray, float]:
    if axis not in ("horizontal", "vertical"):
        raise ValueError("La orientación del láser debe ser horizontal o vertical.")
    source = path or laser_plane_path(axis)
    if path is None and axis == "vertical" and not source.is_file():
        legacy_source = CALIBRATION_DIR / "laser.yml"
        if legacy_source.is_file():
            source = legacy_source
    if not source.is_file():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_laser.py "
            f"--laser-axis {axis} primero."
        )
    storage = cv2.FileStorage(str(source), cv2.FILE_STORAGE_READ)
    if not storage.isOpened():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_laser.py primero."
        )
    normal = storage.getNode("normal_camera").mat()
    offset = storage.getNode("offset_mm").real()
    stored_axis = storage.getNode("laser_axis").string()
    storage.release()
    if stored_axis and stored_axis != axis:
        raise ValueError(
            f"El plano de {source} es {stored_axis}, no la orientación {axis} solicitada."
        )
    if normal is None or not math.isfinite(offset):
        raise ValueError(f"Plano láser inválido: {source}")
    normal = np.asarray(normal, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(normal))
    if norm < 1e-12:
        raise ValueError(f"Normal nula en {source}")
    return normal / norm, float(offset) / norm


def red_line_pixels(image: np.ndarray, axis: LaserAxis = "vertical") -> np.ndarray:
    if axis not in ("horizontal", "vertical"):
        raise ValueError("La orientación del láser debe ser horizontal o vertical.")
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    lower_red = cv2.inRange(hsv, np.array((0, 90, 70)), np.array((12, 255, 255)))
    upper_red = cv2.inRange(hsv, np.array((168, 90, 70)), np.array((179, 255, 255)))
    mask = cv2.bitwise_or(lower_red, upper_red)
    mask = cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8)
    )

    points = []
    bin_count = mask.shape[0] if axis == "vertical" else mask.shape[1]
    # Skip bins dominated by the perpendicular arm where the two lines cross.
    cross_arm_limit = max(
        8,
        int((mask.shape[1] if axis == "vertical" else mask.shape[0]) * 0.01),
    )
    for index in range(bin_count):
        values = np.flatnonzero(mask[index, :] if axis == "vertical" else mask[:, index])
        if values.size and values.size <= cross_arm_limit:
            if axis == "vertical":
                points.append((float(np.median(values)), float(index)))
            else:
                points.append((float(index), float(np.median(values))))
    return np.asarray(points, dtype=np.float64).reshape(-1, 1, 2)


def triangulate_pixels(
    pixels: np.ndarray,
    camera_matrix: np.ndarray,
    distortion: np.ndarray,
    normal: np.ndarray,
    offset: float,
) -> np.ndarray:
    if pixels.size == 0:
        return np.empty((0, 3), dtype=np.float64)
    normalized = cv2.undistortPoints(
        pixels.reshape(-1, 1, 2), camera_matrix, distortion
    ).reshape(-1, 2)
    rays = np.column_stack((normalized, np.ones(len(normalized))))
    denominators = rays @ normal
    valid = np.abs(denominators) > 1e-8
    scales = np.zeros(len(rays), dtype=np.float64)
    scales[valid] = -offset / denominators[valid]
    valid &= scales > 0
    return rays[valid] * scales[valid, None]


def fit_plane(points: np.ndarray) -> tuple[np.ndarray, float, np.ndarray]:
    if len(points) < 3:
        raise ValueError("Se requieren al menos tres puntos para ajustar un plano.")
    centroid = points.mean(axis=0)
    _, _, vectors = np.linalg.svd(points - centroid, full_matrices=False)
    normal = vectors[-1]
    normal /= np.linalg.norm(normal)
    offset = -float(np.dot(normal, centroid))
    residuals = np.abs(points @ normal + offset)
    return normal, offset, residuals


def fit_plane_ransac(
    points: np.ndarray,
    threshold_mm: float = 2.0,
    iterations: int = 1000,
) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 3:
        raise ValueError("Se requieren al menos tres puntos XYZ para ajustar un plano.")
    if not np.isfinite(points).all():
        raise ValueError("Los puntos del plano deben ser finitos.")
    if not math.isfinite(threshold_mm) or threshold_mm <= 0 or iterations < 1:
        raise ValueError("El umbral y las iteraciones de RANSAC deben ser positivos.")

    generator = np.random.default_rng(0)
    best_mask = np.zeros(len(points), dtype=bool)
    best_error = math.inf
    for _ in range(iterations):
        sample = points[generator.choice(len(points), 3, replace=False)]
        normal = np.cross(sample[1] - sample[0], sample[2] - sample[0])
        norm = float(np.linalg.norm(normal))
        if norm < 1e-12:
            continue
        normal /= norm
        offset = -float(np.dot(normal, sample[0]))
        residuals = np.abs(points @ normal + offset)
        mask = residuals <= threshold_mm
        count = int(mask.sum())
        error = float(np.sum(residuals[mask] ** 2))
        if count > int(best_mask.sum()) or (
            count == int(best_mask.sum()) and error < best_error
        ):
            best_mask = mask
            best_error = error

    if int(best_mask.sum()) < 3:
        raise ValueError("RANSAC no encontró un plano con al menos tres puntos.")

    inliers = best_mask
    converged = False
    for _ in range(10):
        normal, offset, _ = fit_plane(points[inliers])
        updated = np.abs(points @ normal + offset) <= threshold_mm
        if int(updated.sum()) < 3:
            raise ValueError("El ajuste robusto perdió demasiados puntos.")
        if np.array_equal(updated, inliers):
            converged = True
            break
        inliers = updated
    if not converged:
        raise ValueError("El ajuste robusto del plano no convergió.")

    normal, offset, residuals = fit_plane(points[inliers])
    return normal, offset, residuals, inliers


def save_xyz(path: Path, points: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(path, points, fmt="%.5f")
