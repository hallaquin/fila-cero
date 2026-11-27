import unittest

from app.rate_limit import SlidingWindow
from app.security import hash_password, verify_password


class Security(unittest.TestCase):
    def test_passwords_are_salted_and_verified(self):
        first, second = hash_password("Taquilla2026!"), hash_password("Taquilla2026!")
        self.assertNotEqual(first, second)
        self.assertNotIn("Taquilla", first)
        self.assertTrue(verify_password("Taquilla2026!", first))
        self.assertFalse(verify_password("otra", first))

    def test_locks_after_five_failures(self):
        limiter = SlidingWindow(limit=5, seconds=900)
        for _ in range(5):
            self.assertEqual(limiter.retry_after("ip"), 0)
            limiter.add("ip")
        self.assertGreater(limiter.retry_after("ip"), 0)
        self.assertEqual(limiter.retry_after("otra-ip"), 0)


if __name__ == "__main__":
    unittest.main()
