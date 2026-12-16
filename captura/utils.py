"""Shared camera calibration, laser extraction, and triangulation utilities."""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION_DIR = ROOT / "docs" / "calibracion"
WORK_DIR = ROOT / "_work"
BOARD_SIZE = (9, 6)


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


def read_laser_plane(path: Path | None = None) -> tuple[np.ndarray, float]:
    source = path or CALIBRATION_DIR / "laser.yml"
    if not source.is_file():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_laser.py primero."
        )
    storage = cv2.FileStorage(str(source), cv2.FILE_STORAGE_READ)
    if not storage.isOpened():
        raise FileNotFoundError(
            f"No se encuentra {source}. Ejecuta calibrar_laser.py primero."
        )
    normal = storage.getNode("normal_camera").mat()
    offset = storage.getNode("offset_mm").real()
    storage.release()
    if normal is None or not math.isfinite(offset):
        raise ValueError(f"Plano láser inválido: {source}")
    normal = np.asarray(normal, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(normal))
    if norm < 1e-12:
        raise ValueError(f"Normal nula en {source}")
    return normal / norm, float(offset) / norm


def red_line_pixels(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    lower_red = cv2.inRange(hsv, np.array((0, 90, 70)), np.array((12, 255, 255)))
    upper_red = cv2.inRange(hsv, np.array((168, 90, 70)), np.array((179, 255, 255)))
    mask = cv2.bitwise_or(lower_red, upper_red)
    mask = cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8)
    )

    points = []
    for row in range(mask.shape[0]):
        xs = np.flatnonzero(mask[row])
        if xs.size:
            points.append((float(np.median(xs)), float(row)))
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


def save_xyz(path: Path, points: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(path, points, fmt="%.5f")
