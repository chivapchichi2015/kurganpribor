import sqlite3
import logging
from config import Config

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_file):
        self.db_file = db_file
        logger.info(f"Initializing Database. Path: {db_file}")
        try:
            self.conn = sqlite3.connect(self.db_file)
            self.conn.row_factory = sqlite3.Row
            self.create_tables()
            self.init_reference_data()
            logger.info("SQLite database initialized")
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            raise

    def close(self):
        if hasattr(self, 'conn') and self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    def create_tables(self):
        sql = """
        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            min_salary REAL DEFAULT 0,
            max_salary REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS bonus_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            min_value REAL DEFAULT 0,
            max_value REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            position_id INTEGER REFERENCES positions(id),
            telegram_id INTEGER UNIQUE,
            is_admin BOOLEAN DEFAULT 0,
            salary REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER,
            amount REAL NOT NULL,
            date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );

        CREATE TABLE IF NOT EXISTS bonuses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER,
            bonus_type_id INTEGER REFERENCES bonus_types(id),
            value REAL,
            date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );

        CREATE INDEX IF NOT EXISTS idx_sales_employee_id ON sales(employee_id);
        CREATE INDEX IF NOT EXISTS idx_bonuses_employee_id ON bonuses(employee_id);
        CREATE INDEX IF NOT EXISTS idx_employees_telegram_id ON employees(telegram_id);
        """
        try:
            cursor = self.conn.cursor()
            cursor.executescript(sql)
            self.conn.commit()
            logger.info("Database tables created/verified")
        except Exception as e:
            logger.error(f"Error creating tables: {e}")
            raise

    def init_reference_data(self):
        try:
            cursor = self.conn.cursor()

            positions = [
                ("Sales Manager", 30000, 60000),
                ("Senior Manager", 50000, 90000),
                ("Department Head", 80000, 150000),
                ("Sales Director", 120000, 250000)
            ]

            for name, min_sal, max_sal in positions:
                cursor.execute(
                    "INSERT OR IGNORE INTO positions (name, min_salary, max_salary) VALUES (?, ?, ?)",
                    (name, min_sal, max_sal)
                )

            bonus_types = [
                ("Plan completion bonus", "Monthly bonus for achieving KPI"),
                ("Quarterly bonus", "Quarterly performance bonus"),
                ("New client bonus", "Reward for acquiring a new client"),
                ("Annual bonus", "Year-end bonus"),
                ("Special bonus", "Outstanding achievements")
            ]

            for name, desc in bonus_types:
                cursor.execute(
                    "INSERT OR IGNORE INTO bonus_types (name, description) VALUES (?, ?)",
                    (name, desc)
                )

            self.conn.commit()
            logger.info("Reference data initialized")
        except sqlite3.Error as e:
            logger.error(f"Error initializing reference data: {e}")

    def register_employee(self, telegram_id: int, full_name: str, position_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "INSERT INTO employees (telegram_id, full_name, position_id) VALUES (?, ?, ?)",
                (telegram_id, full_name, position_id)
            )
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.Error as e:
            logger.error(f"Error registering employee: {e}")
            return None

    def add_sale(self, telegram_id: int, amount: float):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id FROM employees WHERE telegram_id = ?", (telegram_id,))
            employee = cursor.fetchone()

            if not employee:
                return False, "Employee not found"

            employee_id = employee['id']

            cursor.execute(
                "INSERT INTO sales (employee_id, amount) VALUES (?, ?)",
                (employee_id, amount)
            )
            self.conn.commit()
            return True, "Sale added successfully"
        except sqlite3.Error as e:
            logger.error(f"Error adding sale: {e}")
            return False, "Error adding sale"

    def get_stats(self, telegram_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT e.full_name, e.position_id, 
                       SUM(s.amount) as total_sales,
                       COUNT(s.id) as sales_count
                FROM employees e
                LEFT JOIN sales s ON e.id = s.employee_id
                WHERE e.telegram_id = ?
                GROUP BY e.id
            """, (telegram_id,))
            return cursor.fetchone()
        except sqlite3.Error as e:
            logger.error(f"Error getting stats: {e}")
            return None

    def add_bonus(self, employee_id: int, bonus_type_id: int, value: float):
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "INSERT INTO bonuses (employee_id, bonus_type_id, value) VALUES (?, ?, ?)",
                (employee_id, bonus_type_id, value)
            )
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            logger.error(f"Error adding bonus: {e}")
            return False

    def get_bonuses(self, telegram_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT bt.name AS type, b.value, b.date 
                FROM bonuses b
                JOIN bonus_types bt ON bt.id = b.bonus_type_id
                JOIN employees e ON e.id = b.employee_id
                WHERE e.telegram_id = ?
                ORDER BY b.date DESC
            """, (telegram_id,))
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error getting bonuses: {e}")
            return []

    def get_leaderboard(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT e.full_name, e.position_id, COALESCE(SUM(s.amount), 0) as total_sales
                FROM employees e
                LEFT JOIN sales s ON e.id = s.employee_id
                GROUP BY e.id
                ORDER BY total_sales DESC
                LIMIT 10
            """)
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error getting leaderboard: {e}")
            return []

    def get_sales_report(self, period: str = 'month'):
        try:
            cursor = self.conn.cursor()
            if period == 'day':
                cursor.execute("""
                    SELECT strftime('%Y-%m-%d', date) as period, SUM(amount) as total
                    FROM sales
                    WHERE date >= date('now', '-1 day')
                    GROUP BY period
                """)
            elif period == 'week':
                cursor.execute("""
                    SELECT SUM(amount) as total
                    FROM sales
                    WHERE date >= date('now', '-7 day')
                """)
                result = cursor.fetchone()
                if result and result['total']:
                    return [{'period': 'last 7 days', 'total': result['total']}]
                return []
            else:
                cursor.execute("""
                    SELECT strftime('%Y-%m', date) as period, SUM(amount) as total
                    FROM sales
                    GROUP BY period
                    ORDER BY period DESC
                    LIMIT 6
                """)
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error generating sales report: {e}")
            return []

    def set_admin(self, employee_id: int, is_admin: bool = True):
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "UPDATE employees SET is_admin = ? WHERE id = ?",
                (1 if is_admin else 0, employee_id)
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"Error setting admin status: {e}")
            return False

    def get_employee(self, employee_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM employees WHERE id = ?", (employee_id,))
            return cursor.fetchone()
        except sqlite3.Error as e:
            logger.error(f"Error getting employee: {e}")
            return None

    def get_employee_by_telegram_id(self, telegram_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM employees WHERE telegram_id = ?", (telegram_id,))
            return cursor.fetchone()
        except sqlite3.Error as e:
            logger.error(f"Error getting employee: {e}")
            return None

    def get_all_employees(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, full_name, position_id, is_admin FROM employees")
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error getting employees: {e}")
            return []

    def get_positions(self) -> list:
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, name FROM positions")
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error getting positions: {e}")
            return []

    def get_bonus_types(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, name, description FROM bonus_types")
            return cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(f"Error getting bonus types: {e}")
            return []

    def get_position_id(self, position_name: str):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id FROM positions WHERE name = ?", (position_name,))
            result = cursor.fetchone()
            return result['id'] if result else None
        except sqlite3.Error as e:
            logger.error(f"Error getting position ID: {e}")
            return None

    def get_bonus_type_id(self, bonus_name: str):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id FROM bonus_types WHERE name = ?", (bonus_name,))
            result = cursor.fetchone()
            return result['id'] if result else None
        except sqlite3.Error as e:
            logger.error(f"Error getting bonus type ID: {e}")
            return None