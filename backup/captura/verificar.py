"""Check calibration files and generated XYZ point clouds for consistency."""

from __future__ import annotations

import math

import cv2
import numpy as np

from utils import (
    CALIBRATION_DIR,
    ROOT,
    laser_plane_path,
    read_camera_calibration,
    read_laser_plane,
)


def main() -> int:
    issues = []
    camera_file = CALIBRATION_DIR / "camara.yml"
    try:
        _, _, resolution = read_camera_calibration(camera_file)
        storage = cv2.FileStorage(str(camera_file), cv2.FILE_STORAGE_READ)
        rms = storage.getNode("rms_px").real()
        views = int(storage.getNode("views").real())
        storage.release()
        print(f"Cámara: {resolution[0]}x{resolution[1]}, {views} vistas, RMS {rms:.4f} px")
        if rms >= 1.0:
            issues.append("RMS de cámara no es inferior a 1 px.")
    except (OSError, ValueError, FileNotFoundError) as error:
        issues.append(str(error))

    laser_files = []
    for axis in ("vertical", "horizontal"):
        candidate = laser_plane_path(axis)
        if not candidate.is_file() and axis == "vertical":
            legacy_file = CALIBRATION_DIR / "laser.yml"
            if legacy_file.is_file():
                candidate = legacy_file
        if candidate.is_file():
            laser_files.append((axis, candidate))

    if not laser_files:
        issues.append(
            "No se encontró calibración de láser. Ejecuta calibrar_laser.py "
            "para el brazo que vayas a usar."
        )
    for axis, laser_file in laser_files:
        try:
            normal, offset = read_laser_plane(axis=axis)
            storage = cv2.FileStorage(str(laser_file), cv2.FILE_STORAGE_READ)
            rms = storage.getNode("fit_rms_mm").real()
            count = int(storage.getNode("point_count").real())
            inlier_node = storage.getNode("inlier_count")
            inlier_count = int(inlier_node.real()) if not inlier_node.empty() else None
            position_count = int(storage.getNode("position_count").real())
            valid_position_count = int(
                storage.getNode("valid_position_count").real()
            )
            storage.release()
            inlier_ratio = (
                inlier_count / count
                if inlier_count is not None and count
                else None
            )
            fit_description = (
                f"{inlier_count}/{count} inliers ({inlier_ratio:.1%}), "
                f"RMS inlier {rms:.4f} mm"
                if inlier_count is not None and inlier_ratio is not None
                else f"sin metadatos RANSAC, RMS registrado {rms:.4f} mm"
            )
            print(f"Plano {axis}: n={normal}, d={offset:.4f} mm, {fit_description}")
            if rms > 2.0:
                issues.append(
                    f"Residuo del plano {axis} >2 mm; revisar detección y "
                    "distribución de muestras."
                )
            if inlier_ratio is not None and inlier_ratio < 0.8:
                issues.append(
                    f"Menos del 80 % de los puntos del plano {axis} son inliers; "
                    "revisar la selección del brazo."
                )
            if position_count > 0:
                minimum_valid_positions = max(3, math.ceil(position_count * 0.8))
                if valid_position_count < minimum_valid_positions:
                    issues.append(
                        f"Solo {valid_position_count}/{position_count} posiciones "
                        f"aportan suficientes puntos al plano {axis}."
                    )
        except (OSError, ValueError, FileNotFoundError) as error:
            issues.append(str(error))

    clouds = (
        ROOT / "datos" / "captura" / "escaneo.xyz",
        ROOT / "datos" / "captura" / "escaneo_horizontal.xyz",
    )
    existing_cloud = False
    for cloud in clouds:
        if not cloud.exists():
            continue
        existing_cloud = True
        try:
            points = np.loadtxt(cloud, dtype=np.float64)
            if points.ndim == 1:
                points = points.reshape(1, -1)
            if points.shape[1] != 3 or len(points) < 3 or not np.isfinite(points).all():
                issues.append(f"Nube XYZ con formato o coordenadas inválidas: {cloud}")
            else:
                print(f"Nube: {len(points)} puntos finitos en {cloud.relative_to(ROOT)}")
        except (OSError, ValueError) as error:
            issues.append(f"No se pudo leer la nube {cloud}: {error}")
    if not existing_cloud:
        print("Nube final pendiente: datos/captura/escaneo.xyz")

    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        return 1
    print("Verificación de archivos completada. Esto no sustituye la validación física.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
