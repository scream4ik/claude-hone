import sqlite3
import unittest

from shop.migrate import migrate


class MigrateTest(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)

    def test_stores_an_order_without_a_code(self):
        migrate(self.connection)
        self.connection.execute("INSERT INTO orders (total_cents) VALUES (1000)")
        self.assertEqual(
            self.connection.execute("SELECT id, total_cents, code FROM orders").fetchall(), [(1, 1000, None)]
        )

    def test_a_second_run_keeps_the_orders(self):
        migrate(self.connection)
        self.connection.execute("INSERT INTO orders (total_cents, code) VALUES (1000, 'WELCOME')")
        migrate(self.connection)
        self.assertEqual(
            self.connection.execute("SELECT total_cents, code FROM orders").fetchall(), [(1000, "WELCOME")]
        )


if __name__ == "__main__":
    unittest.main()
