import os
import sys
import pandas as pd
import mysql.connector

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data')
AIRPORTS_CSV = os.path.join(DATA_DIR, 'airports.csv')
ROUTES_CSV = os.path.join(DATA_DIR, 'routes.csv')
AIRCRAFT_CSV = os.path.join(DATA_DIR, 'aircraft.csv')
SEATS_CSV = os.path.join(DATA_DIR, 'seats.csv')

def get_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        port=config.DB_PORT
    )

def create_dummy_aircraft_csv():
    """Manually create a dummy aircraft.csv as per requirements."""
    print("Creating manual aircraft.csv...")
    aircraft_data = [
        {"aircraft_model": "Boeing 737", "total_seats": 180, "layout": "3x3"},
        {"aircraft_model": "Airbus A320", "total_seats": 150, "layout": "3x3"},
        {"aircraft_model": "Boeing 777", "total_seats": 300, "layout": "2x4x2"}
    ]
    df = pd.DataFrame(aircraft_data)
    df.to_csv(AIRCRAFT_CSV, index=False)
    return df

def create_generated_seats_csv(db_cursor):
    """Generate seats based on the inserted aircraft."""
    print("Generating seats.csv based on aircraft...")
    
    db_cursor.execute("SELECT aircraft_id, layout, total_seats FROM aircraft")
    aircrafts = db_cursor.fetchall()
    
    seats_data = []
    
    for aid, layout, total_seats in aircrafts:
        cols = []
        if layout == "3x3":
            cols = ['A', 'B', 'C', 'D', 'E', 'F']
        elif layout == "2x4x2":
            cols = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
        else:
            cols = ['A', 'B', 'C', 'D']
            
        seats_per_row = len(cols)
        rows = total_seats // seats_per_row
        
        count = 0
        for r in range(1, rows + 1):
            for c in cols:
                if count >= total_seats:
                    break
                seat_num = f"{r}{c}"
                seats_data.append({"aircraft_id": aid, "seat_number": seat_num})
                count += 1
                
    df = pd.DataFrame(seats_data)
    df.to_csv(SEATS_CSV, index=False)
    return df

def load_airports(cursor, connection):
    print(f"Loading {AIRPORTS_CSV}...")
    df = pd.read_csv(AIRPORTS_CSV, header=None, on_bad_lines='skip', low_memory=False)
    df = df[[4, 1, 2, 3, 6, 7]]
    df.columns = ['iata_code', 'name', 'city', 'country', 'latitude', 'longitude']
    
    df['iata_code'] = df['iata_code'].astype(str).str.replace(r'[^a-zA-Z0-9]', '', regex=True)
    df = df[df['iata_code'] != 'N']
    df = df[df['iata_code'] != 'nan']
    df = df[df['iata_code'].str.len() == 3]
    
    df = df.drop_duplicates(subset=['iata_code'])
    
    query = """
    INSERT IGNORE INTO airports (iata_code, name, city, country, latitude, longitude)
    VALUES (%s, %s, %s, %s, %s, %s)
    """
    data_tuples = list(df.itertuples(index=False, name=None))
    cursor.executemany(query, data_tuples)
    connection.commit()
    print(f"Inserted/Ensured {cursor.rowcount} unique airports.")
    
def load_routes(cursor, connection):
    print(f"Loading {ROUTES_CSV}...")
    df = pd.read_csv(ROUTES_CSV, header=None, on_bad_lines='skip', low_memory=False)

    df = df[[2, 4]]
    df.columns = ['source_iata', 'destination_iata']
    
    df['source_iata'] = df['source_iata'].astype(str)
    df['destination_iata'] = df['destination_iata'].astype(str)
    
    df = df[(df['source_iata'] != '\\N') & (df['destination_iata'] != '\\N')]
    df = df.drop_duplicates()
    
    if not config.INGEST_ALL_ROUTES:
        print(f"Limiting to {config.MAX_ROUTES_TO_INGEST} routes as per config.")
        df = df.head(config.MAX_ROUTES_TO_INGEST)
        
    query = """
    INSERT IGNORE INTO routes (source_iata, destination_iata)
    VALUES (%s, %s)
    """
    data_tuples = list(df.itertuples(index=False, name=None))
    cursor.executemany(query, data_tuples)
    connection.commit()
    print(f"Inserted/Ensured {cursor.rowcount} routes.")

def load_aircraft_and_seats(cursor, connection):

    df_ac = create_dummy_aircraft_csv()
    query_ac = """
    INSERT INTO aircraft (aircraft_model, total_seats, layout)
    VALUES (%s, %s, %s)
    """
    cursor.executemany(query_ac, list(df_ac.itertuples(index=False, name=None)))
    connection.commit()
    print(f"Inserted {len(df_ac)} aircraft types.")
    

    df_seats = create_generated_seats_csv(cursor)
    query_sts = """
    INSERT INTO seats (aircraft_id, seat_number)
    VALUES (%s, %s)
    """
    cursor.executemany(query_sts, list(df_seats.itertuples(index=False, name=None)))
    connection.commit()
    print(f"Inserted {len(df_seats)} individual seats.")

def main():
    conn = get_connection()
    cursor = conn.cursor()
    
    print("Emptying existing records for fresh ingestion...")
    cursor.execute("SET FOREIGN_KEY_CHECKS=0;")
    cursor.execute("TRUNCATE TABLE seats")
    cursor.execute("TRUNCATE TABLE bookings")
    cursor.execute("TRUNCATE TABLE flight_journey")
    cursor.execute("TRUNCATE TABLE aircraft")
    cursor.execute("TRUNCATE TABLE routes")
    cursor.execute("TRUNCATE TABLE airports")
    cursor.execute("SET FOREIGN_KEY_CHECKS=1;")
    conn.commit()

    load_airports(cursor, conn)
    load_routes(cursor, conn)
    load_aircraft_and_seats(cursor, conn)
    
    cursor.close()
    conn.close()
    print("CSV data loading completed.")

if __name__ == "__main__":
    main()
