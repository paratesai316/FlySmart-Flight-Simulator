from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, session
import os
import sys
import datetime

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))
import config
from services.FlightSearchService import FlightSearchService
from services.BookingService import BookingService
import mysql.connector

root_dir = os.path.dirname(os.path.abspath(__file__))
template_dir = os.path.join(root_dir, 'src', 'ui', 'templates')
static_dir = os.path.join(root_dir, 'src', 'ui', 'static')

app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
app.secret_key = config.SECRET_KEY

def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        port=config.DB_PORT
    )

@app.before_request
def clear_admin_session():
    # If navigating to any non-admin and non-static page, securely destroy the admin session
    if not request.path.startswith('/admin') and not request.path.startswith('/static'):
        session.pop('admin_logged_in', None)

@app.route('/')
def index():
    airports = FlightSearchService.get_all_airports()
    today = datetime.date.today().strftime('%Y-%m-%d')
    return render_template('index.html', airports=airports, today=today)

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        source = request.form.get('source')
        dest = request.form.get('dest')
        date = request.form.get('date')
        sort_by = request.form.get('sort_by', 'cost')
        time_filter = request.form.get('time_filter', 'any')
        
        flights = FlightSearchService.search_flights(source, dest, date, sort_by, time_filter)
        
        return render_template('results.html', flights=flights, search_params={
            "source": source, "dest": dest, "date": date, "sort_by": sort_by, "time_filter": time_filter
        })
    return render_template('results.html', flights=[], search_params={})

@app.route('/seats/<int:flight_id>')
def seats(flight_id):
    f2 = request.args.get('f2', '')
    seat_data = BookingService.get_seat_map(flight_id)
    if not seat_data:
        return "Flight not found", 404
        
    return render_template('seats.html', flight_id=flight_id, f2=f2, seat_data=seat_data)

@app.route('/book', methods=['POST'])
def book():
    flight_id = request.form.get('flight_id')
    flight2_id = request.form.get('flight2_id')
    passenger_name = request.form.get('passenger_name')
    email = request.form.get('email', '')
    phone = request.form.get('phone', '')
    seat_number = request.form.get('seat_number')
    
    if not passenger_name or not seat_number or not email:
        return "Missing details", 400
        
    result = BookingService.book_seat(flight_id, passenger_name, email, phone, seat_number, flight2_id)
    
    if result['success']:
        ticket_file = result['ticket_file']
        return render_template('confirmation.html', result=result, ticket_file=ticket_file)
    else:
        return render_template('error.html', message=result['message'])

