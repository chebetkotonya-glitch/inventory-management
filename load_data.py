from database import connect_db, create_tables

def load_dummy_data():
    """Fill the database with sample data for testing."""

    # Make sure tables exist first
    create_tables()

    connection = connect_db()

    # ==================================================
    #                  USERS
    # ==================================================
    # admin is already created by create_tables()
    # so we just add the other 3 roles

    users = [
        ('James Omondi', 'james', 'james123', 'stock_manager'),
        ('Faith Wanjiku', 'faith', 'faith123', 'sales_staff'),
        ('Peter Kamau', 'peter', 'peter123', 'sales_staff'),
        ('Mary Achieng', 'mary', 'mary123', 'management'),
    ]

    for full_name, username, password, role in users:
        # Only add if username does not already exist
        existing = connection.execute(
            'SELECT id FROM users WHERE username = ?', (username,)
        ).fetchone()

        if not existing:
            connection.execute(
                'INSERT INTO users (full_name, username, password, role) VALUES (?, ?, ?, ?)',
                (full_name, username, password, role)
            )

    print("Users added!")


    # ==================================================
    #                CATEGORIES
    # ==================================================

    categories = [
        ('Beverages', 'Drinks like water, juice, soda'),
        ('Baking & Cooking', 'Sugar, flour, cooking oil, salt'),
        ('Snacks', 'Biscuits, crisps, sweets'),
        ('Dairy', 'Milk, yoghurt, butter'),
        ('Cleaning', 'Soap, detergent, bleach'),
        ('Personal Care', 'Toothpaste, lotion, tissue'),
        ('Cereals & Grains', 'Rice, maize flour, wheat flour'),
    ]

    for name, description in categories:
        existing = connection.execute(
            'SELECT id FROM categories WHERE name = ?', (name,)
        ).fetchone()

        if not existing:
            connection.execute(
                'INSERT INTO categories (name, description) VALUES (?, ?)',
                (name, description)
            )

    print("Categories added!")


    # ==================================================
    #                 PRODUCTS
    # ==================================================
    # We need category IDs, so let's fetch them

    def get_category_id(name):
        row = connection.execute(
            'SELECT id FROM categories WHERE name = ?', (name,)
        ).fetchone()
        return row['id'] if row else None

    products = [
        # (name, category, quantity, price, reorder_level)

        # Beverages
        ('Coca Cola 500ml', 'Beverages', 48, 50.00, 10),
        ('Fanta Orange 500ml', 'Beverages', 36, 50.00, 10),
        ('Mineral Water 1L', 'Beverages', 60, 30.00, 15),
        ('Delmonte Juice 1L', 'Beverages', 20, 150.00, 5),
        ('Tusker Cider 500ml', 'Beverages', 24, 200.00, 5),

        # Baking & Cooking
        ('Mumias Sugar 1kg', 'Baking & Cooking', 30, 180.00, 10),
        ('Mumias Sugar 2kg', 'Baking & Cooking', 15, 340.00, 5),
        ('Golden Fry Cooking Oil 1L', 'Baking & Cooking', 25, 320.00, 8),
        ('Ajab Wheat Flour 2kg', 'Baking & Cooking', 20, 190.00, 5),
        ('Kensalt 1kg', 'Baking & Cooking', 40, 35.00, 10),

        # Snacks
        ('Digestive Biscuits', 'Snacks', 50, 45.00, 10),
        ('Tropical Heat Crisps', 'Snacks', 35, 30.00, 10),
        ('Big G Bubblegum', 'Snacks', 100, 5.00, 20),
        ('Cadbury Chocolate Bar', 'Snacks', 18, 120.00, 5),

        # Dairy
        ('Brookside Milk 500ml', 'Dairy', 40, 60.00, 10),
        ('Brookside Milk 1L', 'Dairy', 25, 110.00, 8),
        ('Delamere Yoghurt 250ml', 'Dairy', 15, 80.00, 5),
        ('Blue Band Butter 250g', 'Dairy', 12, 150.00, 5),

        # Cleaning
        ('Omo Detergent 1kg', 'Cleaning', 20, 250.00, 5),
        ('Geisha Soap Bar', 'Cleaning', 60, 45.00, 15),
        ('Jik Bleach 750ml', 'Cleaning', 18, 180.00, 5),
        ('Harpic Toilet Cleaner', 'Cleaning', 10, 220.00, 5),

        # Personal Care
        ('Colgate Toothpaste 100ml', 'Personal Care', 30, 150.00, 8),
        ('Vaseline Lotion 200ml', 'Personal Care', 22, 280.00, 5),
        ('Nice & Lovely Tissue 10pk', 'Personal Care', 8, 120.00, 10),
        ('Dettol Hand Wash 250ml', 'Personal Care', 14, 350.00, 5),

        # Cereals & Grains
        ('Unga Maize Flour 2kg', 'Cereals & Grains', 35, 180.00, 10),
        ('Daawat Rice 1kg', 'Cereals & Grains', 20, 200.00, 5),
        ('Spaghetti 400g', 'Cereals & Grains', 45, 60.00, 10),
        ('Weetabix 210g', 'Cereals & Grains', 3, 250.00, 5),
    ]

    for name, category_name, quantity, price, reorder_level in products:
        existing = connection.execute(
            'SELECT id FROM products WHERE name = ?', (name,)
        ).fetchone()

        if not existing:
            category_id = get_category_id(category_name)
            connection.execute(
                'INSERT INTO products (name, category_id, quantity, price, reorder_level) VALUES (?, ?, ?, ?, ?)',
                (name, category_id, quantity, price, reorder_level)
            )

    print("Products added!")


    # ==================================================
    #                   SALES
    # ==================================================
    # We need product IDs and user IDs

    def get_product_id(name):
        row = connection.execute(
            'SELECT id FROM products WHERE name = ?', (name,)
        ).fetchone()
        return row['id'] if row else None

    def get_user_id(username):
        row = connection.execute(
            'SELECT id FROM users WHERE username = ?', (username,)
        ).fetchone()
        return row['id'] if row else None

    # Check if we already loaded sales before
    existing_sales = connection.execute('SELECT COUNT(*) FROM sales').fetchone()[0]

    if existing_sales == 0:
        sales = [
            # (product_name, quantity_sold, sold_by_username)
            ('Coca Cola 500ml', 5, 'faith'),
            ('Coca Cola 500ml', 3, 'peter'),
            ('Fanta Orange 500ml', 4, 'faith'),
            ('Mineral Water 1L', 10, 'peter'),
            ('Mumias Sugar 1kg', 3, 'faith'),
            ('Mumias Sugar 2kg', 2, 'faith'),
            ('Golden Fry Cooking Oil 1L', 4, 'peter'),
            ('Digestive Biscuits', 6, 'faith'),
            ('Tropical Heat Crisps', 8, 'peter'),
            ('Brookside Milk 500ml', 7, 'faith'),
            ('Brookside Milk 1L', 3, 'peter'),
            ('Geisha Soap Bar', 10, 'faith'),
            ('Omo Detergent 1kg', 2, 'peter'),
            ('Colgate Toothpaste 100ml', 4, 'faith'),
            ('Unga Maize Flour 2kg', 6, 'peter'),
            ('Daawat Rice 1kg', 3, 'faith'),
            ('Spaghetti 400g', 5, 'peter'),
            ('Big G Bubblegum', 20, 'faith'),
            ('Delmonte Juice 1L', 2, 'peter'),
            ('Kensalt 1kg', 5, 'faith'),
        ]

        for product_name, quantity_sold, sold_by_username in sales:
            product_id = get_product_id(product_name)
            user_id = get_user_id(sold_by_username)

            if product_id and user_id:
                # Get the product price
                product = connection.execute(
                    'SELECT price, quantity FROM products WHERE id = ?', (product_id,)
                ).fetchone()

                total = product['price'] * quantity_sold

                # Save the sale
                connection.execute(
                    'INSERT INTO sales (product_id, quantity_sold, sale_price, total, sold_by) VALUES (?, ?, ?, ?, ?)',
                    (product_id, quantity_sold, product['price'], total, user_id)
                )

                # Reduce the stock
                new_quantity = product['quantity'] - quantity_sold
                connection.execute(
                    'UPDATE products SET quantity = ? WHERE id = ?',
                    (new_quantity, product_id)
                )

        print("Sales added!")
    else:
        print("Sales already exist, skipping.")


    # ==================================================
    #                   ALERTS
    # ==================================================
    # Create alerts for products that are now low on stock

    existing_alerts = connection.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]

    if existing_alerts == 0:
        low_items = connection.execute(
            'SELECT * FROM products WHERE quantity <= reorder_level'
        ).fetchall()

        for item in low_items:
            message = f"Low stock: '{item['name']}' only has {item['quantity']} items left!"
            connection.execute(
                'INSERT INTO alerts (product_id, message) VALUES (?, ?)',
                (item['id'], message)
            )

        print(f"Alerts added for {len(low_items)} low stock items!")
    else:
        print("Alerts already exist, skipping.")


    # Save everything
    connection.commit()
    connection.close()
    print("")
    print("All dummy data loaded successfully!")
    print("You can now run: python app.py")


# Run this file to load the data
if __name__ == '__main__':
    load_dummy_data()