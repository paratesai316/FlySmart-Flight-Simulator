import mysql.connector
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

class FlightSearchService:
    @staticmethod
    def search_flights(source_iata, dest_iata, date, sort_by='price', time_filter='any'):
        """
        Executes STRICTLY SQL-ONLY queries for discovering routes.
        sort_by can be: 'cost', 'time', 'distance'
        time_filter can be: 'any', 'morning', 'afternoon', 'evening', 'night'
        """
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        order_clause = ""
        if sort_by == 'cost':
            order_clause = "ORDER BY total_price ASC"
        elif sort_by == 'time':
            order_clause = "ORDER BY total_distance ASC" 
        elif sort_by == 'distance':
            order_clause = "ORDER BY total_distance ASC"
            
        time_clause = ""
        if time_filter == 'morning':
            time_clause = "AND fj.departure_time BETWEEN '06:00:00' AND '11:59:59'"
        elif time_filter == 'afternoon':
            time_clause = "AND fj.departure_time BETWEEN '12:00:00' AND '17:59:59'"
        elif time_filter == 'evening':
            time_clause = "AND fj.departure_time BETWEEN '18:00:00' AND '23:59:59'"
        elif time_filter == 'night':
            time_clause = "AND fj.departure_time BETWEEN '00:00:00' AND '05:59:59'"
            
        time_clause_1stop = time_clause.replace('fj.departure_time', 'fj1.departure_time')
            
        final_results = []
        
        direct_query = f"""
        SELECT 
            'Direct' as stops,
            fj.flight_id as flight1_id, NULL as flight2_id,
            r.source_iata as src, r.destination_iata as dst,
            a1.city as src_city, a2.city as dst_city,
            fj.departure_time as dep1, fj.arrival_time as arr1,
            NULL as dep2, NULL as arr2,
            calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) as total_distance,
            calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) as total_price
        FROM flight_journey fj
        JOIN routes r ON fj.route_id = r.route_id
        JOIN airports a1 ON r.source_iata = a1.iata_code
        JOIN airports a2 ON r.destination_iata = a2.iata_code
        WHERE r.source_iata = %s AND r.destination_iata = %s AND fj.date = %s
        {order_clause}
        """
        
        one_stop_query = f"""
        SELECT 
            '1-Stop' as stops,
            fj1.flight_id as flight1_id, fj2.flight_id as flight2_id,
            r1.source_iata as src, r2.destination_iata as dst,
            a1.city as src_city, a3.city as dst_city,
            fj1.departure_time as dep1, fj1.arrival_time as arr1,
            fj2.departure_time as dep2, fj2.arrival_time as arr2,
            (calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) +
             calculate_distance(a2.latitude, a2.longitude, a3.latitude, a3.longitude)) as total_distance,
            (calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) +
             calculate_price(calculate_distance(a2.latitude, a2.longitude, a3.latitude, a3.longitude))) as total_price
        FROM flight_journey fj1
        JOIN routes r1 ON fj1.route_id = r1.route_id
        JOIN flight_journey fj2 ON fj1.date = fj2.date AND fj2.departure_time > fj1.arrival_time
        JOIN routes r2 ON fj2.route_id = r2.route_id AND r1.destination_iata = r2.source_iata
        JOIN airports a1 ON r1.source_iata = a1.iata_code
        JOIN airports a2 ON r1.destination_iata = a2.iata_code
        JOIN airports a3 ON r2.destination_iata = a3.iata_code
        WHERE r1.source_iata = %s AND r2.destination_iata = %s AND fj1.date = %s
        {order_clause}
        LIMIT 100
        """
        
        cursor.execute(direct_query, (source_iata, dest_iata, date))
        direct_flights = cursor.fetchall()
        
        cursor.execute(one_stop_query, (source_iata, dest_iata, date))
        one_stop_flights = cursor.fetchall()
        
        final_results.extend(direct_flights)
        final_results.extend(one_stop_flights)
        
        union_query = f"""
        SELECT * FROM (
            SELECT 
                'Direct' as stops,
                fj.flight_id as flight1_id, NULL as flight2_id,
                r.source_iata as src, r.destination_iata as dst,
                a1.city as src_city, a2.city as dst_city,
                fj.departure_time as dep1, fj.arrival_time as arr1,
                NULL as dep2, NULL as arr2,
                NULL as layover_city, NULL as layover_iata,
                calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) as total_distance,
                calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) as total_price
            FROM flight_journey fj
            JOIN routes r ON fj.route_id = r.route_id
            JOIN airports a1 ON r.source_iata = a1.iata_code
            JOIN airports a2 ON r.destination_iata = a2.iata_code
            WHERE r.source_iata = %s AND r.destination_iata = %s {time_clause}

            UNION ALL

            SELECT 
                '1-Stop' as stops,
                fj1.flight_id as flight1_id, fj2.flight_id as flight2_id,
                r1.source_iata as src, r2.destination_iata as dst,
                a1.city as src_city, a3.city as dst_city,
                fj1.departure_time as dep1, fj1.arrival_time as arr1,
                fj2.departure_time as dep2, fj2.arrival_time as arr2,
                a2.city as layover_city, a2.iata_code as layover_iata,
                (calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) +
                 calculate_distance(a2.latitude, a2.longitude, a3.latitude, a3.longitude)) as total_distance,
                (calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) +
                 calculate_price(calculate_distance(a2.latitude, a2.longitude, a3.latitude, a3.longitude))) as total_price
            FROM flight_journey fj1
            JOIN routes r1 ON fj1.route_id = r1.route_id
            JOIN flight_journey fj2 ON fj1.date = fj2.date AND fj2.departure_time > fj1.arrival_time
            JOIN routes r2 ON fj2.route_id = r2.route_id AND r1.destination_iata = r2.source_iata
            JOIN airports a1 ON r1.source_iata = a1.iata_code
            JOIN airports a2 ON r1.destination_iata = a2.iata_code
            JOIN airports a3 ON r2.destination_iata = a3.iata_code
            WHERE r1.source_iata = %s AND r2.destination_iata = %s {time_clause_1stop}
        ) AS combined_results
        {order_clause}
        LIMIT 50
        """

        try:
            cursor.execute(union_query, (source_iata, dest_iata, source_iata, dest_iata))
            unified_results = cursor.fetchall()
            
            def format_time(t):
                if t is None: return None
                total_seconds = t.total_seconds()
                hours = int(total_seconds // 3600)
                minutes = int((total_seconds % 3600) // 60)
                return f"{hours:02d}:{minutes:02d}"
                
                if res['flight2_id'] is None:
                    res['flight2_id'] = ""
                    res['layover_duration'] = None
                else:
                    arr1_sec = res['arr1'].total_seconds() if hasattr(res, 'arr1') else 0
                    dep2_sec = res['dep2'].total_seconds() if hasattr(res, 'dep2') else 0
                    if 'arr1' in res and 'dep2' in res:
                        arr1_sec = res['arr1'].total_seconds()
                        dep2_sec = res['dep2'].total_seconds()
                        diff = dep2_sec - arr1_sec
                        if diff < 0:
                            diff += 86400
                        lh = int(diff // 3600)
                        lm = int((diff % 3600) // 60)
                        res['layover_duration'] = f"{lh}h {lm}m"
                    else:
                        res['layover_duration'] = ""
                
                res['dep1'] = format_time(res['dep1'])
                res['arr1'] = format_time(res['arr1'])
                res['dep2'] = format_time(res['dep2'])
                res['arr2'] = format_time(res['arr2'])
                res['total_price'] = float(res['total_price'])
                res['total_distance'] = float(res['total_distance'])
                if res['flight2_id'] is None:
                    res['flight2_id'] = ""
            
            cursor.close()
            conn.close()
            return unified_results
        except Exception as e:
            print("Error in SQL query execution:", e)
            cursor.close()
            conn.close()
            return []

    @staticmethod
    def get_all_airports():
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT iata_code, CONCAT(iata_code, ' - ', city, ' (', country, ')') as display FROM airports ORDER BY city ASC")
        res = cursor.fetchall()
        cursor.close()
        conn.close()
        return res
