import mysql.connector
import datetime
import random
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

def get_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        port=config.DB_PORT
    )

def calculate_duration(distance_km):
    if distance_km < 1000:
        return datetime.timedelta(hours=1, minutes=30)
    elif distance_km < 2000:
        return datetime.timedelta(hours=3)
    elif distance_km < 5000:
        return datetime.timedelta(hours=6)
    elif distance_km < 10000:
        return datetime.timedelta(hours=10)
    else:
        return datetime.timedelta(hours=14)

def ensure_reverse_route(cursor, source, dest):
    cursor.execute("SELECT route_id FROM routes WHERE source_iata=%s AND destination_iata=%s", (dest, source))
    res = cursor.fetchone()
    if res:
        return res[0]
    else:
        cursor.execute("INSERT INTO routes (source_iata, destination_iata) VALUES (%s, %s)", (dest, source))
        return cursor.lastrowid

def generate_flights():
    conn = get_connection()
    cursor = conn.cursor()
    
    print("Fetching aircrafts...")
    cursor.execute("SELECT aircraft_id FROM aircraft")
    aircraft_ids = [row[0] for row in cursor.fetchall()]
    
    if not aircraft_ids:
        print("No aircraft found! Run CSVLoader first.")
        return

    print("Fetching routes with distances...")
    query = """
    SELECT r.route_id, r.source_iata, r.destination_iata,
           calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) as dist
    FROM routes r
    JOIN airports a1 ON r.source_iata = a1.iata_code
    JOIN airports a2 ON r.destination_iata = a2.iata_code
    """
    cursor.execute(query)
    routes = cursor.fetchall()
    
    cursor.execute("SET FOREIGN_KEY_CHECKS=0;")
    cursor.execute("TRUNCATE TABLE bookings")
    cursor.execute("TRUNCATE TABLE flight_journey")
    cursor.execute("SET FOREIGN_KEY_CHECKS=1;")
    
    journeys_to_insert = []
    
    processed_pairs = set()
    
    print(f"Generating schedules for {len(routes)} routes. This may take a moment...")
    
    today = datetime.date.today()
    
    for route_id, src, dest, dist in routes:
        pair = tuple(sorted([src, dest]))
        if pair in processed_pairs:
            continue
        processed_pairs.add(pair)
        
        if dist is None or dist < 0:
            dist = 500 
            
        duration = calculate_duration(dist)
        
        return_route_id = ensure_reverse_route(cursor, src, dest)
        
        aircraft_id = random.choice(aircraft_ids)
        
        current_dt = datetime.datetime.combine(today, datetime.time(0, 0))
        end_of_day = current_dt + datetime.timedelta(hours=24)
        
        wait_time = datetime.timedelta(hours=1)
        
        is_forward = True
        while current_dt < end_of_day:
            departure_time = current_dt
            arrival_time = current_dt + duration
            
            r_id = route_id if is_forward else return_route_id
            
            journeys_to_insert.append((
                r_id,
                aircraft_id,
                datetime.timedelta(hours=departure_time.hour, minutes=departure_time.minute),
                datetime.timedelta(hours=arrival_time.hour, minutes=arrival_time.minute),
                today
            ))
            
            current_dt = arrival_time + wait_time
            is_forward = not is_forward
            
    insert_query = """
    INSERT INTO flight_journey (route_id, aircraft_id, departure_time, arrival_time, date)
    VALUES (%s, %s, %s, %s, %s)
    """
    
    batch_size = 5000
    for i in range(0, len(journeys_to_insert), batch_size):
        cursor.executemany(insert_query, journeys_to_insert[i:i+batch_size])
        
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"Successfully generated {len(journeys_to_insert)} flight journeys.")

if __name__ == "__main__":
    generate_flights()
