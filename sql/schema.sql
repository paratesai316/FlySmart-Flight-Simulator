CREATE DATABASE IF NOT EXISTS flight_system;
USE flight_system;

CREATE TABLE airports (
    airport_id INT PRIMARY KEY AUTO_INCREMENT,
    iata_code VARCHAR(10) UNIQUE NOT NULL,
    name VARCHAR(255),
    city VARCHAR(255),
    country VARCHAR(255),
    latitude FLOAT,
    longitude FLOAT
);

CREATE TABLE routes (
    route_id INT PRIMARY KEY AUTO_INCREMENT,
    source_iata VARCHAR(10),
    destination_iata VARCHAR(10),
    FOREIGN KEY (source_iata) REFERENCES airports(iata_code) ON DELETE CASCADE,
    FOREIGN KEY (destination_iata) REFERENCES airports(iata_code) ON DELETE CASCADE
);

CREATE TABLE aircraft (
    aircraft_id INT PRIMARY KEY AUTO_INCREMENT,
    aircraft_model VARCHAR(100),
    total_seats INT,
    layout VARCHAR(50)
);

CREATE TABLE seats (
    seat_id INT PRIMARY KEY AUTO_INCREMENT,
    aircraft_id INT,
    seat_number VARCHAR(10),
    FOREIGN KEY (aircraft_id) REFERENCES aircraft(aircraft_id) ON DELETE CASCADE
);

CREATE TABLE flight_journey (
    flight_id INT PRIMARY KEY AUTO_INCREMENT,
    route_id INT,
    aircraft_id INT,
    departure_time TIME,
    arrival_time TIME,
    date DATE,
    FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE,
    FOREIGN KEY (aircraft_id) REFERENCES aircraft(aircraft_id) ON DELETE CASCADE
);

CREATE TABLE passengers (
    passenger_id INT PRIMARY KEY AUTO_INCREMENT,
    passenger_name VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50)
);

CREATE TABLE bookings (
    booking_id INT PRIMARY KEY AUTO_INCREMENT,
    flight_id INT,
    passenger_id INT,
    seat_number VARCHAR(10),
    price DECIMAL(10, 2),
    FOREIGN KEY (flight_id) REFERENCES flight_journey(flight_id) ON DELETE CASCADE,
    FOREIGN KEY (passenger_id) REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    UNIQUE KEY unique_seat_booking (flight_id, seat_number)
);

DELIMITER //

CREATE FUNCTION calculate_distance(lat1 FLOAT, lon1 FLOAT, lat2 FLOAT, lon2 FLOAT)
RETURNS FLOAT
DETERMINISTIC
BEGIN
    DECLARE dist FLOAT;
    DECLARE dot_prod FLOAT;
    SET dot_prod = COS(RADIANS(lat1)) * COS(RADIANS(lat2)) * COS(RADIANS(lon2) - RADIANS(lon1)) + SIN(RADIANS(lat1)) * SIN(RADIANS(lat2));
    IF dot_prod > 1.0 THEN
        SET dot_prod = 1.0;
    ELSEIF dot_prod < -1.0 THEN
        SET dot_prod = -1.0;
    END IF;
    
    SET dist = 6371.0 * ACOS(dot_prod);
    RETURN dist;
END //

CREATE FUNCTION calculate_price(distance FLOAT)
RETURNS DECIMAL(10, 2)
DETERMINISTIC
BEGIN
    IF distance < 1000 THEN
        RETURN 100.00;
    ELSEIF distance < 2000 THEN
        RETURN 150.00;
    ELSEIF distance < 5000 THEN
        RETURN 250.00;
    ELSEIF distance < 10000 THEN
        RETURN 400.00;
    ELSE
        RETURN 600.00;
    END IF;
END //

DELIMITER ;
