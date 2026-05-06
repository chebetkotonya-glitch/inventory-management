from flask import Flask, render_template, request, redirect, url_for, flash, session
from database import connect_db, create_tables
import africastalking
import os


app = Flask(__name__)
app.secret_key = 'meki-secret-key'

# Africa's Talking configuration
AT_USERNAME = 'sandbox'
AT_API_KEY = 'atsk_b35dc9c38b807673fb302ff9f54399aa05b496898d3d87ba68f1c1a196974ccae90af995'
africastalking.initialize(AT_USERNAME, AT_API_KEY)
sms = africastalking.SMS

def send_sms_alert(message, recipients):
    """Send SMS alert to specified phone numbers."""
    def format_phone_number(phone):
        if phone.startswith("0"):
            return "+254" + phone[1:]
        elif phone.startswith("7"):
            return "+254" + phone
        elif phone.startswith("254"):
            return "+" + phone
        return phone

    if isinstance(recipients, str):
        recipients = [recipients]

    recipients = [format_phone_number(phone.strip()) for phone in recipients]

    try:
        response = sms.send(message, recipients)
        print(f"SMS sent successfully: {response}")
        return True
    except Exception as e:
        print(f"Failed to send SMS: {e}")
        return False

# ==========================================================
#                   LOGIN AND LOGOUT
# ==========================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        connection = connect_db()
        user = connection.execute(
            'SELECT * FROM users WHERE username = ? AND password = ?',
            (username, password)
        ).fetchone()
        connection.close()

        if user:
            # Save user info in the session (keeps them logged in)
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            flash(f"Welcome back, {user['full_name']}!", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Wrong username or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))


# ==========================================================
#                   DASHBOARD (Home Page)
# ==========================================================

@app.route('/')
def dashboard():
    # If not logged in, send to login page
    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = connect_db()

    total_products = connection.execute(
        'SELECT COUNT(*) FROM products'
    ).fetchone()[0]

    low_stock = connection.execute(
        'SELECT COUNT(*) FROM products WHERE quantity <= reorder_level'
    ).fetchone()[0]

    todays_sales = connection.execute(
        "SELECT COALESCE(SUM(total), 0) FROM sales WHERE DATE(sale_date) = DATE('now')"
    ).fetchone()[0]

    unread_alerts = connection.execute(
        'SELECT COUNT(*) FROM alerts WHERE is_read = 0'
    ).fetchone()[0]

    low_stock_products = connection.execute(
        '''
        SELECT products.id, products.name, products.quantity, products.reorder_level,
               categories.name AS category_name
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        WHERE products.quantity <= products.reorder_level
        ORDER BY products.quantity ASC
        LIMIT 8
        '''
    ).fetchall()

    recent_alerts = connection.execute(
        '''
        SELECT alerts.id, alerts.message, alerts.is_read, alerts.date_created,
               products.name AS product_name
        FROM alerts
        LEFT JOIN products ON alerts.product_id = products.id
        ORDER BY alerts.date_created DESC
        LIMIT 8
        '''
    ).fetchall()

    # Inventory overview
    inventory_summary = connection.execute('''
        SELECT
            COUNT(*) AS total_products,
            COALESCE(SUM(quantity), 0) AS total_stock,
            COALESCE(SUM(quantity * price), 0) AS stock_value,
            SUM(CASE WHEN quantity <= reorder_level THEN 1 ELSE 0 END) AS low_stock_count,
            SUM(CASE WHEN quantity = 0 THEN 1 ELSE 0 END) AS out_of_stock
        FROM products
    ''').fetchone()

    # Sales overview
    sales_summary = connection.execute('''
        SELECT
            COUNT(*) AS total_sales,
            COALESCE(SUM(total), 0) AS total_revenue,
            COALESCE(SUM(quantity_sold), 0) AS items_sold
        FROM sales
    ''').fetchone()

    # Top 5 selling products
    top_products = connection.execute('''
        SELECT products.name,
               SUM(sales.quantity_sold) AS total_sold,
               SUM(sales.total) AS revenue
        FROM sales
        JOIN products ON sales.product_id = products.id
        GROUP BY sales.product_id
        ORDER BY total_sold DESC
        LIMIT 5
    ''').fetchall()

    connection.close()

    return render_template(
        'dashboard.html',
        total_products=total_products,
        low_stock=low_stock,
        todays_sales=todays_sales,
        unread_alerts=unread_alerts,
        low_stock_products=low_stock_products,
        recent_alerts=recent_alerts,
        inventory_summary=inventory_summary,
        sales_summary=sales_summary,
        top_products=top_products
    )


