import mysql.connector
import sys

def init_db():
    try:
        # Connect to MySQL server (assume root/no-password as per app.py default)
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password=""
        )
        cursor = conn.cursor()

        # Create database if it doesn't exist
        cursor.execute("CREATE DATABASE IF NOT EXISTS deepfake_via")
        print("Database 'deepfake_via' checked/created.")

        # Connect to the specific database
        conn.database = "deepfake_via"

        # Create users table
        # Based on app.py: id, name, email, phone, password, created_at (implied by admin query)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                email VARCHAR(255) NOT NULL UNIQUE,
                phone VARCHAR(50),
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'users' checked/created.")

        # Create predictions table
        # based on admin_logs route: SELECT * FROM predictions ORDER BY timestamp DESC
        # We need to infer columns. Let's look at what might be stored.
        # app.py doesn't seem to INSERT into predictions, but it READS from it in admin_logs.
        # It DOES write to blockchain_log.json.
        # Wait, let me check app.py again. 
        # Line 213: cursor.execute("SELECT * FROM predictions ORDER BY timestamp DESC")
        # I don't see an INSERT into predictions in app.py. 
        # Maybe it was intended but not implemented, or implemented elsewhere?
        # Let's create a basic table structure for it so the admin page doesn't crash.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                video_result VARCHAR(255),
                audio_result VARCHAR(255),
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'predictions' checked/created.")

        conn.commit()
        cursor.close()
        conn.close()
        print("Database initialization complete.")

    except mysql.connector.Error as err:
        print(f"Error: {err}")
        sys.exit(1)

if __name__ == "__main__":
    init_db()
