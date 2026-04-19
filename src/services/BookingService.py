import mysql.connector
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from services.TicketGenerator import TicketGenerator

def get_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        port=config.DB_PORT
    )

class BookingService:
    @staticmethod
    def get_seat_map(flight_id):
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT a.layout, a.total_seats, a.aircraft_id
            FROM flight_journey fj
            JOIN aircraft a ON fj.aircraft_id = a.aircraft_id
            WHERE fj.flight_id = %s
        """, (flight_id,))
        aircraft_info = cursor.fetchone()
        
        if not aircraft_info:
            return None
            
        layout = aircraft_info['layout']
        aircraft_id = aircraft_info['aircraft_id']
        
        cursor.execute("SELECT seat_number FROM seats WHERE aircraft_id = %s", (aircraft_id,))
        all_seats = [row['seat_number'] for row in cursor.fetchall()]
        
        cursor.execute("SELECT seat_number FROM bookings WHERE flight_id = %s", (flight_id,))
        booked_seats = [row['seat_number'] for row in cursor.fetchall()]
        
        cursor.close()
        conn.close()
        
        return {
            "layout": layout,
            "all_seats": all_seats,
            "booked_seats": booked_seats
        }

    @staticmethod
    def book_seat(flight_id, passenger_name, email, phone, seat_number, flight2_id=None):
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            price_query = """
            SELECT calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) as computed_price
            FROM flight_journey fj
            JOIN routes r ON fj.route_id = r.route_id
            JOIN airports a1 ON r.source_iata = a1.iata_code
            JOIN airports a2 ON r.destination_iata = a2.iata_code
            WHERE fj.flight_id = %s
            """
            cursor.execute(price_query, (flight_id,))
            price_row = cursor.fetchone()
            
            if not price_row:
                return {"success": False, "message": "Invalid flight ID."}
                
            computed_price = price_row['computed_price']
            
            if flight2_id in ["", "None", "null", None]:
                flight2_id = None
                
            if flight2_id is not None:
                cursor.execute(price_query, (flight2_id,))
                p2_row = cursor.fetchone()
                if p2_row:
                    computed_price += p2_row['computed_price']
            
            cursor.execute(
                "INSERT INTO passengers (passenger_name, email, phone) VALUES (%s, %s, %s)",
                (passenger_name, email, phone)
            )
            passenger_id = cursor.lastrowid
            
            insert_query = """
            INSERT INTO bookings (flight_id, passenger_id, seat_number, price, flight2_id)
            VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(insert_query, (flight_id, passenger_id, seat_number, computed_price, flight2_id))
            booking_id = cursor.lastrowid
            
            conn.commit()
            
            ticket_path = TicketGenerator.generate_ticket(booking_id)
            
            return {
                "success": True, 
                "booking_id": booking_id, 
                "price": float(computed_price),
                "ticket_file": ticket_path
            }
            
        except mysql.connector.IntegrityError as err:
            conn.rollback()
            if err.errno == 1062:
                return {"success": False, "message": "Error! That seat is already booked!"}
            return {"success": False, "message": str(err)}
        except Exception as e:
            conn.rollback()
            return {"success": False, "message": str(e)}
        finally:
            cursor.close()
            conn.close()
