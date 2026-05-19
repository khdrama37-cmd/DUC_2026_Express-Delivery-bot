import os
import psycopg2
from psycopg2 import pool
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# ==========================================
# DATABASE CONNECTION POOL SETUP
# ==========================================
try:
    if DATABASE_URL:
        db_pool = psycopg2.pool.SimpleConnectionPool(1, 5, dsn=DATABASE_URL)
        print("✅ ប្រព័ន្ធតភ្ជាប់ Database Pool ត្រូវបានបង្កើតជោគជ័យ។")
    else:
        db_pool = None
        print("⚠️ មិនទាន់មាន DATABASE_URL នៅក្នុងឯកសារ .env ឡើយ។")
except Exception as e:
    db_pool = None
    print(f"❌ កំហុសក្នុងការបង្កើត Database Pool: {e}")

def get_db_connection():
    """ទាញយកការតភ្ជាប់ (Connection) ពី Pool"""
    if db_pool is None:
        raise Exception("Database pool មិនទាន់បានរៀបចំរួចរាល់ឡើយ។")
    return db_pool.getconn()

def release_db_connection(conn):
    """ប្រគល់ការតភ្ជាប់ត្រឡប់ទៅ Pool វិញបន្ទាប់ពីប្រើរួច"""
    if db_pool and conn:
        db_pool.putconn(conn)


# ==========================================
# DATABASE INITIALIZATION (TABLES CREATION)
# ==========================================
def init_db():
    """បង្កើតតារាងទិន្នន័យគ្រឹះ (Users, Categories, Products, Orders)"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # ១. បង្កើតតារាង users (រួមទាំងជួរ phone_number)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            telegram_id BIGINT PRIMARY KEY,
            first_name VARCHAR(255),
            username VARCHAR(255),
            phone_number VARCHAR(50),
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # ២. បង្កើតតារាងប្រភេទទំនិញ (Categories)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            category_id SERIAL PRIMARY KEY,
            category_name VARCHAR(100) UNIQUE NOT NULL
        );
        """)

        # ៣. បង្កើតតារាងទំនិញ (Products)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id SERIAL PRIMARY KEY,
            category_id INT REFERENCES categories(category_id) ON DELETE CASCADE,
            product_name VARCHAR(255) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            stock_quantity INT DEFAULT 0,
            description TEXT,
            image_url VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # ៤. បង្កើតតារាងបញ្ជាទិញ (Orders)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id SERIAL PRIMARY KEY,
            telegram_id BIGINT REFERENCES users(telegram_id),
            total_amount DECIMAL(10, 2) NOT NULL,
            payment_status VARCHAR(50) DEFAULT 'Pending',
            delivery_status VARCHAR(50) DEFAULT 'Preparing',
            delivery_location_link TEXT,
            receipt_image_id VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)
        
        conn.commit()
        cursor.close()
        print("✅ ការបង្កើតប្រព័ន្ធតារាងទិន្នន័យ (All Tables) ជោគជ័យ。")
    except Exception as e:
        print(f"❌ កំហុសក្នុងការរៀបចំទិន្នន័យដំបូង: {e}")
    finally:
        if conn:
            release_db_connection(conn)


