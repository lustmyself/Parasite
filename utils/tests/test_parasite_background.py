import unittest
from unittest.mock import patch

from utils.system import parasite_background


class LowIoPriorityTests(unittest.TestCase):
    def test_outside_windows_nothing_changes(self):
        with patch.object(parasite_background.sys, "platform", "linux"), \
                patch.object(parasite_background, "_set_io_priority") as setter:
            with parasite_background.low_io_priority() as lowered:
                self.assertFalse(lowered)
        setter.assert_not_called()

    def test_lowered_for_the_block_then_normal_again(self):
        calls = []
        with patch.object(parasite_background.sys, "platform", "win32"), \
                patch.object(parasite_background, "_set_io_priority", side_effect=lambda v: calls.append(v) or True):
            with self.assertRaises(RuntimeError):
                with parasite_background.low_io_priority() as lowered:
                    self.assertTrue(lowered)
                    raise RuntimeError("the work failed")
        self.assertEqual(calls, [parasite_background.IO_PRIORITY_LOW, parasite_background.IO_PRIORITY_NORMAL])

    def test_a_refused_change_is_not_undone(self):
        calls = []
        with patch.object(parasite_background.sys, "platform", "win32"), \
                patch.object(parasite_background, "_set_io_priority", side_effect=lambda v: calls.append(v) and False):
            with parasite_background.low_io_priority() as lowered:
                self.assertFalse(lowered)
        self.assertEqual(calls, [parasite_background.IO_PRIORITY_LOW])


if __name__ == "__main__":
    unittest.main()