@app.route('/download/<filename>')
def download_ticket(filename):
    file_path = os.path.join(root_dir, filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    return "File not found", 404

@app.route('/tracker')
def tracker():
    return render_template('tracker.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        if password == config.ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template('admin_login.html', error="Invalid Password")
    return render_template('admin_login.html', error=None)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
    SELECT 
        p.passenger_id, p.passenger_name, p.email, p.phone,
        COUNT(b.booking_id) as total_bookings
    FROM passengers p
    LEFT JOIN bookings b ON p.passenger_id = b.passenger_id
    GROUP BY p.passenger_id
    ORDER BY p.passenger_id DESC
    """)
    passengers = cursor.fetchall()
    
    selected_pid = request.args.get('pid')
    passenger_bookings = []
    
    if selected_pid:
        cursor.execute("""
        SELECT 
            b.booking_id, b.seat_number, b.price,
            fj.date, r.source_iata, r.destination_iata
        FROM bookings b
        JOIN flight_journey fj ON b.flight_id = fj.flight_id
        JOIN routes r ON fj.route_id = r.route_id
        WHERE b.passenger_id = %s
        ORDER BY b.booking_id DESC
        """, (selected_pid,))
        passenger_bookings = cursor.fetchall()
        
    cursor.close()
    conn.close()
    
    return render_template('admin.html', passengers=passengers, pid=selected_pid, bookings=passenger_bookings)

@app.route('/admin/passenger/<int:pid>/update', methods=['POST'])
def update_passenger(pid):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
        
    name = request.form.get('passenger_name')
    email = request.form.get('email', '')
    phone = request.form.get('phone', '')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE passengers SET passenger_name = %s, email = %s, phone = %s WHERE passenger_id = %s",
        (name, email, phone, pid)
    )
    conn.commit()
    cursor.close()
    conn.close()
    return redirect('/admin?pid=' + str(pid))

@app.route('/admin/passenger/<int:pid>/delete', methods=['POST'])
def delete_passenger(pid):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM passengers WHERE passenger_id = %s", (pid,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect('/admin')

@app.route('/admin/booking/<int:bid>/delete', methods=['POST'])
def delete_booking(bid):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
        
    pid = request.form.get('pid', '')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bookings WHERE booking_id = %s", (bid,))
    conn.commit()
    cursor.close()
    conn.close()
    if pid:
        return redirect('/admin?pid=' + str(pid))
    return redirect('/admin')

@app.route('/api/active-flights')
def active_flights():
    """
    Returns flights that are currently in the air to simulate Live Tracking.
    Calculates progress percentage using actual current system time.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    today = datetime.date.today()
    now_time = datetime.datetime.now().time()
    now_str = now_time.strftime('%H:%M:%S')
    
    query = """
    SELECT 
        fj.flight_id, fj.departure_time, fj.arrival_time, 
        r.source_iata, r.destination_iata,
        a1.latitude as src_lat, a1.longitude as src_lon,
        a2.latitude as dst_lat, a2.longitude as dst_lon
    FROM flight_journey fj
    JOIN routes r ON fj.route_id = r.route_id
    JOIN airports a1 ON r.source_iata = a1.iata_code
    JOIN airports a2 ON r.destination_iata = a2.iata_code
    WHERE fj.date = %s 
      AND fj.departure_time <= CAST(%s AS TIME) 
      AND fj.arrival_time >= CAST(%s AS TIME)
      AND (
          r.source_iata IN (SELECT iata_code FROM (SELECT source_iata as iata_code FROM routes GROUP BY source_iata ORDER BY COUNT(*) DESC LIMIT 40) as top_ap)
          OR 
          r.destination_iata IN (SELECT iata_code FROM (SELECT source_iata as iata_code FROM routes GROUP BY source_iata ORDER BY COUNT(*) DESC LIMIT 40) as top_ap2)
      )"""
    
    cursor.execute(query, (today, now_str, now_str))
    active = cursor.fetchall()
    cursor.close()
    conn.close()
    
    current_dt = datetime.datetime.combine(today, now_time)
    
    for f in active:
        dep_parts = str(f['departure_time']).split(':')
        arr_parts = str(f['arrival_time']).split(':')
        
        dep_dt = datetime.datetime.combine(today, datetime.time(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2])))
        arr_dt = datetime.datetime.combine(today, datetime.time(int(arr_parts[0]), int(arr_parts[1]), int(arr_parts[2])))
        
        total_duration = (arr_dt - dep_dt).total_seconds()
        elapsed = (current_dt - dep_dt).total_seconds()
        
        if total_duration > 0:
            progress = max(0.0, min(1.0, elapsed / total_duration))
        else:
            progress = 1.0
            
        f['progress'] = progress
        
        lat1, lon1 = f['src_lat'], f['src_lon']
        lat2, lon2 = f['dst_lat'], f['dst_lon']
        
        cur_lat = lat1 + (lat2 - lat1) * progress
        cur_lon = lon1 + (lon2 - lon1) * progress
        
        f['current_lat'] = cur_lat
        f['current_lon'] = cur_lon
        
        f['departure_time'] = str(f['departure_time'])
        f['arrival_time'] = str(f['arrival_time'])
        
    return jsonify(active)

