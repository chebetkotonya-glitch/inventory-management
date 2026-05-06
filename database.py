import sqlite3
import os

# Find the folder where this file is saved
# os.path makes sure the path works on Windows
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, 'meki_inventory.db')


def connect_db():
    """Open a connection to the database."""
    connection = sqlite3.connect(DATABASE_PATH)

    # This lets us use column names instead of numbers
    # So we can write row['name'] instead of row[1]
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    """Create all the tables the system needs."""
    connection = connect_db()

    # ---- Users table ----
    # Stores everyone who can log in
    # role can be: admin, stock_manager, sales_staff, management
    connection.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'sales_staff',
            phone TEXT,
            date_created TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Add phone column if it doesn't exist (for existing databases)
    try:
        connection.execute('ALTER TABLE users ADD COLUMN phone TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists

    # ---- Categories table ----
    # Groups products together (e.g. "Beverages", "Snacks")
    connection.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        )
    ''')

    # ---- Products table ----
    # Stores every item in the shop
    connection.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category_id INTEGER,
            quantity INTEGER NOT NULL DEFAULT 0,
            price REAL NOT NULL DEFAULT 0,
            reorder_level INTEGER NOT NULL DEFAULT 10,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    ''')

    # ---- Sales table ----
    # Records every sale transaction
    connection.execute('''
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            quantity_sold INTEGER NOT NULL,
            sale_price REAL NOT NULL,
            total REAL NOT NULL,
            sold_by INTEGER,
            sale_date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (sold_by) REFERENCES users(id)
        )
    ''')

    # ---- Alerts table ----
    # Stores low stock warnings
    connection.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            date_created TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    ''')

    # Create a default admin account so you can log in the first time
    # Check if admin already exists so we don't create duplicates
    existing_admin = connection.execute(
        "SELECT id FROM users WHERE username = 'admin'"
    ).fetchone()

    if not existing_admin:
        connection.execute('''
            INSERT INTO users (full_name, username, password, role)
            VALUES ('System Admin', 'admin', 'admin123', 'admin')
        ''')
        print("Default admin created: username=admin, password=admin123")

    connection.commit()
    connection.close()
    print("Database tables created successfully!")


# Run this file directly to create the database
if __name__ == '__main__':
    create_tables()