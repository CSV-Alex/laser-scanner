import sys
import unittest
from pathlib import Path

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

    def test_generated_checkerboard_has_expected_inner_corners(self):
        board_path = Path(__file__).resolve().parents[1] / "captura" / "chessboard_9x6_25mm.png"
        image = cv2.imread(str(board_path), cv2.IMREAD_GRAYSCALE)
        self.assertIsNotNone(image)
        corners = utils.find_checkerboard(image)
        self.assertIsNotNone(corners)
        self.assertEqual(len(corners), 9 * 6)


if __name__ == "__main__":
    unittest.main()