@app.route('/api/route-flights')
def route_flights():
    """
    Returns structured journey data (Direct + 1-Stop) with full coordinate info
    for the flight visualizer. Each journey contains legs with airport coordinates.
    """
    source = request.args.get('source')
    dest = request.args.get('dest')
    date = request.args.get('date')
    
    if not source or not dest:
        return jsonify([])
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    journeys = []
    
    # Direct flights
    direct_query = """
    SELECT 
        fj.flight_id, fj.departure_time, fj.arrival_time,
        r.source_iata, r.destination_iata,
        a1.city as src_city, a2.city as dst_city,
        a1.latitude as src_lat, a1.longitude as src_lon,
        a2.latitude as dst_lat, a2.longitude as dst_lon,
        calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude) as distance,
        calculate_price(calculate_distance(a1.latitude, a1.longitude, a2.latitude, a2.longitude)) as price
    FROM flight_journey fj
    JOIN routes r ON fj.route_id = r.route_id
    JOIN airports a1 ON r.source_iata = a1.iata_code
    JOIN airports a2 ON r.destination_iata = a2.iata_code
    WHERE r.source_iata = %s AND r.destination_iata = %s
    ORDER BY fj.departure_time ASC
    """
    
    cursor.execute(direct_query, (source, dest))
    directs = cursor.fetchall()
    
    for d in directs:
        journeys.append({
            'id': f"D-{d['flight_id']}",
            'stops': 'Direct',
            'src': d['source_iata'],
            'dst': d['destination_iata'],
            'src_city': d['src_city'],
            'dst_city': d['dst_city'],
            'price': float(d['price']),
            'distance': float(d['distance']),
            'legs': [{
                'flight_id': d['flight_id'],
                'src_iata': d['source_iata'],
                'dst_iata': d['destination_iata'],
                'dep': str(d['departure_time']),
                'arr': str(d['arrival_time']),
                'src_lat': float(d['src_lat']),
                'src_lon': float(d['src_lon']),
                'dst_lat': float(d['dst_lat']),
                'dst_lon': float(d['dst_lon'])
            }]
        })
    
    # 1-Stop flights
    onestop_query = """
    SELECT 
        fj1.flight_id as f1_id, fj2.flight_id as f2_id,
        fj1.departure_time as dep1, fj1.arrival_time as arr1,
        fj2.departure_time as dep2, fj2.arrival_time as arr2,
        r1.source_iata as src1, r1.destination_iata as dst1,
        r2.source_iata as src2, r2.destination_iata as dst2,
        a1.city as city1, a2.city as city2, a3.city as city3,
        a1.latitude as lat1, a1.longitude as lon1,
        a2.latitude as lat2, a2.longitude as lon2,
        a3.latitude as lat3, a3.longitude as lon3,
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
    WHERE r1.source_iata = %s AND r2.destination_iata = %s
    ORDER BY fj1.departure_time ASC
    LIMIT 50
    """
    
    cursor.execute(onestop_query, (source, dest))
    onestops = cursor.fetchall()
    
    for o in onestops:
        journeys.append({
            'id': f"S-{o['f1_id']}-{o['f2_id']}",
            'stops': '1-Stop',
            'src': o['src1'],
            'dst': o['dst2'],
            'src_city': o['city1'],
            'dst_city': o['city3'],
            'layover_city': o['city2'],
            'layover_iata': o['dst1'],
            'price': float(o['total_price']),
            'distance': float(o['total_distance']),
            'legs': [
                {
                    'flight_id': o['f1_id'],
                    'src_iata': o['src1'],
                    'dst_iata': o['dst1'],
                    'dep': str(o['dep1']),
                    'arr': str(o['arr1']),
                    'src_lat': float(o['lat1']),
                    'src_lon': float(o['lon1']),
                    'dst_lat': float(o['lat2']),
                    'dst_lon': float(o['lon2'])
                },
                {
                    'flight_id': o['f2_id'],
                    'src_iata': o['src2'],
                    'dst_iata': o['dst2'],
                    'dep': str(o['dep2']),
                    'arr': str(o['arr2']),
                    'src_lat': float(o['lat2']),
                    'src_lon': float(o['lon2']),
                    'dst_lat': float(o['lat3']),
                    'dst_lon': float(o['lon3'])
                }
            ]
        })
    
    cursor.close()
    conn.close()
    return jsonify(journeys)


if __name__ == '__main__':
    app.run(debug=config.DEBUG_MODE, host='0.0.0.0', port=5000)