# ==========================================================
#              USER MANAGEMENT (Admin only)
# ==========================================================

# Show all users
@app.route('/users')
def users():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'admin':
        flash('Only admins can manage users.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()
    all_users = connection.execute('SELECT * FROM users ORDER BY full_name').fetchall()
    connection.close()
    return render_template('users.html', users=all_users)


# Add a new user
@app.route('/users/add', methods=['POST'])
def add_user():
    if session.get('role') != 'admin':
        flash('Only admins can add users.', 'danger')
        return redirect(url_for('dashboard'))

    full_name = request.form['full_name']
    username = request.form['username']
    password = request.form['password']
    role = request.form['role']
    phone = request.form['phone']

    connection = connect_db()

    # Check if username already exists
    existing = connection.execute(
        'SELECT id FROM users WHERE username = ?', (username,)
    ).fetchone()

    if existing:
        flash('That username is already taken.', 'danger')
    else:
        connection.execute(
            'INSERT INTO users (full_name, username, password, role, phone) VALUES (?, ?, ?, ?, ?)',
            (full_name, username, password, role,phone)
        )
        connection.commit()
        flash(f'User "{full_name}" added!', 'success')

    connection.close()
    return redirect(url_for('users'))


# Delete a user
@app.route('/users/delete/<int:user_id>')
def delete_user(user_id):
    if session.get('role') != 'admin':
        flash('Only admins can delete users.', 'danger')
        return redirect(url_for('dashboard'))

    # Don't let admin delete themselves
    if user_id == session['user_id']:
        flash("You can't delete your own account!", 'danger')
        return redirect(url_for('users'))

    connection = connect_db()
    connection.execute('DELETE FROM users WHERE id = ?', (user_id,))
    connection.commit()
    connection.close()

    flash('User deleted.', 'success')
    return redirect(url_for('users'))


# Edit a user
@app.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
def edit_user(user_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session.get('role') != 'admin':
        flash('Only admins can edit users.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()
    user = connection.execute(
        'SELECT * FROM users WHERE id = ?', (user_id,)
    ).fetchone()

    if not user:
        connection.close()
        flash('User not found.', 'danger')
        return redirect(url_for('users'))

    if request.method == 'POST':
        full_name = request.form['full_name']
        username = request.form['username']
        role = request.form['role']
        phone = request.form['phone']
        password = request.form.get('password', '').strip()

        duplicate = connection.execute(
            'SELECT id FROM users WHERE username = ? AND id != ?', (username, user_id)
        ).fetchone()

        if duplicate:
            flash('That username is already taken.', 'danger')
            connection.close()
            return redirect(url_for('edit_user', user_id=user_id))

        if password:
            connection.execute(
                'UPDATE users SET full_name = ?, username = ?, password = ?, role = ?, phone = ? WHERE id = ?',
                (full_name, username, password, role, phone, user_id)
            )
        else:
            connection.execute(
                'UPDATE users SET full_name = ?, username = ?, role = ?, phone = ? WHERE id = ?',
                (full_name, username, role, phone, user_id)
            )

        connection.commit()
        connection.close()
        flash('User updated successfully.', 'success')
        return redirect(url_for('users'))

    connection.close()
    return render_template('edit_user.html', user=user)


# ==========================================================
#                   INVENTORY MODULE
#          (Admin and Stock Manager can use this)
# ==========================================================

# Show all products
@app.route('/inventory')
def inventory():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] not in ['admin', 'stock_manager']:
        flash('You do not have access to inventory.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()

    products = connection.execute('''
        SELECT products.*, categories.name AS category_name,
               COALESCE(SUM(sales.quantity_sold), 0) AS total_sold,
               COALESCE(SUM(sales.total), 0) AS total_revenue
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        LEFT JOIN sales ON products.id = sales.product_id
        GROUP BY products.id
        ORDER BY products.name
    ''').fetchall()

    categories = connection.execute(
        'SELECT * FROM categories ORDER BY name'
    ).fetchall()

    # Get inventory summary for the widget
    inventory_summary = connection.execute('''
        SELECT
            COUNT(*) AS total_products,
            COALESCE(SUM(quantity), 0) AS total_stock,
            SUM(CASE WHEN quantity <= reorder_level THEN 1 ELSE 0 END) AS low_stock_count
        FROM products
    ''').fetchone()

    connection.close()
    return render_template('inventory.html', products=products, categories=categories, inventory_summary=inventory_summary)


# Add a new product
@app.route('/inventory/add', methods=['POST'])
def add_product():
    if session.get('role') not in ['admin', 'stock_manager']:
        flash('You do not have access.', 'danger')
        return redirect(url_for('dashboard'))

    name = request.form['name']
    category_id = request.form['category_id']
    quantity = int(request.form['quantity'])
    price = float(request.form['price'])
    reorder_level = int(request.form['reorder_level'])

    connection = connect_db()
    connection.execute(
        'INSERT INTO products (name, category_id, quantity, price, reorder_level) VALUES (?, ?, ?, ?, ?)',
        (name, category_id, quantity, price, reorder_level)
    )
    connection.commit()
    connection.close()

    flash('Product added!', 'success')
    return redirect(url_for('inventory'))


# Edit a product
@app.route('/inventory/edit/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    if session.get('role') not in ['admin', 'stock_manager']:
        flash('You do not have access.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()

    if request.method == 'POST':
        name = request.form['name']
        category_id = request.form['category_id']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])
        reorder_level = int(request.form['reorder_level'])

        connection.execute('''
            UPDATE products
            SET name=?, category_id=?, quantity=?, price=?, reorder_level=?
            WHERE id=?
        ''', (name, category_id, quantity, price, reorder_level, product_id))
        connection.commit()
        connection.close()

        flash('Product updated!', 'success')
        return redirect(url_for('inventory'))

    # If GET request, show the edit form
    product = connection.execute(
        'SELECT * FROM products WHERE id = ?', (product_id,)
    ).fetchone()
    categories = connection.execute('SELECT * FROM categories ORDER BY name').fetchall()
    connection.close()

    return render_template('edit_product.html', product=product, categories=categories)


# Delete a product
@app.route('/inventory/delete/<int:product_id>')
def delete_product(product_id):
    if session.get('role') not in ['admin', 'stock_manager']:
        flash('You do not have access.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()
    connection.execute('DELETE FROM products WHERE id = ?', (product_id,))
    connection.commit()
    connection.close()

    flash('Product deleted.', 'success')
    return redirect(url_for('inventory'))


# Add a category
@app.route('/category/add', methods=['POST'])
def add_category():
    if session.get('role') not in ['admin', 'stock_manager']:
        flash('You do not have access.', 'danger')
        return redirect(url_for('dashboard'))

    name = request.form['name']
    description = request.form.get('description', '')

    connection = connect_db()
    connection.execute(
        'INSERT INTO categories (name, description) VALUES (?, ?)',
        (name, description)
    )
    connection.commit()
    connection.close()

    flash('Category added!', 'success')
    return redirect(url_for('inventory'))


# ==========================================================
#                      SALES MODULE
#          (Admin and Sales Staff can use this)
# ==========================================================

# Show all sales
@app.route('/sales')
def sales():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] not in ['admin', 'sales_staff', 'stock_manager']:
        flash('You do not have access to sales.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()

    all_sales = connection.execute('''
        SELECT sales.*, products.name AS product_name, users.full_name AS sold_by_name
        FROM sales
        JOIN products ON sales.product_id = products.id
        LEFT JOIN users ON sales.sold_by = users.id
        ORDER BY sales.sale_date DESC
    ''').fetchall()

    products = connection.execute(
        'SELECT * FROM products WHERE quantity > 0 ORDER BY name'
    ).fetchall()

    connection.close()
    return render_template('sales.html', sales=all_sales, products=products)


# Record a new sale
@app.route('/sales/record', methods=['POST'])
def record_sale():
    if session.get('role') not in ['admin', 'sales_staff', 'stock_manager']:
        flash('You do not have access.', 'danger')
        return redirect(url_for('dashboard'))

    product_id = int(request.form['product_id'])
    quantity_sold = int(request.form['quantity_sold'])

    connection = connect_db()

    # Get the product
    product = connection.execute(
        'SELECT * FROM products WHERE id = ?', (product_id,)
    ).fetchone()

    # Check there is enough stock
    if product['quantity'] < quantity_sold:
        flash(f"Not enough stock! Only {product['quantity']} left.", 'danger')
        connection.close()
        return redirect(url_for('sales'))

    # Work out the total
    total = product['price'] * quantity_sold

    # Save the sale (also save who made the sale)
    connection.execute(
        'INSERT INTO sales (product_id, quantity_sold, sale_price, total, sold_by) VALUES (?, ?, ?, ?, ?)',
        (product_id, quantity_sold, product['price'], total, session['user_id'])
    )

    # Reduce the stock
    new_quantity = product['quantity'] - quantity_sold
    connection.execute(
        'UPDATE products SET quantity = ? WHERE id = ?',
        (new_quantity, product_id)
    )

    # If stock is now low, create an alert
    if new_quantity <= product['reorder_level']:
        message = f"Low stock: '{product['name']}' only has {new_quantity} items left!"
        connection.execute(
            'INSERT INTO alerts (product_id, message) VALUES (?, ?)',
            (product_id, message)
        )

        # Send SMS to all admins and stock managers with phone numbers
        recipients_query = connection.execute(
            "SELECT phone FROM users WHERE role IN ('admin', 'stock_manager') AND phone IS NOT NULL AND phone != ''"
        ).fetchall()
        recipients = [user['phone'] for user in recipients_query]
        if recipients:
            sms_message = f"Meki Inventory Alert: {message}"
            send_sms_alert(sms_message, recipients)

    connection.commit()

    connection.commit()
    connection.close()

    flash(f"Sale recorded! Total: KES {total:.2f}", 'success')
    return redirect(url_for('sales'))


# ==========================================================
#                      ALERTS MODULE
#       (Admin, Stock Manager can see
# ==========================================================

# Show all alerts
@app.route('/alerts')
def alerts():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] not in ['admin', 'stock_manager']:
        flash('You do not have access to alerts.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()

    all_alerts = connection.execute('''
        SELECT alerts.*, products.name AS product_name, products.quantity
        FROM alerts
        JOIN products ON alerts.product_id = products.id
        ORDER BY alerts.date_created DESC
    ''').fetchall()

    connection.close()
    return render_template('alerts.html', alerts=all_alerts)


# Mark one alert as read
@app.route('/alerts/read/<int:alert_id>')
def mark_alert_read(alert_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = connect_db()
    connection.execute('UPDATE alerts SET is_read = 1 WHERE id = ?', (alert_id,))
    connection.commit()
    connection.close()
    return redirect(url_for('alerts'))


# Mark all alerts as read
@app.route('/alerts/read-all')
def mark_all_alerts_read():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = connect_db()
    connection.execute('UPDATE alerts SET is_read = 1')
    connection.commit()
    connection.close()
    flash('All alerts marked as read.', 'success')
    return redirect(url_for('alerts'))


# Scan stock and create alerts for low items
@app.route('/alerts/scan')
def scan_stock():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = connect_db()

    low_items = connection.execute(
        'SELECT * FROM products WHERE quantity <= reorder_level'
    ).fetchall()

    new_alerts = 0
    for item in low_items:
        # Only create alert if there is no unread one for this product
        existing = connection.execute(
            'SELECT id FROM alerts WHERE product_id = ? AND is_read = 0',
            (item['id'],)
        ).fetchone()

        if not existing:
            message = f"Low stock: '{item['name']}' only has {item['quantity']} items left!"
            connection.execute(
                'INSERT INTO alerts (product_id, message) VALUES (?, ?)',
                (item['id'], message)
            )
            new_alerts += 1

    connection.commit()
    connection.close()

    flash(f'Stock scan done. {new_alerts} new alerts created.', 'success')
    return redirect(url_for('alerts'))


# ==========================================================
#                    REPORTING MODULE
#          (Admin can see this)
# ==========================================================

@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'admin':
        flash('You do not have access to reports.', 'danger')
        return redirect(url_for('dashboard'))

    connection = connect_db()

    total_products = connection.execute(
        'SELECT COUNT(*) FROM products'
    ).fetchone()[0]

    low_stock = connection.execute(
        'SELECT COUNT(*) FROM products WHERE quantity <= reorder_level'
    ).fetchone()[0]

    todays_sales = connection.execute(
        "SELECT COALESCE(SUM(total), 0) FROM sales WHERE DATE(sale_date) = DATE('now')"
    ).fetchone()[0]

    unread_alerts = connection.execute(
        'SELECT COUNT(*) FROM alerts WHERE is_read = 0'
    ).fetchone()[0]

    low_stock_products = connection.execute(
        '''
        SELECT products.id, products.name, products.quantity, products.reorder_level,
               categories.name AS category_name
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        WHERE products.quantity <= products.reorder_level
        ORDER BY products.quantity ASC
        LIMIT 8
        '''
    ).fetchall()

    # All products sorted by stock (lowest first)
    all_products = connection.execute('''
        SELECT products.*, categories.name AS category_name
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        ORDER BY products.quantity ASC
    ''').fetchall()

    connection.close()

    return render_template(
        'reports.html',
        total_products=total_products,
        low_stock=low_stock,
        todays_sales=todays_sales,
        unread_alerts=unread_alerts,
        low_stock_products=low_stock_products,
        all_products=all_products
    )


# ==========================================================
#                    START THE APP
# ==========================================================

if __name__ == '__main__':
    create_tables()
    app.run(debug=True)