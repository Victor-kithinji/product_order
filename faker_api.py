import requests
import pandas as pd
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import random
import os
from dotenv import load_dotenv

load_dotenv()

FAKER_BASE = "https://fakerapi.it/api/v2"
CITIES = ["Nairobi", "Mombasa", "Kisumu", "Eldoret", "Nakuru"]
api_key = os.getenv("OPENWEATHER_API_KEY")

def generate_id(prefix, length=4):
    return f"{prefix}{random.randint(10**(length-1), 10**length - 1)}"

def parse_price(price_str):
    clean_str = price_str.replace("KSh", "").replace(",", "").strip()
    if "-" in clean_str:
        parts = [p.strip() for p in clean_str.split("-")]
        nums = [float(p) for p in parts if p]
        return sum(nums) / len(nums)
    
    return float(clean_str)

def safe_discount(initial_price, price):
    ip = parse_price(initial_price)
    cp = parse_price(price)
    if ip > 0:
        return round(((ip - cp) / ip) * 100, 0)
    return 0


# -------------------------
# 1. Products Table
# -------------------------
def jumia_scrape(max_pages=10):
    products = []
    headers = {'User-Agent': 'Mozilla/5.0'}

    for page in range(1, max_pages + 1):
        url = f"https://www.jumia.co.ke/groceries/?page={page}"
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        items = soup.find_all('article', class_='prd')
        for item in items:
            name_tag = item.find('h3', class_='name')
            if not name_tag or not name_tag.text.strip():
                continue
            name = name_tag.text.strip()
            price_tag = item.find('div', class_='prc')
            price = price_tag.text.strip() if price_tag else '0'
            discount_tag = item.find('div', class_='.bdg._dsct')
            discount = discount_tag.text.strip() if discount_tag else '0'
            initial_price_tag = item.find('div', class_='old')
            initial_price = initial_price_tag.text.strip() if initial_price_tag else '0'

            products.append({
                "product_id": generate_id("P"),
                "product_name": name,
                "price": parse_price(price),
                "discount": safe_discount(initial_price, price),
                "initial_price": parse_price(initial_price),
            })

    return pd.DataFrame(products)

# -------------------------
# 2. Customers Table
# -------------------------
def get_mock_customers(quantity=200, locale="en_US"):
    url = f"{FAKER_BASE}/persons?_quantity={quantity}&_locale={locale}"
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    data = r.json().get("data", [])
    customers = []
    for i, d in enumerate(data):
        firstname = d.get("firstname") or ""
        lastname = d.get("lastname") or ""
        email = d.get("email") or f"user{i}@example.com"
        phone = d.get("phone") or ""
        addr = d.get("address") or {}
        street = addr.get("street") if isinstance(addr, dict) else ""
        city = random.choice(CITIES)
        customers.append({
            "customer_id": generate_id("C"),
            "customer_name": f"{firstname} {lastname}".strip() or f"Customer {i+1}",
            "email": email,
            "phone": phone,
            "street": street,
            "city": city,
            "country": "Kenya"
        })
    return pd.DataFrame(customers)

# -------------------------
# 3. Orders Table
# -------------------------
def create_orders(customers_df, products_df, n_orders=1000):
    orders = []
    today = datetime.now().date()
    for _ in range(n_orders):
        customer = customers_df.sample(1).iloc[0]
        product = products_df.sample(1).iloc[0]
        qty = random.randint(1, 10)
        order_date = today - timedelta(days=random.randint(0, 29))
        delivery_time = random.randint(20, 180)  # minutes
        delivered_on_time = random.choice([True, False])
        cancelled = random.choice([False, False, True])  # bias towards False

        orders.append({
            "order_id": generate_id("O"),
            "customer_id": customer["customer_id"],
            "product_id": product["product_id"],
            "city": customer["city"],
            "order_date": order_date.isoformat(),
            "quantity": qty,
            "delivery_time_minutes": delivery_time,
            "delivered_on_time_flag": delivered_on_time,
            "cancelled_flag": cancelled
        })
    return pd.DataFrame(orders)

# -------------------------
# 4. Weather Table
# -------------------------
def fetch_weather_all(api_key):
    forecasts = []
    for city in CITIES:
        url = f"http://api.openweathermap.org/data/2.5/forecast?q={city}&appid={api_key}&units=metric"
        response = requests.get(url)
        data = response.json()

        if "list" not in data:
            continue

        for entry in data["list"]:
            precipitation = entry.get("rain", {}).get("3h", 0)
            wind_speed = entry["wind"]["speed"]
            forecasts.append({
                "weather_id": generate_id("W"),
                "city": city,
                "datetime": entry["dt_txt"],
                "temperature": entry["main"]["temp"],
                "humidity": entry["main"]["humidity"],
                "precipitation_mm": precipitation,
                "wind_speed_m_s": wind_speed,
                "weather_condition": entry["weather"][0]["description"]
            })
    return pd.DataFrame(forecasts)

# -------------------------
# MAIN SCRIPT
# -------------------------
if __name__ == "__main__":
    products_df = jumia_scrape(max_pages=3)
    products_df.to_csv("products.csv", index=False)

    customers_df = get_mock_customers(quantity=200, locale="en_US")
    customers_df.to_csv("customers.csv", index=False)

    orders_df = create_orders(customers_df, products_df, n_orders=1000)
    orders_df.to_csv("orders.csv", index=False)

    weather_df = fetch_weather_all(api_key)
    weather_df.to_csv("weather.csv", index=False)
