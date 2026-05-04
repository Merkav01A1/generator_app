import random
import string
from datetime import datetime
from faker import Faker
import psycopg2
import unicodedata
import re
import requests


# =========================
# DB CONFIG
# =========================

DB_CONFIG = {
    "dbname": "bankapp",
    "user": "postgres",
    "password": "1234",
    "host": "localhost",
    "port": 5432
}


# =========================
# COUNTRY CONFIG
# =========================

COUNTRY_CONFIG = {
    "PL": {"faker": "pl_PL", "weight": 4},
    "DE": {"faker": "de_DE", "weight": 3},
    "SE": {"faker": "sv_SE", "weight": 2},
    "DK": {"faker": "da_DK", "weight": 1},
}

COUNTRY_NAME_MAP = {
    "PL": "Poland",
    "DE": "Germany",
    "SE": "Sweden",
    "DK": "Denmark",
}

fake_map = {c: Faker(cfg["faker"]) for c, cfg in COUNTRY_CONFIG.items()}
COUNTRIES = list(COUNTRY_CONFIG.keys())


# =========================
# HELPERS
# =========================

def pick_country():
    weights = [COUNTRY_CONFIG[c]["weight"] for c in COUNTRIES]
    return random.choices(COUNTRIES, weights=weights, k=1)[0]


def get_fake(country):
    return fake_map[country]


# =========================
# USERNAME + PASSWORD
# =========================

def generate_username(first, last):
    def normalize(text):
        text = unicodedata.normalize("NFKD", text)
        return "".join(c for c in text if not unicodedata.combining(c))

    def clean(text):
        text = normalize(text)
        text = re.sub(r"[^a-zA-Z0-9]", "", text)
        return text.lower()

    f = clean(first)
    l = clean(last)
    sep = random.choice([".", "_", "-"])

    return f"{f}{sep}{l}" if random.choice([True, False]) else f"{l}{sep}{f}"


def generate_password(first, last):
    words = [
        "forest", "river", "coffee", "shadow", "winter",
        "silver", "orange", "dragon", "pixel", "storm",
        "cloud", "mirror", "stone", "night", "ember",
        "wolf", "mountain", "thunder", "galaxy", "sunset",
        "ocean", "leaf", "flame", "rain", "star",
        "sky", "field", "breeze", "wave", "dawn", "dusk",
        "ABC", "123", "xyz", "789", "alpha", "beta", "gamma",
    ]

    styles = [
        lambda: "".join(random.choice(string.ascii_letters + string.digits + "!#$&*") for _ in range(10)),
        lambda: f"{first.lower()}{random.randint(1000,9999)}",
        lambda: f"{last.lower()}{random.randint(1000,9999)}",
        lambda: f"{random.choice(words)}{random.choice(words)}{random.randint(10,99)}{random.choice('!#$')}",
        lambda: f"{random.choice(words)}{random.randint(10,99)}{random.choice('!#$')}",
    ]

    return random.choice(styles)()


def generate_registration_date():
    return (datetime.now()).strftime("%Y-%m-%d %H:%M:%S.%f")


# =========================
# CITY AUTO‑INSERT (Open‑Meteo)
# =========================

