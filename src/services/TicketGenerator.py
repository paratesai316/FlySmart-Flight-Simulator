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

class TicketGenerator:
    @staticmethod
    def generate_ticket(booking_id):
        """
        Generates a .txt ticket file for the given booking ID.
        Returns the path to the generated file.
        """
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        query = """
            SELECT 
                b.booking_id, p.passenger_name, b.seat_number, b.price, b.flight2_id,
                fj.date, fj.departure_time, fj.arrival_time, 
                r.source_iata, r.destination_iata,
                a1.city as src_city, a2.city as dst_city,
                ac.aircraft_model
            FROM bookings b
            JOIN passengers p ON b.passenger_id = p.passenger_id
            JOIN flight_journey fj ON b.flight_id = fj.flight_id
            JOIN routes r ON fj.route_id = r.route_id
            JOIN airports a1 ON r.source_iata = a1.iata_code
            JOIN airports a2 ON r.destination_iata = a2.iata_code
            JOIN aircraft ac ON fj.aircraft_id = ac.aircraft_id
            WHERE b.booking_id = %s
        """
        cursor.execute(query, (booking_id,))
        ticket_data = cursor.fetchone()
        
        layover_text = ""
        if ticket_data and ticket_data.get('flight2_id'):
            q2 = """
            SELECT fj.departure_time, fj.arrival_time, r.destination_iata, a2.city as dst_city
            FROM flight_journey fj
            JOIN routes r ON fj.route_id = r.route_id
            JOIN airports a2 ON r.destination_iata = a2.iata_code
            WHERE fj.flight_id = %s
            """
            cursor.execute(q2, (ticket_data['flight2_id'],))
            f2_data = cursor.fetchone()
            if f2_data:
                layover_text = f"\n*** LAYOVER AT: {ticket_data['dst_city']} ({ticket_data['destination_iata']}) ***\nTo:              {f2_data['dst_city']} ({f2_data['destination_iata']}) - {f2_data['arrival_time']}"
        
        cursor.close()
        conn.close()
        
        if not ticket_data:
            return None
            
        ticket_content = f"""
====================================================
                  BOARDING PASS
====================================================
BOOKING ID:      {ticket_data['booking_id']}
PASSENGER NAME:  {ticket_data['passenger_name'].upper()}

FLIGHT DETAILS
----------------------------------------------------
Date:            {ticket_data['date']}
Aircraft:        {ticket_data['aircraft_model']}
From:            {ticket_data['src_city']} ({ticket_data['source_iata']}) - {ticket_data['departure_time']}
To:              {ticket_data['dst_city']} ({ticket_data['destination_iata']}) - {ticket_data['arrival_time']}{layover_text}

SEAT INFORMATION
----------------------------------------------------
Seat Number:     {ticket_data['seat_number']}
Total Price:     ${ticket_data['price']}

Thank you for choosing Intelligent Flight Simulation!
====================================================
        """
        
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        filename = f"ticket_BN_{booking_id}.txt"
        file_path = os.path.join(root_dir, filename)
        
        with open(file_path, "w") as f:
            f.write(ticket_content)
            
        return filename
