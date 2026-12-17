"""Capture laser stripe views and triangulate XYZ point clouds."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from utils import (
    ROOT,
    WORK_DIR,
    LaserAxis,
    laser_plane_path,
    open_camera,
    read_camera_calibration,
    read_laser_plane,
    red_line_pixels,
    save_xyz,
    triangulate_pixels,
)


def _rotate_to_reference(points: np.ndarray, center: np.ndarray, angle_degrees: float) -> np.ndarray:
    angle = np.deg2rad(-angle_degrees)
    rotation = np.array(
        [[np.cos(angle), 0.0, np.sin(angle)],
         [0.0, 1.0, 0.0],
         [-np.sin(angle), 0.0, np.cos(angle)]],
        dtype=np.float64,
    )
    return (points - center) @ rotation.T + center


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--views", type=int, default=1)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument(
        "--laser-axis",
        choices=("horizontal", "vertical"),
        default="vertical",
        help="Brazo de la cruz según su orientación en la imagen de cámara.",
    )
    parser.add_argument(
        "--turntable-center",
        type=float,
        nargs=3,
        metavar=("X_MM", "Y_MM", "Z_MM"),
        help="Centro de giro medido en coordenadas de cámara; activa alineación por ángulo.",
    )
    args = parser.parse_args()
    if args.views < 1:
        parser.error("--views debe ser al menos 1.")

    matrix, distortion, calibrated_size = read_camera_calibration()
    laser_axis: LaserAxis = args.laser_axis
    normal, offset = read_laser_plane(axis=laser_axis)
    camera = open_camera(args.camera, args.width, args.height)
    output_dir = ROOT / "datos" / "captura"
    output_dir.mkdir(parents=True, exist_ok=True)
    debug_dir = WORK_DIR / "debug" / "captura"
    debug_dir.mkdir(parents=True, exist_ok=True)
    views: list[np.ndarray] = []
    output_suffix = "" if laser_axis == "vertical" else "_horizontal"
    print(f"Usando brazo {laser_axis}: {laser_plane_path(laser_axis)}")
    if args.views > 1 and args.turntable_center is None:
        print(
            "AVISO: varias vistas sin centro de giro no se registran; "
            "el archivo combinado no será una nube alineada."
        )
    print("Coloque el objeto mate, enfoque la línea roja y gírelo entre vistas.")
    print("ESPACIO captura la vista actual; Q finaliza.")

    try:
        while len(views) < args.views:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("No se pudo leer un cuadro de la cámara.")
            if (frame.shape[1], frame.shape[0]) != calibrated_size:
                raise ValueError(
                    "Use la misma resolución de imagen usada para calibrar la cámara."
                )
            pixels = red_line_pixels(frame, laser_axis)
            points = triangulate_pixels(pixels, matrix, distortion, normal, offset)
            display = frame.copy()
            if len(pixels):
                for x, y in pixels.reshape(-1, 2).astype(int):
                    cv2.circle(display, (x, y), 1, (0, 255, 0), -1)
            cv2.putText(
                display,
                f"Brazo {laser_axis} | puntos: {len(points)} | "
                f"vista {len(views)}/{args.views}",
                (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (40, 240, 40), 2,
            )
            cv2.imshow("Captura laser 3D", display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord(" ") and len(points) >= 10:
                view_index = len(views)
                if args.turntable_center is not None:
                    try:
                        angle = float(input(f"Ángulo de giro vista {view_index:03d} (grados): "))
                    except ValueError:
                        print("Ángulo inválido; vista descartada.")
                        continue
                    points = _rotate_to_reference(
                        points, np.asarray(args.turntable_center, dtype=float), angle
                    )
                views.append(points)
                save_xyz(
                    output_dir / f"vista_{view_index:03d}{output_suffix}.xyz",
                    points,
                )
                cv2.imwrite(
                    str(debug_dir / f"vista_{view_index:03d}{output_suffix}.png"),
                    display,
                )
                print(f"Vista {view_index:03d}: {len(points)} puntos guardados.")
                print("Gire el objeto a la siguiente posición y vuelva a pulsar ESPACIO.")
            elif key == ord(" ") and len(points) < 10:
                print("Línea insuficiente para reconstruir; ajuste iluminación y repita.")
    finally:
        camera.release()
        cv2.destroyAllWindows()

    if not views:
        print("No se guardaron vistas.")
        return
    if len(views) > 1 and args.turntable_center is None:
        print(
            f"Vistas guardadas por separado. No se creó "
            f"escaneo{output_suffix}.xyz porque las vistas no están registradas."
        )
        return
    merged = np.concatenate(views, axis=0)
    output_cloud = output_dir / f"escaneo{output_suffix}.xyz"
    save_xyz(output_cloud, merged)
    print(f"Nube combinada guardada: {output_cloud} ({len(merged)} puntos)")


if __name__ == "__main__":
    main()