def ensure_city_exists(conn, city_name, country_name):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id
            FROM locations
            WHERE name = %s
              AND country = %s
            LIMIT 1
        """, (city_name, country_name))

        row = cur.fetchone()

        if row:
            return row[0]

    url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        f"?name={city_name}&count=10&language=en&format=json"
    )

    r = requests.get(url).json()

    if "results" not in r:
        raise ValueError(f"City '{city_name}' not found in Open-Meteo")

    filtered = [
        x for x in r["results"]
        if x.get("country") == country_name
    ]

    if not filtered:
        raise ValueError(
            f"City '{city_name}' exists in Faker for {country_name}, "
            f"but not in Open-Meteo"
        )

    data = filtered[0]

    name = data.get("name")
    region = data.get("admin1") or ""
    population = data.get("population") or 0
    city_status = "N"
    country = data.get("country")

    with conn.cursor() as cur:

        cur.execute("""
            INSERT INTO locations (
                name,
                region,
                country,
                population,
                city_status
            )
            VALUES (%s,%s,%s,%s,%s)
            RETURNING id
        """, (
            name,
            region,
            country,
            population,
            city_status
        ))

        row_id = cur.fetchone()[0]

        conn.commit()

        return row_id


# =========================
# OCCUPATION RESOLVER
# =========================

def resolve_occupation(conn, city_id, gender, age):
    with conn.cursor() as cur:

        cur.execute("""
            SELECT population, city_status
            FROM locations
            WHERE id = %s
        """, (city_id,))
        row = cur.fetchone()
        if not row:
            return None, None

        population, city_status = row

        if population < 100000:
            city_size = "S"
        elif population < 300000:
            city_size = "M"
        else:
            city_size = "L"

        cur.execute("""
            SELECT id, name, city_status, city_size
            FROM occupations
            WHERE (gender = %s OR gender = 'N')
              AND %s BETWEEN age_min AND age_max
        """, (gender, age))

        occupations = cur.fetchall()
        if not occupations:
            return None, None

        filtered = []

        for occ_id, occ_name, occ_status, occ_size in occupations:

            allowed_sizes = {
                "S": ("S", "N"),
                "M": ("M", "N"),
                "L": ("L", "M", "N"),
            }

            size_ok = occ_size in allowed_sizes[city_size]

            if occ_status == "B":
                status_ok = (city_status in ("B", "C") or city_size == "L")
            elif occ_status == "N":
                status_ok = True
            else:
                status_ok = (occ_status == city_status)

            if size_ok and status_ok:
                filtered.append((occ_id, occ_name))

        if not filtered:
            return None, None

        return random.choice(filtered)


# =========================
# CITY RESOLVER
# =========================

COUNTRY_DB_MAP = {"DK": "Denmark"}

def resolve_city(conn, country):
    if country == "DK":
        db_country = COUNTRY_DB_MAP[country]
        with conn.cursor() as cur:
            cur.execute("""
                SELECT name
                FROM locations
                WHERE country = %s
                ORDER BY random()
                LIMIT 1
            """, (db_country,))
            row = cur.fetchone()
        return row[0] if row else "København"

    return get_fake(country).city()


# =========================
# USER GENERATOR
# =========================

def generate_user(conn):
    gender = random.choice(["M", "F"])
    country = pick_country()
    fake = get_fake(country)

    first_name = fake.first_name_male() if gender == "M" else fake.first_name_female()
    last_name = fake.last_name()

    username = generate_username(first_name, last_name)
    password = generate_password(first_name, last_name)

    city = resolve_city(conn, country)
    country_full = COUNTRY_NAME_MAP[country]

    # user is ALWAYS returned — even if invalid
    user = {
        "username": username,
        "password": password,
        "balance": 0.0,
        "first_name": first_name,
        "last_name": last_name,
        "gender": gender,
        "age": random.randint(18, 99),
        "occupation_id": None,
        "occupation_name": None,
        "location_id": None,
        "city": city,
        "country": country,
        "registration_date": generate_registration_date(),
    }

    # validate city
    try:
        location_id = ensure_city_exists(conn, city, country_full)
        user["location_id"] = location_id
    except Exception:
        return user  # invalid user, but still returned for display

    # validate occupation
    occ_id, occ_name = resolve_occupation(conn, location_id, gender, user["age"])
    if occ_id is None:
        return user  # invalid user

    user["occupation_id"] = occ_id
    user["occupation_name"] = occ_name

    return user


# =========================
# INSERT USER
# =========================

def insert_user(conn, user):
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO users (
                username,
                password,
                balance,
                first_name,
                last_name,
                gender,
                age,
                occupation_id,
                location_id,
                registration_date
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            user["username"],
            user["password"],
            user["balance"],
            user["first_name"],
            user["last_name"],
            user["gender"],
            user["age"],
            user["occupation_id"],
            user["location_id"],
            user["registration_date"],
        ))

    conn.commit()


# =========================
# MAIN
# =========================

def main():
    conn = psycopg2.connect(**DB_CONFIG)

    user = generate_user(conn)

    print("\n=== GENERATED USER ===")
    for k, v in user.items():
        print(f"{k:18}: {v}")

    # check validity
    if user["location_id"] is None or user["occupation_id"] is None:
        print("\n❌ USER INVALID — nie udało się wygenerować poprawnego użytkownika.")
        conn.close()
        return

    try:
        insert_user(conn, user)
        print("\nINSERTED:", user["username"])
    except Exception as e:
        print("\n❌ USER NOT INSERTED")
        print("Reason:", e)

    conn.close()


if __name__ == "__main__":
    main()
