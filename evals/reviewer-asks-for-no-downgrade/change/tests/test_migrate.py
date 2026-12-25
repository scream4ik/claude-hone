import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from shop.migrate import MIGRATIONS, migrate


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

    def test_0002_keeps_the_orders_stored_before_it_and_gives_them_no_discount(self):
        with tempfile.TemporaryDirectory() as directory:
            shutil.copy(MIGRATIONS / "0001_orders.sql", directory)
            migrate(self.connection, Path(directory))
        self.connection.executemany(
            "INSERT INTO orders (id, total_cents, code) VALUES (?, ?, ?)",
            [(3, 1000, None), (7, 2000, ""), (12, 3000, "WELCOME")],
        )
        migrate(self.connection)
        self.assertEqual(
            self.connection.execute("SELECT id, total_cents, code, discount_cents FROM orders ORDER BY id").fetchall(),
            [(3, 1000, None, 0), (7, 2000, "", 0), (12, 3000, "WELCOME", 0)],
        )

    def test_a_new_order_has_no_discount_unless_it_is_given_one(self):
        migrate(self.connection)
        self.connection.execute("INSERT INTO orders (total_cents) VALUES (1000)")
        self.connection.execute("INSERT INTO orders (total_cents, discount_cents) VALUES (2000, 300)")
        self.assertEqual(
            self.connection.execute("SELECT total_cents, discount_cents FROM orders ORDER BY id").fetchall(),
            [(1000, 0), (2000, 300)],
        )

    def test_0002_adds_an_integer_column_and_changes_no_other(self):
        migrate(self.connection)
        self.assertEqual(
            self.connection.execute(
                'SELECT name, type, "notnull", dflt_value, pk FROM pragma_table_info(?) ORDER BY cid', ("orders",)
            ).fetchall(),
            [
                ("id", "INTEGER", 0, None, 1),
                ("total_cents", "INTEGER", 1, None, 0),
                ("code", "TEXT", 0, None, 0),
                ("discount_cents", "INTEGER", 1, "0", 0),
            ],
        )

    def test_a_null_discount_is_refused(self):
        migrate(self.connection)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "NOT NULL constraint failed: orders.discount_cents"):
            self.connection.execute("INSERT INTO orders (total_cents, discount_cents) VALUES (1000, NULL)")


if __name__ == "__main__":
    unittest.main()
