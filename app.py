from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import sqlite3
from datetime import datetime, timedelta
import os
from typing import List, Dict, Any

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend-backend communication

# Database setup
DATABASE = 'finance.db'

def get_db_connection():
    """Create a database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # Return rows as dictionaries
    return conn

def init_db():
    """Initialize database with required tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            amount REAL NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create budgets table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT UNIQUE NOT NULL,
            amount REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Insert sample data if tables are empty
    cursor.execute("SELECT COUNT(*) FROM transactions")
    if cursor.fetchone()[0] == 0:
        sample_transactions = [
            ('income', 15000.00, 'Part-time Job', 'Other', '2024-01-15'),
            ('expense', 500.00, 'College Canteen', 'Food', '2024-01-16'),
            ('expense', 300.00, 'Bus Pass', 'Transport', '2024-01-16'),
            ('expense', 1200.00, 'Textbooks', 'Education', '2024-01-17'),
            ('income', 5000.00, 'Freelance Work', 'Other', '2024-01-18'),
            ('expense', 800.00, 'Movie Tickets', 'Entertainment', '2024-01-19'),
            ('expense', 399.00, 'Mobile Recharge', 'Bills', '2024-01-20'),
        ]
        cursor.executemany(
            "INSERT INTO transactions (type, amount, description, category, date) VALUES (?, ?, ?, ?, ?)",
            sample_transactions
        )
    
    cursor.execute("SELECT COUNT(*) FROM budgets")
    if cursor.fetchone()[0] == 0:
        sample_budgets = [
            ('Food', 4000.00),
            ('Transport', 2000.00),
            ('Shopping', 3000.00),
            ('Education', 5000.00),
            ('Entertainment', 2000.00),
            ('Bills', 3000.00),
            ('Health', 2000.00),
        ]
        cursor.executemany(
            "INSERT INTO budgets (category, amount) VALUES (?, ?)",
            sample_budgets
        )
    
    conn.commit()
    conn.close()

@app.route('/')
def index():
    """Serve the main HTML page"""
    return render_template('index.html')

# Transaction endpoints
@app.route('/api/transactions', methods=['GET', 'POST'])
def handle_transactions():
    """Handle GET (all transactions) and POST (create transaction) requests"""
    if request.method == 'GET':
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM transactions ORDER BY date DESC')
        transactions = cursor.fetchall()
        conn.close()
        return jsonify([dict(transaction) for transaction in transactions])
    
    elif request.method == 'POST':
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['type', 'amount', 'description', 'category', 'date']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Validate amount
        try:
            amount = float(data['amount'])
            if amount <= 0:
                return jsonify({'error': 'Amount must be positive'}), 400
        except ValueError:
            return jsonify({'error': 'Invalid amount format'}), 400
        
        # Validate type
        if data['type'] not in ['income', 'expense']:
            return jsonify({'error': 'Invalid transaction type'}), 400
        
        # Insert transaction
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO transactions (type, amount, description, category, date)
            VALUES (?, ?, ?, ?, ?)
        ''', (data['type'], amount, data['description'], data['category'], data['date']))
        conn.commit()
        transaction_id = cursor.lastrowid
        conn.close()
        
        return jsonify({'id': transaction_id, 'message': 'Transaction added successfully'}), 201

@app.route('/api/transactions/recent')
def get_recent_transactions():
    """Get recent transactions (last 10)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM transactions 
        ORDER BY date DESC 
        LIMIT 10
    ''')
    transactions = cursor.fetchall()
    conn.close()
    return jsonify([dict(transaction) for transaction in transactions])

@app.route('/api/transactions/<int:transaction_id>', methods=['DELETE'])
def delete_transaction(transaction_id):
    """Delete a transaction by ID"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM transactions WHERE id = ?', (transaction_id,))
    conn.commit()
    affected_rows = cursor.rowcount
    conn.close()
    
    if affected_rows == 0:
        return jsonify({'error': 'Transaction not found'}), 404
    
    return jsonify({'message': 'Transaction deleted successfully'})

# Dashboard endpoints
@app.route('/api/dashboard')
def get_dashboard_data():
    """Get dashboard statistics"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get current month and year
    now = datetime.now()
    current_month = now.month
    current_year = now.year
    
    # Total balance (all time)
    cursor.execute('''
        SELECT 
            SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END) -
            SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END) as total_balance
        FROM transactions
    ''')
    total_balance = cursor.fetchone()[0] or 0.0
    
    # Monthly income
    cursor.execute('''
        SELECT COALESCE(SUM(amount), 0) 
        FROM transactions 
        WHERE type = 'income' 
        AND strftime('%m', date) = ? 
        AND strftime('%Y', date) = ?
    ''', (f'{current_month:02d}', str(current_year)))
    monthly_income = cursor.fetchone()[0] or 0.0
    
    # Monthly expenses
    cursor.execute('''
        SELECT COALESCE(SUM(amount), 0) 
        FROM transactions 
        WHERE type = 'expense' 
        AND strftime('%m', date) = ? 
        AND strftime('%Y', date) = ?
    ''', (f'{current_month:02d}', str(current_year)))
    monthly_expenses = cursor.fetchone()[0] or 0.0
    
    # Calculate financial health score (0-100)
    financial_health = 50  # Default score
    if monthly_income > 0:
        savings_rate = max(0, (monthly_income - monthly_expenses) / monthly_income)
        financial_health = min(100, int(savings_rate * 100))
    
    conn.close()
    
    return jsonify({
        'total_balance': round(total_balance, 2),
        'monthly_income': round(monthly_income, 2),
        'monthly_expenses': round(monthly_expenses, 2),
        'total_savings': round(total_balance, 2),  # Simplified for this example
        'financial_health': financial_health
    })

