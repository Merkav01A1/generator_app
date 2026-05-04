# User Data Generator

A lightweight single‑file script for generating test users and inserting them into a PostgreSQL database.  
Designed for development environments where quick, random, but structured data is needed.

---

## Features

- Random country selection with weighted distribution  
- Localized names via Faker (PL/DE/SE/DK)  
- Username and password generation  
- City selection + validation via Open‑Meteo API  
- Automatic insertion of missing cities into `locations`  
- Occupation matching based on age, gender, city size and status  
- Inserts valid users into PostgreSQL  
- Returns invalid users for debugging (missing city or occupation)

---

## Requirements

- Python 3.10+  
- PostgreSQL  
- Required Python packages:
  ```
  pip install faker psycopg2 requests
  ```

---

## Database Tables

The script expects three tables:

### `locations`
- id (PK)  
- name  
- region  
- country  
- population  
- city_status  

### `occupations`
- id (PK)  
- name  
- gender  
- age_min  
- age_max  
- city_status  
- city_size  

### `users`
- id (PK)  
- username  
- password  
- balance  
- first_name  
- last_name  
- gender  
- age  
- occupation_id (FK)  
- location_id (FK)  
- registration_date  

---

## Running

```
python generator.py
```

If the generated user is valid, it will be inserted into the database.  
If not, the script prints the user data and the failure reason.

---

## Example Output

```
=== GENERATED USER ===
username          : mateusz-gaach
password          : mateusz9232
balance           : 0.0
first_name        : Mateusz
last_name         : Gałach
gender            : M
age               : 74
occupation_id     : 118
occupation_name   : Retiree
location_id       : 24
city              : Zielona Góra
country           : PL
registration_date : 2026-05-04 14:46:56.036186

INSERTED: mateusz-gaach
```

---

## Notes

- The script is intentionally simple and contained in a single file.  
- It is intended for development seeding, not production use.  
- City validation depends on Open‑Meteo API availability.