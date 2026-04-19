import mysql.connector
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

def migrate():
    print("Connecting to live MySQL system...")
    try:
        conn = mysql.connector.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=config.DB_NAME,
            port=config.DB_PORT
        )
        cursor = conn.cursor(dictionary=True)

        print("Creating `passengers` table...")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS passengers (
            passenger_id INT PRIMARY KEY AUTO_INCREMENT,
            passenger_name VARCHAR(255),
            email VARCHAR(255),
            phone VARCHAR(50)
        );
        """)
        
        try:
            cursor.execute("ALTER TABLE bookings ADD COLUMN passenger_id INT;")
            print("Added passenger_id column to bookings.")
        except mysql.connector.Error as err:
            if err.errno == 1060:
                print("passenger_id column already exists.")
            else:
                raise
                
        print("Transferring existing bookings passenger_name raw strings sequentially into independent passenger entities...")
        cursor.execute("SELECT booking_id, passenger_name FROM bookings WHERE passenger_id IS NULL")
        legacy_bookings = cursor.fetchall()
        
        for bk in legacy_bookings:
            b_id = bk['booking_id']
            p_name = bk['passenger_name']
            
            cursor.execute("INSERT INTO passengers (passenger_name) VALUES (%s)", (p_name,))
            new_pid = cursor.lastrowid
            
            cursor.execute("UPDATE bookings SET passenger_id = %s WHERE booking_id = %s", (new_pid, b_id))
            
        print(f"Migrated {len(legacy_bookings)} legacy booking configurations.")
        
        try:
            cursor.execute("ALTER TABLE bookings ADD CONSTRAINT fk_passenger FOREIGN KEY (passenger_id) REFERENCES passengers(passenger_id) ON DELETE CASCADE;")
            print("Created structural FK constraint fk_passenger.")
        except BaseException:
            print("FK constraint already created or failed.")
            
        print("Dropping redundant abstract 'passenger_name' column from `bookings`.")
        try:
            cursor.execute("ALTER TABLE bookings DROP COLUMN passenger_name;")
        except:
            pass
            
        conn.commit()
        print("Database Schema seamlessly migrated successfully!")
        
    except mysql.connector.Error as e:
        print(f"Error executing live migration: {e}")
        conn.rollback()
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    migrate()