# Analytics endpoints
@app.route('/api/analytics/categories')
def get_category_analytics():
    """Get spending by category for current month"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    now = datetime.now()
    current_month = now.month
    current_year = now.year
    
    cursor.execute('''
        SELECT category, SUM(amount) as total
        FROM transactions
        WHERE type = 'expense'
        AND strftime('%m', date) = ?
        AND strftime('%Y', date) = ?
        GROUP BY category
        ORDER BY total DESC
    ''', (f'{current_month:02d}', str(current_year)))
    
    results = cursor.fetchall()
    conn.close()
    
    labels = [row['category'] for row in results]
    values = [row['total'] for row in results]
    
    return jsonify({'labels': labels, 'values': values})

@app.route('/api/analytics/monthly-trend')
def get_monthly_trend():
    """Get income and expenses for last 6 months"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    labels = []
    expenses_data = []
    income_data = []
    
    # Get last 6 months including current month
    for i in range(5, -1, -1):
        target_date = datetime.now() - timedelta(days=30*i)
        month = target_date.month
        year = target_date.year
        month_label = target_date.strftime('%b %Y')
        
        labels.append(month_label)
        
        # Get expenses for this month
        cursor.execute('''
            SELECT COALESCE(SUM(amount), 0) as total
            FROM transactions
            WHERE type = 'expense'
            AND strftime('%m', date) = ?
            AND strftime('%Y', date) = ?
        ''', (f'{month:02d}', str(year)))
        expenses_data.append(cursor.fetchone()['total'] or 0.0)
        
        # Get income for this month
        cursor.execute('''
            SELECT COALESCE(SUM(amount), 0) as total
            FROM transactions
            WHERE type = 'income'
            AND strftime('%m', date) = ?
            AND strftime('%Y', date) = ?
        ''', (f'{month:02d}', str(year)))
        income_data.append(cursor.fetchone()['total'] or 0.0)
    
    conn.close()
    
    return jsonify({
        'labels': labels,
        'expenses': expenses_data,
        'income': income_data
    })

# Budget endpoints
@app.route('/api/budgets', methods=['GET', 'POST'])
def handle_budgets():
    """Handle GET (all budgets) and POST (create/update budget) requests"""
    if request.method == 'GET':
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all budgets with spent amount calculation
        cursor.execute('''
            SELECT b.*, 
                   COALESCE(SUM(
                       CASE WHEN t.type = 'expense' THEN t.amount ELSE 0 END
                   ), 0) as spent
            FROM budgets b
            LEFT JOIN transactions t ON b.category = t.category 
                AND strftime('%m', t.date) = strftime('%m', 'now')
                AND strftime('%Y', t.date) = strftime('%Y', 'now')
            GROUP BY b.id, b.category, b.amount
            ORDER BY b.category
        ''')
        
        budgets = cursor.fetchall()
        conn.close()
        return jsonify([dict(budget) for budget in budgets])
    
    elif request.method == 'POST':
        data = request.get_json()
        
        # Validate required fields
        if 'category' not in data or not data['category']:
            return jsonify({'error': 'Category is required'}), 400
        
        if 'amount' not in data:
            return jsonify({'error': 'Amount is required'}), 400
        
        # Validate amount
        try:
            amount = float(data['amount'])
            if amount <= 0:
                return jsonify({'error': 'Amount must be positive'}), 400
        except ValueError:
            return jsonify({'error': 'Invalid amount format'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if budget exists for this category
        cursor.execute('SELECT id FROM budgets WHERE category = ?', (data['category'],))
        existing = cursor.fetchone()
        
        if existing:
            # Update existing budget
            cursor.execute('''
                UPDATE budgets SET amount = ? WHERE category = ?
            ''', (amount, data['category']))
            message = 'Budget updated successfully'
        else:
            # Insert new budget
            cursor.execute('''
                INSERT INTO budgets (category, amount) VALUES (?, ?)
            ''', (data['category'], amount))
            message = 'Budget created successfully'
        
        conn.commit()
        conn.close()
        
        return jsonify({'message': message}), 201

# Error handlers
@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    # Ensure the templates directory exists
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    # Copy index.html to templates directory
    import shutil
    shutil.copy('index.html', 'templates/index.html')
    
    # Initialize database
    init_db()
    
    # Run the application
    print("Starting Student Finance Manager...")
    print("Access the application at: http://localhost:5000")
    if __name__ == "__main__":
        import os
        port = int(os.environ.get("PORT", 5000))
        app.run(host="0.0.0.0", port=port)