# ==========================================
# USER FUNCTIONS
# ==========================================
def update_user_phone(telegram_id, phone_number):
    """កត់ត្រា ឬធ្វើបច្ចុប្បន្នភាពលេខទូរស័ព្ទអតិថិជនក្នុង Database"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET phone_number = %s WHERE telegram_id = %s;",
            (phone_number, telegram_id)
        )
        conn.commit()
        cursor.close()
        print(f"✅ បានរក្សាទុកលេខទូរស័ព្ទ {phone_number} សម្រាប់ ID {telegram_id}")
    except Exception as e:
        print(f"❌ កំហុសក្នុងការរក្សាទុកលេខទូរស័ព្ទ: {e}")
    finally:
        if conn:
            release_db_connection(conn)

def get_user_id_by_phone(phone_number):
    """ស្វែងរកលេខ Telegram ID របស់អតិថិជនតាមរយៈលេខទូរស័ព្ទ"""
    conn = None
    customer_tg_id = None
    
    # សម្អាតលេខទូរស័ព្ទឱ្យស្អាត (លុបសញ្ញា + ឬដកឃ្លាចេញ បើមាន)
    clean_phone = phone_number.replace("+", "").strip()
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # ប្រើប្រាស់លក្ខខណ្ឌ LIKE ករណីលេខទូរស័ព្ទជាប់កូដប្រទេស ឬអត់ (+855)
        cursor.execute(
            "SELECT telegram_id FROM users WHERE phone_number LIKE %s OR phone_number LIKE %s;",
            (f"%{clean_phone}%", f"%{clean_phone[3:]}%" if len(clean_phone) > 9 else f"%{clean_phone}%")
        )
        result = cursor.fetchone()
        if result:
            customer_tg_id = result[0]
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការស្វែងរក ID តាមលេខទូរស័ព្ទ: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return customer_tg_id


# ==========================================
# CATEGORY & PRODUCT FUNCTIONS
# ==========================================
def get_all_categories():
    """ទាញយកប្រភេទទំនិញទាំងអស់ពី Database"""
    conn = None
    categories = []
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT category_id, category_name FROM categories ORDER BY category_id;")
        categories = cursor.fetchall()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការទាញយកប្រភេទទំនិញ: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return categories

def get_products_by_category(category_id):
    """ទាញយកបញ្ជីទំនិញតាមរយៈលេខសម្ងាត់ប្រភេទ (category_id)"""
    conn = None
    products = []
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT product_name, price, stock_quantity, description, product_id FROM products WHERE category_id = %s;",
            (category_id,)
        )
        products = cursor.fetchall()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការទាញយកទំនិញតាមប្រភេទ: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return products


# ==========================================
# ORDER & DELIVERY FUNCTIONS
# ==========================================
def create_new_order(telegram_id, total_amount):
    """កត់ត្រាការបញ្ជាទិញថ្មី និងទាញយកលេខ Order ID ត្រឡប់មកវិញ"""
    conn = None
    order_id = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO orders (telegram_id, total_amount) VALUES (%s, %s) RETURNING order_id;",
            (telegram_id, total_amount)
        )
        order_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការបង្កើត Order ក្នុង DB: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return order_id

def update_order_receipt(order_id, file_id):
    """កត់ត្រា File ID នៃរូបភាពវិក្កយបត្រ និងប្តូរស្ថានភាពទៅជា Verifying"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE orders SET receipt_image_id = %s, payment_status = 'Verifying' WHERE order_id = %s;",
            (file_id, order_id)
        )
        conn.commit()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការកែប្រែទិន្នន័យរូបភាពវិក្កយបត្រ: {e}")
    finally:
        if conn:
            release_db_connection(conn)

def update_order_status(order_id, status):
    """កែប្រែស្ថានភាពការបញ្ជាទិញ និងទាញយក Telegram ID របស់អតិថិជនមកវិញ"""
    conn = None
    customer_tg_id = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE orders SET payment_status = %s WHERE order_id = %s RETURNING telegram_id;",
            (status, order_id)
        )
        result = cursor.fetchone()
        if result:
            customer_tg_id = result[0]
        conn.commit()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការកែប្រែស្ថានភាព Order: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return customer_tg_id

def get_user_order_history(telegram_id):
    """ទាញយកប្រវត្តិការបញ្ជាទិញចុងក្រោយបំផុតចំនួន ៥ របស់អតិថិជន"""
    conn = None
    orders = []
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT order_id, total_amount, payment_status, created_at, delivery_status 
               FROM orders WHERE telegram_id = %s 
               ORDER BY created_at DESC LIMIT 5;""",
            (telegram_id,)
        )
        orders = cursor.fetchall()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការទាញយកប្រវត្តិបញ្ជាទិញ: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return orders

def update_delivery_status(order_id, d_status):
    """កែប្រែស្ថានភាពដឹកជញ្ជូន (Preparing, Shipping, Delivered) និងទាញយក Telegram ID របស់ភ្ញៀវ"""
    conn = None
    customer_tg_id = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE orders SET delivery_status = %s WHERE order_id = %s RETURNING telegram_id;",
            (d_status, order_id)
        )
        result = cursor.fetchone()
        if result:
            customer_tg_id = result[0]
        conn.commit()
        cursor.close()
    except Exception as e:
        print(f"❌ កំហុសក្នុងការកែប្រែស្ថានភាពដឹកជញ្ជូន: {e}")
    finally:
        if conn:
            release_db_connection(conn)
    return customer_tg_id