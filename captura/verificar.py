"""Check calibration files and generated XYZ point clouds for consistency."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from utils import CALIBRATION_DIR, ROOT, read_camera_calibration, read_laser_plane


def main() -> int:
    issues = []
    camera_file = CALIBRATION_DIR / "camara.yml"
    laser_file = CALIBRATION_DIR / "laser.yml"
    try:
        matrix, distortion, resolution = read_camera_calibration(camera_file)
        storage = cv2.FileStorage(str(camera_file), cv2.FILE_STORAGE_READ)
        rms = storage.getNode("rms_px").real()
        views = int(storage.getNode("views").real())
        storage.release()
        print(f"Cámara: {resolution[0]}x{resolution[1]}, {views} vistas, RMS {rms:.4f} px")
        if rms >= 1.0:
            issues.append("RMS de cámara no es inferior a 1 px.")
    except (OSError, ValueError, FileNotFoundError) as error:
        issues.append(str(error))

    try:
        normal, offset = read_laser_plane(laser_file)
        storage = cv2.FileStorage(str(laser_file), cv2.FILE_STORAGE_READ)
        rms = storage.getNode("fit_rms_mm").real()
        count = int(storage.getNode("point_count").real())
        storage.release()
        print(
            f"Plano láser: n={normal}, d={offset:.4f} mm, "
            f"{count} puntos, RMS de ajuste {rms:.4f} mm"
        )
        if rms > 2.0:
            issues.append(
                "Residuo del plano >2 mm; revisar detección y distribución de muestras."
            )
    except (OSError, ValueError, FileNotFoundError) as error:
        issues.append(str(error))

    cloud = ROOT / "datos" / "captura" / "escaneo.xyz"
    if cloud.exists():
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
    else:
        print("Nube final pendiente: datos/captura/escaneo.xyz")

    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        return 1
    print("Verificación de archivos completada. Esto no sustituye la validación física.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
