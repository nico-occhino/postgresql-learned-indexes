import struct
import unittest
import numpy as np
from native.dli.experiments.task43_copy import HEADER, TRAILER, copy_chunks


class CopyTests(unittest.TestCase):
    def setUp(self):
        self.v = np.array([[1, 2, 3], [4, 5, 6]], dtype="<f2")
        self.r = np.array([4, 9], dtype="<u2")
        self.rc = np.array([6, 8], dtype="<u2")

    def test_wire_format_and_id_mapping(self):
        chunks = list(copy_chunks([2], self.v, self.r, self.rc))
        self.assertEqual(chunks[0], HEADER)
        self.assertEqual(chunks[-1], TRAILER)
        b = chunks[1]
        fields, id_len, point, vec_len, dim, reserved = struct.unpack_from(">hiiihh", b)
        self.assertEqual((fields, id_len, point, vec_len, dim, reserved), (4, 4, 2, 10, 3, 0))
        self.assertEqual(np.frombuffer(b, dtype=">f2", count=3, offset=18).tolist(), [4, 5, 6])
        self.assertEqual(struct.unpack_from(">iiii", b, 24), (4, 9, 4, 8))

    def test_reject_bad_inputs(self):
        for ids in ([1, 1], [0], [3], [True]):
            with self.assertRaises(ValueError):
                list(copy_chunks(ids, self.v, self.r, self.rc))
        with self.assertRaises(ValueError):
            list(copy_chunks([1], self.v, np.array([4]), self.rc))
        with self.assertRaises(ValueError):
            list(copy_chunks([1], self.v.astype("float32"), self.r, self.rc))
        zero = self.v.copy()
        zero[0] = 0
        with self.assertRaises(ValueError):
            list(copy_chunks([1], zero, self.r, self.rc))

    def test_empty_batch_has_valid_framing(self):
        self.assertEqual(list(copy_chunks([], self.v, self.r, self.rc)), [HEADER, TRAILER])


if __name__ == "__main__":
    unittest.main()
