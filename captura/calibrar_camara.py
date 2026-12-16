"""Capture checkerboard views and estimate camera intrinsics with OpenCV."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from utils import (
    CALIBRATION_DIR,
    WORK_DIR,
    checkerboard_points,
    find_checkerboard,
    open_camera,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0, help="Índice de cámara USB.")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--views", type=int, default=18)
    parser.add_argument("--square-mm", type=float, default=25.0)
    args = parser.parse_args()
    if args.views < 8 or args.square_mm <= 0:
        parser.error("Use al menos 8 vistas y un tamaño de casilla positivo.")

    camera = open_camera(args.camera, args.width, args.height)
    image_points: list[np.ndarray] = []
    object_points: list[np.ndarray] = []
    image_size: tuple[int, int] | None = None
    raw_dir = WORK_DIR / "fotos_crudas" / "camara"
    raw_dir.mkdir(parents=True, exist_ok=True)
    print("Mueva e incline el tablero para cubrir centro y bordes de la imagen.")
    print("ESPACIO acepta una vista enfocada; Q cancela.")

    try:
        while len(image_points) < args.views:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("No se pudo leer un cuadro de la cámara.")
            image_size = (frame.shape[1], frame.shape[0])
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            corners = find_checkerboard(gray)
            display = frame.copy()
            if corners is not None:
                cv2.drawChessboardCorners(display, (9, 6), corners, True)
                sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
                prompt = (
                    f"Tablero detectado | nitidez {sharpness:.0f} | "
                    f"{len(image_points)}/{args.views}; ESPACIO guarda"
                )
            else:
                sharpness = 0.0
                prompt = f"Buscando tablero | {len(image_points)}/{args.views}"
            cv2.putText(
                display, prompt, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                (40, 240, 40) if corners is not None else (0, 170, 255), 2,
            )
            cv2.imshow("Calibracion de camara", display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                print("Calibración cancelada; no se guardó una calibración parcial.")
                return
            if key == ord(" ") and corners is not None:
                if sharpness < 45:
                    print("Imagen borrosa: enfoque y repita esta vista.")
                    continue
                image_points.append(corners)
                object_points.append(checkerboard_points(args.square_mm))
                filename = raw_dir / f"vista_{len(image_points):02d}.png"
                cv2.imwrite(str(filename), frame)
                print(f"Vista {len(image_points)}/{args.views} guardada.")
    finally:
        camera.release()
        cv2.destroyAllWindows()

    if image_size is None or not image_points:
        raise RuntimeError("No se capturaron vistas válidas.")
    rms, matrix, distortion, _, _ = cv2.calibrateCamera(
        object_points, image_points, image_size, None, None
    )
    CALIBRATION_DIR.mkdir(parents=True, exist_ok=True)
    output = CALIBRATION_DIR / "camara.yml"
    storage = cv2.FileStorage(str(output), cv2.FILE_STORAGE_WRITE)
    if not storage.isOpened():
        raise OSError(f"No se pudo escribir {output}")
    storage.write("camera_matrix", matrix)
    storage.write("dist_coeffs", distortion)
    storage.write("image_width", image_size[0])
    storage.write("image_height", image_size[1])
    storage.write("rms_px", float(rms))
    storage.write("square_mm", args.square_mm)
    storage.write("views", len(image_points))
    storage.write("created_at", datetime.now().isoformat(timespec="seconds"))
    storage.release()
    print(f"Calibración guardada: {output}")
    print(f"RMS de reproyección: {rms:.4f} px")
    if rms >= 1.0:
        print("AVISO: RMS >= 1 px. Repita con vistas enfocadas y bien distribuidas.")


if __name__ == "__main__":
    main()
