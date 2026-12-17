import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "captura"))
import utils


class CaptureGeometryTests(unittest.TestCase):
    def test_plane_fit_recovers_known_plane(self):
        points = np.array(
            [[0, 0, 500], [100, 0, 500], [0, 100, 500], [100, 100, 500]],
            dtype=np.float64,
        )
        normal, offset, residuals = utils.fit_plane(points)
        self.assertAlmostEqual(abs(normal[2]), 1.0, places=10)
        self.assertAlmostEqual(abs(offset), 500.0, places=8)
        self.assertLess(float(np.max(residuals)), 1e-8)

    def test_robust_plane_fit_rejects_cross_plane_outliers(self):
        generator = np.random.default_rng(19)
        x, y = np.meshgrid(np.arange(10), np.arange(10))
        z = 500 + 0.1 * x - 0.2 * y + generator.normal(0, 0.05, x.shape)
        plane = np.column_stack((x.ravel(), y.ravel(), z.ravel()))
        outliers = np.column_stack(
            (
                generator.uniform(0, 9, 20),
                generator.uniform(0, 9, 20),
                generator.uniform(520, 550, 20),
            )
        )
        points = np.vstack((plane, outliers))

        normal, offset, residuals, inliers = utils.fit_plane_ransac(points)

        self.assertEqual(int(inliers.sum()), len(plane))
        self.assertEqual(len(residuals), len(plane))
        self.assertLess(float(np.sqrt(np.mean(residuals**2))), 0.1)
        expected_normal = np.array([-0.1, 0.2, 1.0])
        expected_normal /= np.linalg.norm(expected_normal)
        self.assertAlmostEqual(abs(float(normal @ expected_normal)), 1.0, places=3)
        self.assertAlmostEqual(abs(offset), 500 / np.sqrt(1.05), delta=0.5)

    def test_ray_plane_intersection_returns_camera_coordinates(self):
        pixels = np.array([[[0.0, 0.0]], [[1.0, 1.0]]])
        points = utils.triangulate_pixels(
            pixels,
            np.eye(3),
            np.zeros((5, 1)),
            np.array([0.0, 0.0, 1.0]),
            -500.0,
        )
        np.testing.assert_allclose(
            points, [[0.0, 0.0, 500.0], [500.0, 500.0, 500.0]]
        )

    def test_ray_plane_intersection_discards_points_behind_camera(self):
        points = utils.triangulate_pixels(
            np.array([[[0.0, 0.0]]]),
            np.eye(3),
            np.zeros((5, 1)),
            np.array([0.0, 0.0, 1.0]),
            500.0,
        )
        self.assertEqual(points.shape, (0, 3))

    def test_red_line_extraction_returns_row_centroids(self):
        image = np.zeros((30, 40, 3), dtype=np.uint8)
        image[5:25, 18:23] = (0, 0, 255)
        pixels = utils.red_line_pixels(image).reshape(-1, 2)
        self.assertEqual(len(pixels), 20)
        np.testing.assert_allclose(pixels[:, 0], np.full(20, 20.0))

    def test_red_line_extraction_selects_each_arm_of_a_cross(self):
        image = np.zeros((60, 80, 3), dtype=np.uint8)
        image[5:55, 38:43] = (0, 0, 255)
        image[28:33, 8:72] = (0, 0, 255)

        vertical = utils.red_line_pixels(image, "vertical").reshape(-1, 2)
        horizontal = utils.red_line_pixels(image, "horizontal").reshape(-1, 2)

        self.assertEqual(len(vertical), 45)
        np.testing.assert_allclose(vertical[:, 0], np.full(len(vertical), 40.0))
        self.assertEqual(len(horizontal), 59)
        np.testing.assert_allclose(horizontal[:, 1], np.full(len(horizontal), 30.0))

    def test_red_line_extraction_rejects_broken_perpendicular_arm(self):
        image = np.zeros((60, 1280, 3), dtype=np.uint8)
        image[5:55, 638:643] = (0, 0, 255)
        for start in range(100, 260, 20):
            image[28:33, start : start + 10] = (0, 0, 255)

        vertical = utils.red_line_pixels(image, "vertical").reshape(-1, 2)

        self.assertEqual(len(vertical), 45)
        np.testing.assert_allclose(vertical[:, 0], np.full(len(vertical), 640.0))

    def test_laser_plane_is_selected_by_axis(self):
        with tempfile.TemporaryDirectory() as directory:
            calibration_dir = Path(directory)
            with patch.object(utils, "CALIBRATION_DIR", calibration_dir):
                for axis, offset in (("vertical", -500.0), ("horizontal", -700.0)):
                    storage = cv2.FileStorage(
                        str(utils.laser_plane_path(axis)), cv2.FILE_STORAGE_WRITE
                    )
                    storage.write("normal_camera", np.array([[0.0], [0.0], [2.0]]))
                    storage.write("offset_mm", offset * 2)
                    storage.write("laser_axis", axis)
                    storage.release()

                self.assertAlmostEqual(
                    utils.read_laser_plane(axis="vertical")[1], -500.0
                )
                self.assertAlmostEqual(
                    utils.read_laser_plane(axis="horizontal")[1], -700.0
                )

    def test_vertical_laser_plane_reads_legacy_file(self):
        with tempfile.TemporaryDirectory() as directory:
            calibration_dir = Path(directory)
            legacy_file = calibration_dir / "laser.yml"
            storage = cv2.FileStorage(str(legacy_file), cv2.FILE_STORAGE_WRITE)
            storage.write("normal_camera", np.array([[0.0], [0.0], [1.0]]))
            storage.write("offset_mm", -500.0)
            storage.release()

            with patch.object(utils, "CALIBRATION_DIR", calibration_dir):
                self.assertAlmostEqual(
                    utils.read_laser_plane(axis="vertical")[1], -500.0
                )

    def test_generated_checkerboard_has_expected_inner_corners(self):
        board_path = Path(__file__).resolve().parents[1] / "captura" / "chessboard_9x6_25mm.png"
        image = cv2.imread(str(board_path), cv2.IMREAD_GRAYSCALE)
        self.assertIsNotNone(image)
        corners = utils.find_checkerboard(image)
        self.assertIsNotNone(corners)
        self.assertEqual(len(corners), 9 * 6)

    def test_checkerboard_mask_covers_perspective_board_interior(self):
        grid = np.array(
            [(x, y) for y in range(6) for x in range(9)], dtype=np.float32
        ).reshape(-1, 1, 2)
        transform = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [8, 0], [8, 5], [0, 5]]),
            np.float32([[12, 8], [91, 15], [84, 76], [5, 65]]),
        )
        corners = cv2.perspectiveTransform(grid, transform)

        mask = utils.checkerboard_mask(corners, (90, 110))

        self.assertGreater(int(np.count_nonzero(mask)), 4000)
        self.assertEqual(mask[40, 48], 255)
        self.assertEqual(mask[2, 2], 0)


if __name__ == "__main__":
    unittest.main()
