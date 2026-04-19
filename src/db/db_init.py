import mysql.connector
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

def init_db():
    print("Connecting to MySQL server...")
    try:
        connection = mysql.connector.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            port=config.DB_PORT
        )
        cursor = connection.cursor()
        
        schema_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'sql', 'schema.sql')
        with open(schema_path, 'r') as file:
            sql_script = file.read()
            
        print(f"Executing schema from {schema_path}...")
        
        statements = sql_script.split('DELIMITER //')
        
        standard_sql = statements[0]
        for result in cursor.execute(standard_sql, multi=True):
            pass
            
        connection.database = config.DB_NAME
        
        if len(statements) > 1:
            functions_sql = statements[1].split('DELIMITER ;')[0]
            funcs = functions_sql.split('END //')
            for func in funcs:
                if func.strip():
                    cursor.execute(func.strip() + '\nEND')
                    
        connection.commit()
        print(f"Database '{config.DB_NAME}' initialized successfully.")
        
    except mysql.connector.Error as e:
        print(f"MySQL Error: {e}")
    finally:
        if 'connection' in locals() and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == "__main__":
    init_db()
