"""Fit the camera-coordinate laser plane from checkerboard intersections."""

from __future__ import annotations

import argparse
from datetime import datetime

import cv2
import numpy as np

from utils import (
    CALIBRATION_DIR,
    WORK_DIR,
    BOARD_SIZE,
    checkerboard_points,
    find_checkerboard,
    fit_plane,
    open_camera,
    read_camera_calibration,
    red_line_pixels,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--positions", type=int, default=5)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    args = parser.parse_args()
    if args.positions < 3:
        parser.error("Se requieren al menos 3 posiciones del tablero.")

    matrix, distortion, calibrated_size = read_camera_calibration()
    camera_storage = cv2.FileStorage(
        str(CALIBRATION_DIR / "camara.yml"), cv2.FILE_STORAGE_READ
    )
    square_mm = camera_storage.getNode("square_mm").real()
    camera_storage.release()
    if square_mm <= 0:
        raise ValueError("El tamaño de casilla de camara.yml no es válido.")
    camera = open_camera(args.camera, args.width, args.height)
    plane_points: list[np.ndarray] = []
    distances: list[float] = []
    raw_dir = WORK_DIR / "fotos_crudas" / "laser"
    debug_dir = WORK_DIR / "debug" / "laser"
    raw_dir.mkdir(parents=True, exist_ok=True)
    debug_dir.mkdir(parents=True, exist_ok=True)
    object_template = checkerboard_points(square_mm)
    print(
        "Mueva el tablero plano a distintas profundidades dentro del haz. "
        "En cada posición mida la distancia aproximada en mm."
    )
    print("ESPACIO toma una muestra válida; Q cancela.")

    try:
        while len(plane_points) < args.positions:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("No se pudo leer un cuadro de la cámara.")
            if (frame.shape[1], frame.shape[0]) != calibrated_size:
                raise ValueError(
                    "La resolución de la cámara cambió desde su calibración; "
                    "use la misma resolución."
                )
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            corners = find_checkerboard(gray)
            display = frame.copy()
            sample = None
            line = None
            if corners is not None:
                cv2.drawChessboardCorners(display, BOARD_SIZE, corners, True)
                found, rvec, tvec = cv2.solvePnP(
                    object_template, corners, matrix, distortion
                )
                if found:
                    polygon = corners.reshape(-1, 2).astype(np.int32)
                    board_mask = np.zeros(gray.shape, dtype=np.uint8)
                    cv2.fillConvexPoly(board_mask, polygon, 255)
                    line = red_line_pixels(frame)
                    if len(line):
                        integer_line = np.round(line.reshape(-1, 2)).astype(np.int32)
                        inside = board_mask[integer_line[:, 1], integer_line[:, 0]] > 0
                        sample = line.reshape(-1, 2)[inside]
                    cv2.putText(
                        display,
                        f"Linea laser sobre tablero: {0 if sample is None else len(sample)} filas",
                        (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (40, 240, 40), 2,
                    )
            else:
                cv2.putText(
                    display, "Buscando tablero 9x6", (12, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 170, 255), 2,
                )
            cv2.imshow("Calibracion del plano laser", display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                print("Calibración cancelada; no se guardó un plano parcial.")
                return
            if key == ord(" ") and corners is not None and sample is not None and len(sample) >= 8:
                found, rvec, tvec = cv2.solvePnP(
                    object_template, corners, matrix, distortion
                )
                rotation, _ = cv2.Rodrigues(rvec)
                board_normal = rotation[:, 2]
                board_origin = tvec.reshape(3)
                rays = cv2.undistortPoints(
                    sample.reshape(-1, 1, 2), matrix, distortion
                ).reshape(-1, 2)
                rays = np.column_stack((rays, np.ones(len(rays))))
                denominators = rays @ board_normal
                valid = np.abs(denominators) > 1e-8
                scales = np.zeros(len(rays))
                scales[valid] = np.dot(board_normal, board_origin) / denominators[valid]
                valid &= scales > 0
                points = rays[valid] * scales[valid, None]
                if len(points) < 8:
                    print("La intersección no es válida; cambie la inclinación y repita.")
                    continue
                try:
                    distance = float(input("Distancia medida aproximada del tablero (mm): "))
                except ValueError:
                    print("Distancia inválida; muestra descartada.")
                    continue
                if distance <= 0:
                    print("La distancia debe ser positiva; muestra descartada.")
                    continue
                plane_points.append(points)
                distances.append(distance)
                cv2.imwrite(str(raw_dir / f"posicion_{len(plane_points):02d}.png"), frame)
                cv2.imwrite(str(debug_dir / f"posicion_{len(plane_points):02d}.png"), display)
                print(
                    f"Posición {len(plane_points)}/{args.positions}: "
                    f"{len(points)} puntos triangulados, {distance:g} mm."
                )
            elif key == ord(" ") and corners is not None:
                print("No se ve suficiente línea roja dentro del tablero; repita.")
    finally:
        camera.release()
        cv2.destroyAllWindows()

    points = np.concatenate(plane_points, axis=0)
    normal, offset, residuals = fit_plane(points)
    output = CALIBRATION_DIR / "laser.yml"
    storage = cv2.FileStorage(str(output), cv2.FILE_STORAGE_WRITE)
    if not storage.isOpened():
        raise OSError(f"No se pudo escribir {output}")
    storage.write("normal_camera", normal.reshape(3, 1))
    storage.write("offset_mm", float(offset))
    storage.write("fit_rms_mm", float(np.sqrt(np.mean(residuals**2))))
    storage.write("fit_max_mm", float(np.max(residuals)))
    storage.write("point_count", len(points))
    storage.write(
        "board_distances_mm", np.asarray(distances, dtype=np.float64).reshape(1, -1)
    )
    storage.write("created_at", datetime.now().isoformat(timespec="seconds"))
    storage.release()
    print(f"Plano láser guardado: {output}")
    print(f"n = {normal}; d = {offset:.4f} mm (n·X + d = 0)")
    print(
        f"Residuo de ajuste RMS: {np.sqrt(np.mean(residuals**2)):.4f} mm "
        f"(máx. {np.max(residuals):.4f} mm)"
    )
    print("El residuo es del ajuste geométrico, no una medición de precisión física.")


if __name__ == "__main__":
    main()
