# Intelligent Flight Database Management and Simulation System

This is a complete offline Flight simulation system powered by Python (Flask) and MySQL. It features SQL-based searching (Direct / 1-stop routes), SQL dynamic pricing and flight durations, dynamic seat reservations, a real-time simulated flight tracker, and a beautiful UI.

## File Structure

- `data/` : OpenFlights standard CSV files (Airports, Routes) and dynamically generated dummy Aircrafts/Seats.
- `sql/schema.sql` : The SQL tables, definitions, constraints, and Haversine computational functions.
- `src/config.py` : Master config (Modify your MySQL credentials here!).
- `src/db/db_init.py` : Script to programmatically execute the `schema.sql`.
- `src/db/CSVLoader.py` : Script using `pandas` to ingest `airports.csv` and `routes.csv` into MySQL.
- `src/db/FlightGenerator.py` : Generates the repetitive simulated 24h flight journey schedule.
- `Main.py` : The Flask Web Server.

## Installation & Setup Instructions

### 1. Database Setup

You must have a MySQL Server installed and running.
Open `src/config.py` and input your **MySQL Password** and **User** under the Database Configuration section.

```python
DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = "your_mysql_password"
```

### 2. Python Environment Setup

Open your terminal inside the `flight-system` folder and install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Initialize SQL Schema & Load Data

Execute the following scripts carefully in sequential order to seed the offline system perfectly:

1. **Initialize the Schema**

```bash
python src/db/db_init.py
```

2. **Load Airports, Routes, Aircrafts, and Seats**
*(This uses pandas to quickly parse through thousands of data rows.)*

```bash
python src/db/CSVLoader.py
```

3. **Generate Flight Journeys**
*(This generates departures, prices, and limits using pure logic against distances.)*

```bash
python src/db/FlightGenerator.py
```

### 4. Run the Interface

Once the data is seeded completely offline, you can start the UI server:

```bash
python Main.py
```

Open a web browser and navigate to **`http://localhost:5000`**.

## Features Implemented

- **Completely Offline Capability**: Runs locally utilizing Python and MySQL.
- **Flight Searching**: Supports direct and 1-stop connections seamlessly. Complex SQL `JOIN`s resolve distances and pricing. Fully integrates with the interactive tracker.
- **Database-Level Computing**: **`calculate_distance`** (Haversine Formula) and **`calculate_price`** dynamic costing are computed directly inside MySQL using custom SQL functions.
- **Admin Dashboard**: Comprehensive control panel to view registered passengers, manage records (Edit/Delete), and cancel specific bookings. Uses a modern stacked layout and glassmorphic modals.
- **Dynamic Seat Reservations**: Seat selection grids are mapped from database constraints, preventing double-bookings with full data integrity.
- **Auto-Generated Tickets**: Generates downloadable .txt boarding passes upon successful booking completion.
- **Live Flight Visualizer**: Advanced interactive tracking utilizing **Leaflet.js** and CartoDB whitescale maps.
  - Features an intuitive left-panel flight selector displaying Direct/1-Stop legs.
  - Interactive **24-hour timeline slider** to scrub through flight departure, progress, and arrival times.
  - Animated plane interpolations along route lines mapping exact coordinate projections.
