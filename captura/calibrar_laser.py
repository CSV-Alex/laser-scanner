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
    checkerboard_mask,
    checkerboard_points,
    find_checkerboard,
    fit_plane_ransac,
    laser_plane_path,
    open_camera,
    read_camera_calibration,
    red_line_pixels,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--positions", type=int, default=5)
    parser.add_argument(
        "--laser-axis",
        choices=("horizontal", "vertical"),
        default="vertical",
        help="Brazo de la cruz según su orientación en la imagen de cámara.",
    )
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
        f"Calibrando el brazo {args.laser_axis} de la cruz en la imagen. "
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
                    board_mask = checkerboard_mask(corners, gray.shape)
                    line = red_line_pixels(frame, args.laser_axis)
                    if len(line):
                        integer_line = np.round(line.reshape(-1, 2)).astype(np.int32)
                        inside = board_mask[integer_line[:, 1], integer_line[:, 0]] > 0
                        sample = line.reshape(-1, 2)[inside]
                        for x, y in sample.astype(int):
                            cv2.circle(display, (x, y), 2, (0, 255, 0), -1)
                    cv2.putText(
                        display,
                        f"Brazo {args.laser_axis}: "
                        f"{0 if sample is None else len(sample)} pixeles",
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
                suffix = "" if args.laser_axis == "vertical" else "_horizontal"
                cv2.imwrite(
                    str(raw_dir / f"posicion_{len(plane_points):02d}{suffix}.png"),
                    frame,
                )
                cv2.imwrite(
                    str(debug_dir / f"posicion_{len(plane_points):02d}{suffix}.png"),
                    display,
                )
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
    threshold_mm = 2.0
    normal, offset, residuals, inlier_mask = fit_plane_ransac(
        points, threshold_mm=threshold_mm
    )
    inlier_count = int(inlier_mask.sum())
    inlier_ratio = inlier_count / len(points)
    position_inlier_counts = []
    start = 0
    for sample_points in plane_points:
        end = start + len(sample_points)
        position_inlier_counts.append(int(inlier_mask[start:end].sum()))
        start = end
    valid_positions = sum(
        count >= 8 and count / len(sample_points) >= 0.5
        for count, sample_points in zip(position_inlier_counts, plane_points)
    )
    minimum_valid_positions = max(3, int(np.ceil(args.positions * 0.8)))
    if inlier_ratio < 0.8 or valid_positions < minimum_valid_positions:
        raise RuntimeError(
            "La calibración no es consistente: "
            f"{inlier_count}/{len(points)} puntos inlier y "
            f"{valid_positions}/{args.positions} posiciones válidas. "
            "Revise los puntos verdes y repita las muestras afectadas."
        )

    output = laser_plane_path(args.laser_axis)
    storage = cv2.FileStorage(str(output), cv2.FILE_STORAGE_WRITE)
    if not storage.isOpened():
        raise OSError(f"No se pudo escribir {output}")
    storage.write("normal_camera", normal.reshape(3, 1))
    storage.write("offset_mm", float(offset))
    storage.write("laser_axis", args.laser_axis)
    storage.write("fit_rms_mm", float(np.sqrt(np.mean(residuals**2))))
    storage.write("fit_max_mm", float(np.max(residuals)))
    storage.write("point_count", len(points))
    storage.write("inlier_count", inlier_count)
    storage.write("outlier_count", len(points) - inlier_count)
    storage.write("inlier_ratio", float(inlier_ratio))
    storage.write("fit_threshold_mm", threshold_mm)
    storage.write("position_count", len(plane_points))
    storage.write("valid_position_count", valid_positions)
    storage.write(
        "position_inlier_counts",
        np.asarray(position_inlier_counts, dtype=np.int32).reshape(1, -1),
    )
    storage.write(
        "board_distances_mm", np.asarray(distances, dtype=np.float64).reshape(1, -1)
    )
    storage.write("created_at", datetime.now().isoformat(timespec="seconds"))
    storage.release()
    print(f"Plano láser ({args.laser_axis}) guardado: {output}")
    print(f"n = {normal}; d = {offset:.4f} mm (n·X + d = 0)")
    print(
        f"RANSAC: {inlier_count}/{len(points)} puntos aceptados "
        f"({inlier_ratio:.1%}); posiciones válidas "
        f"{valid_positions}/{args.positions}; umbral {threshold_mm:.1f} mm."
    )
    print(
        f"Residuo RMS de inliers: {np.sqrt(np.mean(residuals**2)):.4f} mm "
        f"(máx. {np.max(residuals):.4f} mm)"
    )
    if valid_positions < args.positions:
        print(
            "AVISO: una o más posiciones aportaron pocos puntos al plano; "
            f"conteos: {position_inlier_counts}."
        )
    print("El residuo es del ajuste geométrico, no una medición de precisión física.")


if __name__ == "__main__":
    main()
