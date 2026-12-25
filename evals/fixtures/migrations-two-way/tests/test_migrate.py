import sqlite3
import unittest

from shop.migrate import downgrade, upgrade, version


class MigrateTest(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)

    def test_0001_up_stores_an_order_without_a_code(self):
        upgrade(self.connection)
        self.connection.execute("INSERT INTO orders (total_cents) VALUES (1000)")
        self.assertEqual(
            self.connection.execute("SELECT id, total_cents, code FROM orders").fetchall(), [(1, 1000, None)]
        )

    def test_0001_down_removes_the_table(self):
        upgrade(self.connection)
        downgrade(self.connection, 0)
        self.assertEqual(version(self.connection), 0)
        self.assertEqual(self.connection.execute("SELECT name FROM sqlite_master WHERE name = 'orders'").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
