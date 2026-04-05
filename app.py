"""
Travel Planner – ML-based Smart Itinerary Suggestion Service
=============================================================
Uses NumPy, Pandas, and Scikit-learn to analyze historical trip data
and suggest optimized itineraries with real places, activities,
detailed food plans, and distance-based transport/fuel costs.
"""

import os
import json
import logging
import random
from flask import Flask, request, jsonify
from flask_cors import CORS
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.cluster import KMeans
from sklearn.model_selection import cross_val_score
import mysql.connector
from datetime import datetime

import places_knowledge as pk
import google_maps_service as gmaps

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASS", ""),
    "database": os.getenv("DB_NAME", "travel_planner"),
    "connection_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "3")),
}


def _is_truthy(value):
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


ML_API_KEY = (os.getenv("ML_API_KEY", "") or "").strip()
ML_DEBUG = _is_truthy(os.getenv("ML_DEBUG", "false"))
ML_HOST = (os.getenv("ML_HOST", "0.0.0.0") or "0.0.0.0").strip()
ML_PORT = int(os.getenv("ML_PORT", "5001"))

_ml_allowed_origins_raw = (os.getenv("ML_ALLOWED_ORIGINS", "*") or "*").strip()
if _ml_allowed_origins_raw == "*":
    _ml_allowed_origins = "*"
else:
    _ml_allowed_origins = [
        origin.strip() for origin in _ml_allowed_origins_raw.split(",") if origin.strip()
    ]

app = Flask(__name__)
CORS(app, resources={r"/api/ml/*": {"origins": _ml_allowed_origins}})

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@app.before_request
def verify_ml_api_key():
    if not request.path.startswith("/api/ml/"):
        return None

    # Health is intentionally public for monitoring.
    if request.path == "/api/ml/health":
        return None

    if not ML_API_KEY:
        return None

    incoming_key = (request.headers.get("X-ML-API-KEY") or "").strip()
    if incoming_key != ML_API_KEY:
        return jsonify({"success": False, "error": "Unauthorized ML API request"}), 401

    return None

# ---------------------------------------------------------------------------
# Database helper
# ---------------------------------------------------------------------------

def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def fetch_dataframe(query, params=None):
    """Execute a query and return a Pandas DataFrame."""
    conn = get_db()
    try:
        df = pd.read_sql(query, conn, params=params)
        return df
    finally:
        conn.close()

# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------

def load_trip_data():
    """Load and merge all trip-related data into a single DataFrame."""
    trips_df = fetch_dataframe("""
        SELECT t.id as trip_id, t.trip_name, t.total_days, t.total_nights,
               t.group_size, t.status, t.pickup_point, t.start_date, t.end_date
        FROM trips t
        WHERE t.status = 'completed'
    """)

    if trips_df.empty:
        return pd.DataFrame()

    expenses_df = fetch_dataframe("""
        SELECT trip_id, hotel_cost, fuel_cost, driver_allowance, food_cost,
               entry_ticket_cost, misc_cost, toll_fee, permit_charges,
               interstate_tax, acting_driver_allowance, parking_charges,
               police_checkpost_fee, total_expense
        FROM expenses
    """)

    payments_df = fetch_dataframe("""
        SELECT trip_id, total_package_cost, amount_received
        FROM payments
    """)

    accommodation_df = fetch_dataframe("""
        SELECT trip_id,
               COUNT(*) as num_hotels,
               SUM(charge_amount) as total_accommodation_cost,
               GROUP_CONCAT(DISTINCT hotel_name SEPARATOR ', ') as hotels_used
        FROM accommodation
        GROUP BY trip_id
    """)

    places_df = fetch_dataframe("""
        SELECT trip_id,
               COUNT(*) as num_places,
               SUM(entry_ticket_cost) as places_ticket_cost,
               GROUP_CONCAT(DISTINCT place_name SEPARATOR ', ') as places_visited
        FROM itinerary_places
        GROUP BY trip_id
    """)

    food_df = fetch_dataframe("""
        SELECT trip_id,
               COUNT(*) as num_meals
        FROM food_plans
        GROUP BY trip_id
    """)

    # Merge all
    df = trips_df
    for extra_df in [expenses_df, payments_df, accommodation_df, places_df, food_df]:
        if not extra_df.empty:
            df = df.merge(extra_df, on="trip_id", how="left")

    # Extract destination from trip_name
    df["destination"] = df["trip_name"].apply(extract_destination)

    # Compute profit metrics
    df["total_expense"] = pd.to_numeric(df.get("total_expense", 0), errors="coerce").fillna(0)
    df["total_package_cost"] = pd.to_numeric(df.get("total_package_cost", 0), errors="coerce").fillna(0)
    df["amount_received"] = pd.to_numeric(df.get("amount_received", 0), errors="coerce").fillna(0)
    df["profit"] = df["amount_received"] - df["total_expense"]
    df["profit_margin_pct"] = np.where(
        df["amount_received"] > 0,
        (df["profit"] / df["amount_received"]) * 100,
        0
    )
    df["cost_per_person_per_day"] = np.where(
        (df["group_size"] > 0) & (df["total_days"] > 0),
        df["total_expense"] / (df["group_size"] * df["total_days"]),
        0
    )
    df["revenue_per_person"] = np.where(
        df["group_size"] > 0,
        df["total_package_cost"] / df["group_size"],
        0
    )

    # Fill NaN
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    df[numeric_cols] = df[numeric_cols].fillna(0)

    return df


def extract_destination(trip_name):
    """Extract destination keyword from trip name."""
    if not isinstance(trip_name, str):
        return "Unknown"
    name = trip_name.lower()
    destinations = {
        "vagamon": "Vagamon",
        "munnar": "Munnar",
        "ooty": "Ooty",
        "kodai": "Kodaikanal",
        "wayanad": "Wayanad",
        "goa": "Goa",
        "alleppey": "Alleppey",
        "alappuzha": "Alleppey",
        "coorg": "Coorg",
        "mysore": "Mysore",
        "mysuru": "Mysore",
        "bangalore": "Bangalore",
        "bengaluru": "Bangalore",
        "pondicherry": "Pondicherry",
        "puducherry": "Pondicherry",
        "chikmagalur": "Chikmagalur",
        "hampi": "Hampi",
        "kochi": "Kochi",
        "thekkady": "Thekkady",
        "kovalam": "Kovalam",
        "varkala": "Varkala",
        "kumarakom": "Kumarakom",
        "yercaud": "Yercaud",
        "coimbatore": "Coimbatore",
    }
    for keyword, dest in destinations.items():
        if keyword in name:
            return dest
    return "Other"


def load_places_catalog():
    """Get catalog of all known places from past trips."""
    return fetch_dataframe("""
        SELECT ip.place_name,
               ip.entry_ticket_cost,
               ip.entry_ticket_required,
               ip.day_number,
               t.trip_name,
               t.total_days,
               t.group_size
        FROM itinerary_places ip
        JOIN trips t ON t.id = ip.trip_id
        WHERE t.status = 'completed'
        ORDER BY ip.place_name
    """)


def load_food_plans():
    """Load food plan data with meal types and costs per destination."""
    return fetch_dataframe("""
        SELECT fp.trip_id, fp.day_number, fp.meal_type,
               fp.meal_description, fp.expense_amount, fp.location,
               t.trip_name, t.group_size
        FROM food_plans fp
        JOIN trips t ON t.id = fp.trip_id
        WHERE t.status = 'completed'
        ORDER BY fp.trip_id, fp.day_number
    """)


def load_accommodation_data():
    """Load accommodation data with per-night costs."""
    return fetch_dataframe("""
        SELECT a.trip_id, a.hotel_name, a.check_in, a.check_out,
               a.charge_amount, a.room_type, a.rooms_count,
               t.trip_name, t.group_size, t.total_nights
        FROM accommodation a
        JOIN trips t ON t.id = a.trip_id
        WHERE t.status = 'completed'
        ORDER BY a.trip_id
    """)


# ---------------------------------------------------------------------------
# ML Models
# ---------------------------------------------------------------------------

class TripCostPredictor:
    """Predicts total trip cost and optimal pricing using Gradient Boosting."""

    def __init__(self):
        self.cost_model = GradientBoostingRegressor(
            n_estimators=100, max_depth=4, learning_rate=0.1, random_state=42
        )
        self.price_model = GradientBoostingRegressor(
            n_estimators=100, max_depth=4, learning_rate=0.1, random_state=42
        )
        self.label_encoder = LabelEncoder()
        self.scaler = StandardScaler()
        self.is_trained = False
        self.feature_names = []

    def train(self, df):
        if df.empty or len(df) < 5:
            logger.warning("Not enough data to train cost predictor")
            return False

        df = df.copy()
        df["dest_encoded"] = self.label_encoder.fit_transform(df["destination"])

        features = ["total_days", "group_size", "dest_encoded"]
        self.feature_names = features

        X = df[features].values
        y_cost = df["total_expense"].values
        y_price = df["total_package_cost"].values

        X_scaled = self.scaler.fit_transform(X)

        self.cost_model.fit(X_scaled, y_cost)
        cost_scores = cross_val_score(self.cost_model, X_scaled, y_cost, cv=min(5, len(df)), scoring="r2")
        logger.info(f"Cost model CV R2: {cost_scores.mean():.3f} +/- {cost_scores.std():.3f}")

        self.price_model.fit(X_scaled, y_price)
        price_scores = cross_val_score(self.price_model, X_scaled, y_price, cv=min(5, len(df)), scoring="r2")
        logger.info(f"Price model CV R2: {price_scores.mean():.3f} +/- {price_scores.std():.3f}")

        self.is_trained = True
        return True

    def predict(self, total_days, group_size, destination):
        if not self.is_trained:
            return None

        try:
            dest_encoded = self.label_encoder.transform([destination])[0]
        except ValueError:
            dest_encoded = -1

        X = np.array([[total_days, group_size, dest_encoded]])
        X_scaled = self.scaler.transform(X)

        predicted_cost = float(self.cost_model.predict(X_scaled)[0])
        predicted_price = float(self.price_model.predict(X_scaled)[0])

        return {
            "predicted_total_cost": round(max(predicted_cost, 0), 2),
            "suggested_package_price": round(max(predicted_price, 0), 2),
            "predicted_cost_per_person": round(max(predicted_cost, 0) / max(group_size, 1), 2),
            "suggested_price_per_person": round(max(predicted_price, 0) / max(group_size, 1), 2),
            "estimated_profit": round(max(predicted_price - predicted_cost, 0), 2),
            "estimated_profit_margin_pct": round(
                ((predicted_price - predicted_cost) / max(predicted_price, 1)) * 100, 1
            ),
        }


# ---------------------------------------------------------------------------
# Itinerary Optimizer - generates structured itineraries with REAL places
# ---------------------------------------------------------------------------

class ItineraryOptimizer:
    """Uses clustering and historical analysis to suggest optimal itineraries
    with REAL places, separate activities, detailed food, and transport/fuel."""

    # Generic categories in itinerary_places table that are NOT real places
    GENERIC_CATEGORIES = {
        "personal expenses", "lunch", "dinner", "breakfast", "adventure activities",
        "entry tickets", "miscellaneous", "shopping", "water sports", "snacks",
        "tips", "guide charges", "parking", "toll", "refreshments",
        "emergency fund", "first aid", "photography", "souvenir",
    }

    # Items that are activities (not sightseeing places)
    ACTIVITY_KEYWORDS = {
        "jeep safari", "horse riding", "trekking guide", "trekking equipment",
        "boating", "toy train", "canoe rides", "coracle ride", "bamboo rafting",
        "scuba diving", "cycling", "village tour", "jungle night patrol",
        "bicycle rental", "puja charges", "water sports", "paragliding",
        "camping", "rafting", "zipline", "kayaking", "rock climbing",
    }

    def __init__(self):
        self.place_profiles = {}
        self.destination_templates = {}
        self.food_stats = {}
        self.accommodation_stats = {}
        self.satisfaction_model = RandomForestRegressor(
            n_estimators=80, max_depth=5, random_state=42
        )
        self.is_trained = False

    def train(self, trips_df, places_catalog, food_plans_df=None, accommodation_df=None):
        if trips_df.empty:
            return False

        self._build_place_profiles(places_catalog)
        self._build_destination_templates(trips_df, places_catalog)
        self._build_food_stats(food_plans_df, trips_df)
        self._build_accommodation_stats(accommodation_df, trips_df)
        self._train_satisfaction_model(trips_df)

        self.is_trained = True
        return True

    def _is_real_place(self, name):
        """Check if a place name is an actual sightseeing spot."""
        lower = name.lower().strip()
        if lower in self.GENERIC_CATEGORIES:
            return False
        if lower in self.ACTIVITY_KEYWORDS:
            return False
        return True

    def _is_activity(self, name):
        """Check if a place name is actually an activity."""
        lower = name.lower().strip()
        for keyword in self.ACTIVITY_KEYWORDS:
            if keyword in lower or lower in keyword:
                return True
        return False

    def _build_place_profiles(self, places_catalog):
        if places_catalog.empty:
            return
        for place_name in places_catalog["place_name"].unique():
            if not self._is_real_place(place_name):
                continue
            place_data = places_catalog[places_catalog["place_name"] == place_name]
            dest = extract_destination(place_data.iloc[0]["trip_name"])
            self.place_profiles[place_name] = {
                "name": place_name,
                "avg_cost": float(place_data["entry_ticket_cost"].mean()),
                "frequency": len(place_data),
                "typical_day": int(place_data["day_number"].mode().iloc[0]) if not place_data["day_number"].mode().empty else 1,
                "destination": dest,
                "is_activity": self._is_activity(place_name),
            }

    def _build_destination_templates(self, trips_df, places_catalog):
        for dest in trips_df["destination"].unique():
            dest_trips = trips_df[trips_df["destination"] == dest]
            top_trips = dest_trips.nlargest(max(3, len(dest_trips) // 3), "profit_margin_pct")

            avg_days = int(round(dest_trips["total_days"].mean()))
            avg_group = int(round(dest_trips["group_size"].mean()))
            avg_cost_pp = float(dest_trips["cost_per_person_per_day"].mean())
            avg_profit = float(dest_trips["profit_margin_pct"].mean())

            cat_cols = {
                "hotel_cost": "accommodation", "fuel_cost": "transport",
                "food_cost": "food", "entry_ticket_cost": "activities",
                "misc_cost": "miscellaneous", "toll_fee": "transport",
                "permit_charges": "transport", "driver_allowance": "transport",
            }
            cat_totals = {"accommodation": 0, "transport": 0, "food": 0,
                          "activities": 0, "miscellaneous": 0}
            for col, cat in cat_cols.items():
                if col in dest_trips.columns:
                    cat_totals[cat] += float(pd.to_numeric(
                        dest_trips[col], errors="coerce").fillna(0).sum())
            grand_total = sum(cat_totals.values()) or 1
            expense_ratios = {k: round(v / grand_total, 4) for k, v in cat_totals.items()}

            cost_pp_series = dest_trips["total_expense"] / dest_trips["group_size"].clip(lower=1)
            price_pp_series = dest_trips["total_package_cost"] / dest_trips["group_size"].clip(lower=1)

            # Separate DB places into real sightseeing vs activities
            dest_places = places_catalog[places_catalog["trip_name"].apply(
                lambda x: extract_destination(x) == dest
            )] if not places_catalog.empty else pd.DataFrame()

            db_sightseeing = []
            db_activities = []
            if not dest_places.empty:
                for pname in dest_places["place_name"].unique():
                    pdata = dest_places[dest_places["place_name"] == pname]
                    avg_cost = float(pdata["entry_ticket_cost"].mean())
                    freq = len(pdata)
                    days_seen = sorted(pdata["day_number"].unique().tolist())
                    if self._is_activity(pname):
                        db_activities.append({
                            "name": pname, "cost": avg_cost, "frequency": freq,
                            "typical_days": days_seen,
                        })
                    elif self._is_real_place(pname):
                        db_sightseeing.append({
                            "name": pname, "cost": avg_cost, "frequency": freq,
                            "typical_days": days_seen,
                        })

            self.destination_templates[dest] = {
                "destination": dest,
                "avg_days": avg_days,
                "avg_group_size": avg_group,
                "avg_cost_per_person_per_day": round(avg_cost_pp, 2),
                "avg_profit_margin_pct": round(avg_profit, 1),
                "num_past_trips": len(dest_trips),
                "expense_ratios": expense_ratios,
                "avg_cost_per_person": round(float(cost_pp_series.mean()), 2),
                "min_cost_per_person": round(float(cost_pp_series.min()), 2),
                "max_cost_per_person": round(float(cost_pp_series.max()), 2),
                "avg_price_per_person": round(float(price_pp_series.mean()), 2),
                "db_sightseeing": sorted(db_sightseeing, key=lambda x: x["frequency"], reverse=True),
                "db_activities": sorted(db_activities, key=lambda x: x["frequency"], reverse=True),
            }

    def _build_food_stats(self, food_plans_df, trips_df):
        if food_plans_df is None or food_plans_df.empty:
            return
        food_plans_df = food_plans_df.copy()
        food_plans_df["destination"] = food_plans_df["trip_name"].apply(extract_destination)
        food_plans_df["expense_amount"] = pd.to_numeric(food_plans_df["expense_amount"], errors="coerce").fillna(0)
        food_plans_df["group_size"] = pd.to_numeric(food_plans_df["group_size"], errors="coerce").clip(lower=1)
        food_plans_df["cost_pp"] = food_plans_df["expense_amount"] / food_plans_df["group_size"]

        for dest in food_plans_df["destination"].unique():
            dest_food = food_plans_df[food_plans_df["destination"] == dest]
            meals = {}
            for meal_type in ["breakfast", "lunch", "dinner"]:
                meal_data = dest_food[dest_food["meal_type"].str.lower() == meal_type]
                if not meal_data.empty:
                    descriptions = meal_data["meal_description"].dropna().unique().tolist()
                    meals[meal_type] = {
                        "avg_cost_pp": round(float(meal_data["cost_pp"].mean()), 2),
                        "min_cost_pp": round(float(meal_data["cost_pp"].min()), 2),
                        "max_cost_pp": round(float(meal_data["cost_pp"].max()), 2),
                        "descriptions": descriptions[:6],
                    }
            self.food_stats[dest] = meals

    def _build_accommodation_stats(self, accommodation_df, trips_df):
        if accommodation_df is None or accommodation_df.empty:
            return
        accommodation_df = accommodation_df.copy()
        accommodation_df["destination"] = accommodation_df["trip_name"].apply(extract_destination)
        accommodation_df["charge_amount"] = pd.to_numeric(accommodation_df["charge_amount"], errors="coerce").fillna(0)
        accommodation_df["group_size"] = pd.to_numeric(accommodation_df["group_size"], errors="coerce").clip(lower=1)
        accommodation_df["total_nights"] = pd.to_numeric(accommodation_df["total_nights"], errors="coerce").clip(lower=1)
        accommodation_df["cost_pp_night"] = (
            accommodation_df["charge_amount"] / accommodation_df["group_size"] / accommodation_df["total_nights"]
        )

        for dest in accommodation_df["destination"].unique():
            dest_acc = accommodation_df[accommodation_df["destination"] == dest]
            self.accommodation_stats[dest] = {
                "avg_cost_pp_night": round(float(dest_acc["cost_pp_night"].mean()), 2),
                "min_cost_pp_night": round(float(dest_acc["cost_pp_night"].min()), 2),
                "max_cost_pp_night": round(float(dest_acc["cost_pp_night"].max()), 2),
                "hotel_names": dest_acc["hotel_name"].dropna().unique().tolist()[:5],
            }

    def _train_satisfaction_model(self, trips_df):
        df = trips_df.copy()
        df["num_places"] = pd.to_numeric(df.get("num_places", 0), errors="coerce").fillna(0)
        df["num_meals"] = pd.to_numeric(df.get("num_meals", 0), errors="coerce").fillna(0)
        places_score = self._normalize(df["num_places"]) * 30
        meals_score = self._normalize(df["num_meals"]) * 15
        profit_score = self._normalize(df["profit_margin_pct"].clip(0, 60)) * 25
        value_score = self._normalize(100 - df["cost_per_person_per_day"].clip(0, 2000) / 20) * 30
        df["satisfaction_score"] = (places_score + meals_score + profit_score + value_score).clip(0, 100)

        features = ["total_days", "group_size", "num_places", "num_meals",
                     "total_expense", "total_package_cost"]
        available_features = [f for f in features if f in df.columns]
        X = df[available_features].fillna(0).values
        y = df["satisfaction_score"].values
        if len(X) >= 5:
            self.satisfaction_model.fit(X, y)
            scores = cross_val_score(self.satisfaction_model, X, y, cv=min(5, len(X)), scoring="r2")
            logger.info(f"Satisfaction model CV R2: {scores.mean():.3f}")

    @staticmethod
    def _normalize(series):
        mn, mx = series.min(), series.max()
        if mx == mn:
            return pd.Series(0.5, index=series.index)
        return (series - mn) / (mx - mn)

    def _resolve_template_destination(self, destination):
        """Resolve destination template with case-insensitive lookup."""
        if destination in self.destination_templates:
            return destination, self.destination_templates[destination]

        dkey = (destination or "").strip().lower()
        for key, template in self.destination_templates.items():
            if key.lower() == dkey:
                return key, template

        return destination, None

    # ------------------------------------------------------------------
    # Itinerary suggestion (main entry point)
    # ------------------------------------------------------------------
    def suggest_itinerary(self, destination, budget, group_size, num_days, cost_prediction, source=""):
        resolved_destination, template = self._resolve_template_destination(destination)
        if not template:
            # Do not substitute with another destination. Keep user's requested destination.
            return self._generate_generic_itinerary(destination, budget, group_size, num_days, source=source)

        hist_cost_pp = template.get("avg_cost_per_person", 0)
        user_budget_pp = budget / max(group_size, 1)
        budget_ratio = user_budget_pp / max(hist_cost_pp, 1) if hist_cost_pp > 0 else 1.0

        available_places = self._collect_places(resolved_destination, budget_ratio)
        available_activities = self._collect_activities(resolved_destination, budget_ratio)

        # Calculate source → destination travel distance
        travel_distance = None
        if source:
            travel_distance = gmaps.get_source_to_destination_distance(source, resolved_destination)

        itineraries = []
        for variant, util_target in [("budget", 0.82), ("balanced", 0.95), ("premium", 1.0)]:
            itineraries.append(self._build_structured_itinerary(
                template, variant, budget, group_size, num_days,
                utilization_target=util_target, budget_ratio=budget_ratio,
                available_places=available_places,
                available_activities=available_activities,
                destination=resolved_destination,
                travel_distance=travel_distance,
            ))
        return itineraries

    def _collect_places(self, destination, budget_ratio):
        """Collect sightseeing places from knowledge base + DB + Google Maps."""
        places = []
        seen_names = set()

        # 1. Knowledge base (primary - curated, reliable)
        kb_places = pk.get_all_places(destination)
        for p in kb_places:
            places.append({
                "name": p["name"],
                "type": p.get("type", "attraction"),
                "entry_cost": p.get("entry_cost", 0),
                "duration_hours": p.get("duration_hours", 1.0),
                "description": p.get("description", ""),
                "distance_from_center_km": p.get("distance_from_center_km", 5),
                "map_query": f"{p['name']}, {destination}",
                "source": "knowledge_base",
                "score": 80,
            })
            seen_names.add(p["name"].lower())

        # 2. DB historical places
        template = self.destination_templates.get(destination, {})
        for p in template.get("db_sightseeing", []):
            if p["name"].lower() not in seen_names:
                places.append({
                    "name": p["name"],
                    "type": "attraction",
                    "entry_cost": p.get("cost", 0),
                    "duration_hours": 1.0,
                    "description": "",
                    "distance_from_center_km": 5,
                    "map_query": f"{p['name']}, {destination}",
                    "source": "historical",
                    "score": 50 + p.get("frequency", 1) * 5,
                })
                seen_names.add(p["name"].lower())

        # 3. Google Maps discovery (when API key is set and budget allows)
        if gmaps.is_available() and budget_ratio > 0.8:
            try:
                gm_places = gmaps.discover_places(destination, max_results=15)
                for gp in gm_places:
                    if gp["name"].lower() not in seen_names:
                        places.append({
                            "name": gp["name"],
                            "type": gp.get("type", "attraction"),
                            "entry_cost": gp.get("entry_cost_estimate", 50),
                            "duration_hours": 1.0,
                            "description": "",
                            "distance_from_center_km": 5,
                            "lat": gp.get("lat"),
                            "lng": gp.get("lng"),
                            "map_query": f"{gp.get('lat')},{gp.get('lng')}" if gp.get("lat") and gp.get("lng") else f"{gp['name']}, {destination}",
                            "source": "google_maps",
                            "score": 30 + gp.get("rating", 0) * 5,
                        })
                        seen_names.add(gp["name"].lower())
            except Exception as e:
                logger.warning(f"Google Maps place discovery failed: {e}")

        places.sort(key=lambda p: p["score"], reverse=True)
        return places

    def _collect_activities(self, destination, budget_ratio):
        """Collect activities from knowledge base + DB."""
        activities = []
        seen = set()

        kb_acts = pk.get_all_activities(destination)
        for a in kb_acts:
            activities.append({
                "name": a["name"],
                "cost_per_person": a.get("cost", 0),
                "duration_hours": a.get("duration_hours", 1.0),
                "type": a.get("type", "leisure"),
                "source": "knowledge_base",
            })
            seen.add(a["name"].lower())

        template = self.destination_templates.get(destination, {})
        for a in template.get("db_activities", []):
            if a["name"].lower() not in seen:
                activities.append({
                    "name": a["name"],
                    "cost_per_person": a.get("cost", 0),
                    "duration_hours": 1.0,
                    "type": "adventure",
                    "source": "historical",
                })
                seen.add(a["name"].lower())

        return activities

    # ------------------------------------------------------------------
    # Build a single structured itinerary variant
    # ------------------------------------------------------------------
    def _build_structured_itinerary(self, template, variant, budget, group_size,
                                     num_days, utilization_target, budget_ratio,
                                     available_places, available_activities,
                                     destination, travel_distance=None):
        spend_budget = budget * utilization_target
        budget_pp = spend_budget / max(group_size, 1)

        ratios = template.get("expense_ratios", {
            "accommodation": 0.22, "transport": 0.22, "food": 0.40,
            "activities": 0.06, "miscellaneous": 0.10
        })

        alloc = {cat: round(spend_budget * ratio, 2) for cat, ratio in ratios.items()}

        # -- Food budget --
        food_budget_pp_day = alloc["food"] / max(group_size, 1) / max(num_days, 1)
        food_stats = self.food_stats.get(destination, {})
        food_descs = pk.get_food_descriptions(destination)

        base_breakfast_pp = food_stats.get("breakfast", {}).get("avg_cost_pp", 143)
        base_lunch_pp = food_stats.get("lunch", {}).get("avg_cost_pp", 251)
        base_dinner_pp = food_stats.get("dinner", {}).get("avg_cost_pp", 325)
        total_meal_base = base_breakfast_pp + base_lunch_pp + base_dinner_pp

        if total_meal_base > 0:
            meal_scale = food_budget_pp_day / total_meal_base
        else:
            meal_scale = 1.0

        meal_variant_factor = {"budget": 0.7, "balanced": 0.9, "premium": 1.1}.get(variant, 0.9)
        meal_scale *= meal_variant_factor

        breakfast_pp = round(base_breakfast_pp * meal_scale, 2)
        lunch_pp = round(base_lunch_pp * meal_scale, 2)
        dinner_pp = round(base_dinner_pp * meal_scale, 2)

        # -- Accommodation budget --
        acc_stats = self.accommodation_stats.get(destination, {})
        nights = max(num_days - 1, 1)
        acc_budget_pp_night = alloc["accommodation"] / max(group_size, 1) / nights
        base_acc_pp = acc_stats.get("avg_cost_pp_night", 368)
        acc_variant_factor = {"budget": 0.6, "balanced": 0.85, "premium": 1.1}.get(variant, 0.85)
        accommodation_pp_night = round(min(base_acc_pp * acc_variant_factor, acc_budget_pp_night * 1.2), 2)
        acc_type = {"budget": "Budget Stay", "balanced": "Comfort Stay", "premium": "Premium Resort"}.get(variant, "Comfort Stay")

        # -- Select places & activities per day --
        places_per_day = self._allocate_places_to_days(available_places, num_days, variant, budget_ratio)
        activities_per_day = self._allocate_activities_to_days(
            available_activities, num_days, variant, budget_ratio, alloc["activities"], group_size
        )

        # -- Build daily plan --
        daily_plan = []
        total_cost = 0
        total_places_count = 0
        total_activities_count = 0
        total_km = 0
        trip_place_sequence = []

        for day in range(1, num_days + 1):
            day_places = places_per_day.get(day, [])
            day_activities = activities_per_day.get(day, [])

            # - Transport: calculate distances between places -
            place_names = [p["name"] for p in day_places]
            place_queries = [
                p.get("map_query") or (
                    f"{p.get('lat')},{p.get('lng')}" if p.get("lat") and p.get("lng") else f"{p.get('name', '')}, {destination}"
                )
                for p in day_places
                if p.get("name")
            ]
            day_km, route_segments = pk.estimate_route_distance(destination, place_names)

            if gmaps.is_available() and len(place_names) >= 2:
                try:
                    gm_routes = gmaps.get_route_distances(day_places)
                    if gm_routes:
                        day_km = sum(r["distance_km"] for r in gm_routes)
                        route_segments = gm_routes
                except Exception:
                    pass

            if day_km == 0 and len(place_names) > 0:
                day_km = gmaps.estimate_daily_km(destination, len(place_names))

            # - Entry ticket costs -
            entry_costs_total = 0
            place_items = []
            for idx, p in enumerate(day_places):
                entry_pp = p.get("entry_cost", 0)
                if variant == "budget":
                    entry_pp = round(entry_pp * 0.7, 2)
                entry_total = round(entry_pp * group_size, 2)
                entry_costs_total += entry_total

                dist_from_prev = None
                if idx > 0 and idx - 1 < len(route_segments):
                    seg = route_segments[idx - 1]
                    if isinstance(seg, dict):
                        dist_from_prev = seg.get("distance_km")

                place_items.append({
                    "name": p["name"],
                    "type": p.get("type", "attraction"),
                    "entry_cost_pp": entry_pp,
                    "entry_cost_total": entry_total,
                    "duration": f"{p.get('duration_hours', 1.0):.1f} hrs",
                    "description": p.get("description", ""),
                    "distance_from_prev_km": dist_from_prev,
                })
                total_places_count += 1

            # - Activity costs -
            activity_costs_total = 0
            activity_items = []
            for a in day_activities:
                act_cost_pp = a.get("cost_per_person", 0)
                if variant == "budget":
                    act_cost_pp = round(act_cost_pp * 0.6, 2)
                elif variant == "premium":
                    act_cost_pp = round(act_cost_pp * 1.1, 2)
                act_total = round(act_cost_pp * group_size, 2)
                activity_costs_total += act_total
                activity_items.append({
                    "name": a["name"],
                    "cost_pp": act_cost_pp,
                    "cost_total": act_total,
                    "duration": f"{a.get('duration_hours', 1.0):.1f} hrs",
                    "type": a.get("type", "leisure"),
                })
                total_activities_count += 1

            # - Food -
            breakfast_desc = random.choice(food_descs.get("breakfast", ["Local Breakfast"]))
            lunch_desc = random.choice(food_descs.get("lunch", ["Local Meals"]))
            dinner_desc = random.choice(food_descs.get("dinner", ["Local Dinner"]))
            food_total_day = (breakfast_pp + lunch_pp + dinner_pp) * group_size

            food_plan = {
                "breakfast": {
                    "description": breakfast_desc,
                    "cost_pp": breakfast_pp,
                    "cost_total": round(breakfast_pp * group_size, 2),
                },
                "lunch": {
                    "description": lunch_desc,
                    "cost_pp": lunch_pp,
                    "cost_total": round(lunch_pp * group_size, 2),
                },
                "dinner": {
                    "description": dinner_desc,
                    "cost_pp": dinner_pp,
                    "cost_total": round(dinner_pp * group_size, 2),
                },
            }

            # - Accommodation -
            has_night = day < num_days
            acc_cost = round(accommodation_pp_night * group_size, 2) if has_night else 0
            accommodation = {
                "type": acc_type if has_night else "N/A (last day)",
                "cost_pp": accommodation_pp_night if has_night else 0,
                "cost_total": acc_cost,
            }

            # - Transport -
            local_km = round(day_km, 1)
            local_fuel_cost = gmaps.calculate_fuel_cost(local_km)
            local_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(local_km)
            travel_info = None
            travel_km = 0
            travel_fuel = 0
            travel_vehicle_distance_cost = 0

            if travel_distance:
                if day == 1:
                    # Day 1: source → destination travel
                    travel_km = travel_distance["one_way_km"]
                    travel_fuel = gmaps.calculate_fuel_cost(travel_km)
                    travel_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(travel_km)
                    travel_info = {
                        "label": f"{travel_distance['source']} → {travel_distance['destination']}",
                        "distance_km": travel_km,
                        "fuel_cost": travel_fuel,
                        "fuel_cost_pp": round(travel_fuel / max(group_size, 1), 2),
                        "vehicle_distance_cost": travel_vehicle_distance_cost,
                        "vehicle_distance_cost_pp": round(travel_vehicle_distance_cost / max(group_size, 1), 2),
                        "direction": "outbound",
                    }
                elif day == num_days:
                    # Last day: destination → source return
                    travel_km = travel_distance["one_way_km"]
                    travel_fuel = gmaps.calculate_fuel_cost(travel_km)
                    travel_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(travel_km)
                    travel_info = {
                        "label": f"{travel_distance['destination']} → {travel_distance['source']}",
                        "distance_km": travel_km,
                        "fuel_cost": travel_fuel,
                        "fuel_cost_pp": round(travel_fuel / max(group_size, 1), 2),
                        "vehicle_distance_cost": travel_vehicle_distance_cost,
                        "vehicle_distance_cost_pp": round(travel_vehicle_distance_cost / max(group_size, 1), 2),
                        "direction": "return",
                    }

            total_day_km = round(local_km + travel_km, 1)
            day_vehicle_rent = gmaps.VEHICLE_BASE_RENT if day == 1 else 0
            total_fuel_cost = local_fuel_cost + travel_fuel
            total_vehicle_distance_cost = local_vehicle_distance_cost + travel_vehicle_distance_cost
            total_transport_cost = total_fuel_cost + total_vehicle_distance_cost + day_vehicle_rent
            total_fuel_cost_pp = round(total_fuel_cost / max(group_size, 1), 2)
            total_vehicle_distance_cost_pp = round(total_vehicle_distance_cost / max(group_size, 1), 2)
            total_transport_cost_pp = round(total_transport_cost / max(group_size, 1), 2)

            local_directions_url = None
            if len(place_queries) >= 2:
                local_directions_url = gmaps.build_directions_url(
                    place_queries[0],
                    place_queries[-1],
                    place_queries[1:-1],
                )

            travel_directions_url = None
            if travel_info and travel_distance:
                if travel_info.get("direction") == "outbound":
                    travel_directions_url = gmaps.build_directions_url(
                        travel_distance["source"],
                        travel_distance["destination"],
                        place_queries[:6],
                    )
                elif travel_info.get("direction") == "return":
                    travel_directions_url = gmaps.build_directions_url(
                        travel_distance["destination"],
                        travel_distance["source"],
                        place_queries[:6],
                    )

            transport = {
                "total_km": total_day_km,
                "local_km": local_km,
                "fuel_cost_total": total_fuel_cost,
                "fuel_cost_pp": total_fuel_cost_pp,
                "fuel_rate_per_km": gmaps.FUEL_RATE_PER_KM,
                "vehicle_distance_cost_total": total_vehicle_distance_cost,
                "vehicle_distance_cost_pp": total_vehicle_distance_cost_pp,
                "vehicle_rate_per_km": gmaps.VEHICLE_RATE_PER_KM,
                "vehicle_rent_total": day_vehicle_rent,
                "vehicle_rent_pp": round(day_vehicle_rent / max(group_size, 1), 2),
                "transport_total": round(total_transport_cost, 2),
                "transport_cost_pp": total_transport_cost_pp,
                "routes": route_segments[:5] if isinstance(route_segments, list) else [],
                "google_maps_directions_url": travel_directions_url or local_directions_url,
                "google_maps_embed_url": None,
            }
            if travel_directions_url:
                if travel_info and travel_distance:
                    if travel_info.get("direction") == "outbound":
                        transport["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                            travel_distance["source"],
                            travel_distance["destination"],
                            place_queries[:6],
                        )
                    elif travel_info.get("direction") == "return":
                        transport["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                            travel_distance["destination"],
                            travel_distance["source"],
                            place_queries[:6],
                        )
            elif local_directions_url and len(place_queries) >= 2:
                transport["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                    place_queries[0],
                    place_queries[-1],
                    place_queries[1:-1],
                )
            if travel_info:
                transport["travel_info"] = travel_info

            # - Day total -
            day_total = round(
                entry_costs_total + activity_costs_total +
                food_total_day + total_transport_cost + acc_cost, 2
            )
            total_cost += day_total
            total_km += total_day_km
            trip_place_sequence.extend(place_queries)

            daily_plan.append({
                "day": day,
                "places": place_items,
                "activities": activity_items,
                "food": food_plan,
                "transport": transport,
                "accommodation": accommodation,
                "day_total": day_total,
                "day_total_pp": round(day_total / max(group_size, 1), 2),
            })

        # If the generated plan under-spends too much, scale paid components up
        # so suggestions better match the user's selected budget.
        min_utilization = {"budget": 0.85, "balanced": 0.95, "premium": 0.99}.get(variant, 0.92)
        target_spend = budget * min_utilization
        if 0 < total_cost < target_spend:
            uplift = min(target_spend / total_cost, 3.0)
            for d in daily_plan:
                for p in d["places"]:
                    p["entry_cost_pp"] = round(p["entry_cost_pp"] * uplift, 2)
                    p["entry_cost_total"] = round(p["entry_cost_total"] * uplift, 2)

                for a in d["activities"]:
                    a["cost_pp"] = round(a["cost_pp"] * uplift, 2)
                    a["cost_total"] = round(a["cost_total"] * uplift, 2)

                for meal in ["breakfast", "lunch", "dinner"]:
                    d["food"][meal]["cost_pp"] = round(d["food"][meal]["cost_pp"] * uplift, 2)
                    d["food"][meal]["cost_total"] = round(d["food"][meal]["cost_total"] * uplift, 2)

                if d["accommodation"]["cost_total"] > 0:
                    d["accommodation"]["cost_pp"] = round(d["accommodation"]["cost_pp"] * uplift, 2)
                    d["accommodation"]["cost_total"] = round(d["accommodation"]["cost_total"] * uplift, 2)

                d["transport"]["fuel_cost_total"] = round(d["transport"]["fuel_cost_total"] * uplift, 2)
                d["transport"]["fuel_cost_pp"] = round(d["transport"]["fuel_cost_pp"] * uplift, 2)
                d["transport"]["vehicle_distance_cost_total"] = round(d["transport"].get("vehicle_distance_cost_total", 0) * uplift, 2)
                d["transport"]["vehicle_distance_cost_pp"] = round(d["transport"].get("vehicle_distance_cost_pp", 0) * uplift, 2)
                d["transport"]["vehicle_rent_total"] = round(d["transport"].get("vehicle_rent_total", 0) * uplift, 2)
                d["transport"]["vehicle_rent_pp"] = round(d["transport"].get("vehicle_rent_pp", 0) * uplift, 2)
                d["transport"]["transport_total"] = round(
                    d["transport"]["fuel_cost_total"] +
                    d["transport"]["vehicle_distance_cost_total"] +
                    d["transport"]["vehicle_rent_total"],
                    2,
                )
                d["transport"]["transport_cost_pp"] = round(d["transport"]["transport_total"] / max(group_size, 1), 2)
                if d["transport"].get("travel_info"):
                    d["transport"]["travel_info"]["fuel_cost"] = round(d["transport"]["travel_info"].get("fuel_cost", 0) * uplift, 2)
                    d["transport"]["travel_info"]["fuel_cost_pp"] = round(d["transport"]["travel_info"].get("fuel_cost_pp", 0) * uplift, 2)
                    d["transport"]["travel_info"]["vehicle_distance_cost"] = round(d["transport"]["travel_info"].get("vehicle_distance_cost", 0) * uplift, 2)
                    d["transport"]["travel_info"]["vehicle_distance_cost_pp"] = round(d["transport"]["travel_info"].get("vehicle_distance_cost_pp", 0) * uplift, 2)

                d["day_total"] = round(
                    sum(p["entry_cost_total"] for p in d["places"]) +
                    sum(a["cost_total"] for a in d["activities"]) +
                    sum(d["food"][m]["cost_total"] for m in ["breakfast", "lunch", "dinner"]) +
                    d["transport"]["transport_total"] +
                    d["accommodation"]["cost_total"], 2
                )
                d["day_total_pp"] = round(d["day_total"] / max(group_size, 1), 2)

            total_cost = sum(d["day_total"] for d in daily_plan)

        # -- Hard cap: ensure total <= budget --
        if total_cost > budget:
            scale_down = budget / total_cost
            total_cost = 0
            for d in daily_plan:
                for p in d["places"]:
                    p["entry_cost_pp"] = round(p["entry_cost_pp"] * scale_down, 2)
                    p["entry_cost_total"] = round(p["entry_cost_total"] * scale_down, 2)
                for a in d["activities"]:
                    a["cost_pp"] = round(a["cost_pp"] * scale_down, 2)
                    a["cost_total"] = round(a["cost_total"] * scale_down, 2)
                for meal in ["breakfast", "lunch", "dinner"]:
                    d["food"][meal]["cost_pp"] = round(d["food"][meal]["cost_pp"] * scale_down, 2)
                    d["food"][meal]["cost_total"] = round(d["food"][meal]["cost_total"] * scale_down, 2)
                d["transport"]["fuel_cost_total"] = round(d["transport"]["fuel_cost_total"] * scale_down, 2)
                d["transport"]["fuel_cost_pp"] = round(d["transport"]["fuel_cost_pp"] * scale_down, 2)
                d["transport"]["vehicle_distance_cost_total"] = round(d["transport"].get("vehicle_distance_cost_total", 0) * scale_down, 2)
                d["transport"]["vehicle_distance_cost_pp"] = round(d["transport"].get("vehicle_distance_cost_pp", 0) * scale_down, 2)
                d["transport"]["vehicle_rent_total"] = round(d["transport"].get("vehicle_rent_total", 0) * scale_down, 2)
                d["transport"]["vehicle_rent_pp"] = round(d["transport"].get("vehicle_rent_pp", 0) * scale_down, 2)
                d["transport"]["transport_total"] = round(
                    d["transport"]["fuel_cost_total"] +
                    d["transport"]["vehicle_distance_cost_total"] +
                    d["transport"]["vehicle_rent_total"],
                    2,
                )
                d["transport"]["transport_cost_pp"] = round(d["transport"]["transport_total"] / max(group_size, 1), 2)
                if d["transport"].get("travel_info"):
                    d["transport"]["travel_info"]["fuel_cost"] = round(d["transport"]["travel_info"].get("fuel_cost", 0) * scale_down, 2)
                    d["transport"]["travel_info"]["fuel_cost_pp"] = round(d["transport"]["travel_info"].get("fuel_cost_pp", 0) * scale_down, 2)
                    d["transport"]["travel_info"]["vehicle_distance_cost"] = round(d["transport"]["travel_info"].get("vehicle_distance_cost", 0) * scale_down, 2)
                    d["transport"]["travel_info"]["vehicle_distance_cost_pp"] = round(d["transport"]["travel_info"].get("vehicle_distance_cost_pp", 0) * scale_down, 2)
                d["accommodation"]["cost_pp"] = round(d["accommodation"]["cost_pp"] * scale_down, 2)
                d["accommodation"]["cost_total"] = round(d["accommodation"]["cost_total"] * scale_down, 2)

                d["day_total"] = round(
                    sum(p["entry_cost_total"] for p in d["places"]) +
                    sum(a["cost_total"] for a in d["activities"]) +
                    sum(d["food"][m]["cost_total"] for m in ["breakfast", "lunch", "dinner"]) +
                    d["transport"]["transport_total"] +
                    d["accommodation"]["cost_total"], 2
                )
                d["day_total_pp"] = round(d["day_total"] / max(group_size, 1), 2)
                total_cost += d["day_total"]

        # -- Summary --
        cost_per_person = round(total_cost / max(group_size, 1), 2)
        user_budget_pp = round(budget / max(group_size, 1), 2)
        savings_per_person = round(user_budget_pp - cost_per_person, 2)
        budget_used_pct = round((total_cost / max(budget, 1)) * 100, 1)

        total_food = sum(
            d["food"]["breakfast"]["cost_total"] + d["food"]["lunch"]["cost_total"] + d["food"]["dinner"]["cost_total"]
            for d in daily_plan
        )
        total_transport = sum(d["transport"].get("transport_total", d["transport"]["fuel_cost_total"]) for d in daily_plan)
        total_acc = sum(d["accommodation"]["cost_total"] for d in daily_plan)
        total_entry = sum(sum(p["entry_cost_total"] for p in d["places"]) for d in daily_plan)
        total_activities_cost = sum(sum(a["cost_total"] for a in d["activities"]) for d in daily_plan)
        overview_url = None
        overview_embed_url = None
        if travel_distance and travel_distance.get("source"):
            waypoints = [destination] + [p for p in trip_place_sequence[:8] if p] + [destination]
            overview_url = gmaps.build_directions_url(travel_distance["source"], travel_distance["source"], waypoints)
            overview_embed_url = gmaps.build_directions_embed_url(travel_distance["source"], travel_distance["source"], waypoints)
        elif len(trip_place_sequence) >= 2:
            overview_url = gmaps.build_directions_url(trip_place_sequence[0], trip_place_sequence[-1], trip_place_sequence[1:-1])
            overview_embed_url = gmaps.build_directions_embed_url(trip_place_sequence[0], trip_place_sequence[-1], trip_place_sequence[1:-1])

        variant_labels = {
            "budget": "Budget-Friendly Explorer",
            "balanced": "Best Value Experience",
            "premium": "Full Experience Package",
        }
        variant_tips = {
            "budget": "Prioritizes free/low-cost attractions and budget stays. Great for large groups.",
            "balanced": "Good mix of comfort and savings - our recommended pick.",
            "premium": "Uses most of your budget for the best possible experience.",
        }

        return {
            "variant": variant,
            "name": variant_labels.get(variant, variant.title()),
            "description": self._get_variant_description(variant, destination),
            "tip": variant_tips.get(variant, ""),
            "daily_plan": daily_plan,
            "summary": {
                "total_days": num_days,
                "group_size": group_size,
                "total_places": total_places_count,
                "total_activities": total_activities_count,
                "total_km": round(total_km, 1),
                "estimated_total_cost": round(total_cost, 2),
                "cost_per_person": cost_per_person,
                "your_budget_per_person": user_budget_pp,
                "savings_per_person": savings_per_person,
                "budget_used_pct": budget_used_pct,
                "hist_avg_cost_pp": round(template.get("avg_cost_per_person", 0), 2),
                "hist_avg_price_pp": round(template.get("avg_price_per_person", 0), 2),
                "travel_distance": {
                    "source": travel_distance["source"],
                    "destination": travel_distance["destination"],
                    "one_way_km": travel_distance["one_way_km"],
                    "round_trip_km": travel_distance["round_trip_km"],
                    "round_trip_fuel": travel_distance["round_trip_fuel"],
                    "round_trip_fuel_pp": round(travel_distance["round_trip_fuel"] / max(group_size, 1), 2),
                    "round_trip_vehicle_distance_cost": gmaps.calculate_vehicle_distance_cost(travel_distance["round_trip_km"]),
                    "round_trip_vehicle_base_rent": gmaps.VEHICLE_BASE_RENT,
                    "method": travel_distance.get("method", "unknown"),
                } if travel_distance else None,
                "google_maps_overview_url": overview_url,
                "google_maps_overview_embed_url": overview_embed_url,
            },
            "cost_breakdown": {
                "accommodation": round(total_acc, 2),
                "food": round(total_food, 2),
                "transport": round(total_transport, 2),
                "sightseeing": round(total_entry, 2),
                "activities": round(total_activities_cost, 2),
            },
            "expense_ratios_used": ratios,
            "ml_confidence": "high" if template.get("num_past_trips", 0) >= 3 else "moderate",
            "google_maps_used": gmaps.is_available(),
        }

    def _allocate_places_to_days(self, available_places, num_days, variant, budget_ratio):
        places_per_day_target = {"budget": 2, "balanced": 3, "premium": 4}.get(variant, 3)
        if budget_ratio < 0.5:
            places_per_day_target = max(2, places_per_day_target - 1)

        total_needed = places_per_day_target * num_days
        selected = available_places[:min(total_needed, len(available_places))]

        result = {}
        idx = 0
        for day in range(1, num_days + 1):
            day_places = []
            for _ in range(places_per_day_target):
                if idx < len(selected):
                    day_places.append(selected[idx])
                    idx += 1
            result[day] = day_places
        return result

    def _allocate_activities_to_days(self, available_activities, num_days, variant,
                                      budget_ratio, activities_budget, group_size):
        acts_per_day = {"budget": 1, "balanced": 1, "premium": 2}.get(variant, 1)
        total_needed = acts_per_day * num_days

        budget_pp = activities_budget / max(group_size, 1)
        affordable = [a for a in available_activities
                       if a.get("cost_per_person", 0) <= budget_pp / max(num_days, 1) * 2]
        if not affordable:
            affordable = available_activities[:total_needed]

        selected = affordable[:min(total_needed, len(affordable))]

        result = {}
        idx = 0
        for day in range(1, num_days + 1):
            day_acts = []
            for _ in range(acts_per_day):
                if idx < len(selected):
                    day_acts.append(selected[idx])
                    idx += 1
            result[day] = day_acts
        return result

    def _build_fallback_day_activities(self, destination, day_places, max_items=1):
        """Build non-generic activity names when no activity data is available."""
        target_items = max(1, int(max_items or 1))
        fallback = []
        seen = set()

        # Prefer destination activities from knowledge base.
        for activity in pk.get_all_activities(destination):
            name = (activity.get("name") or "").strip()
            if not name:
                continue
            key = name.lower()
            if key in seen:
                continue
            fallback.append({
                "name": name,
                "duration_hours": activity.get("duration_hours", 1.0),
                "type": activity.get("type", "leisure"),
            })
            seen.add(key)
            if len(fallback) >= target_items:
                return fallback

        # If still empty, derive activity names from selected places for the day.
        for place in (day_places or []):
            place_name = (place.get("name") or "").strip()
            if not place_name:
                continue
            activity_name = f"Explore {place_name}"
            key = activity_name.lower()
            if key in seen:
                continue
            fallback.append({
                "name": activity_name,
                "duration_hours": place.get("duration_hours", 1.0),
                "type": "sightseeing",
            })
            seen.add(key)
            if len(fallback) >= target_items:
                return fallback

        # Final fallback keeps destination-specific context (never generic label).
        destination_label = (destination or "the city").strip()
        return [{
            "name": f"{destination_label} Local Experience",
            "duration_hours": 1.0,
            "type": "leisure",
        }]

    @staticmethod
    def _get_variant_description(variant, destination):
        descs = {
            "budget": f"An affordable exploration of {destination} focusing on free and low-cost attractions while maintaining a great experience. Ideal for large groups and student trips.",
            "balanced": f"The perfect balance of experiences and cost for {destination}. Includes popular attractions with comfortable stays - our most recommended option.",
            "premium": f"A premium {destination} experience with top attractions, quality accommodation, and exclusive activities. Perfect for small groups and special occasions.",
        }
        return descs.get(variant, f"Explore {destination}")

    def _generate_generic_itinerary(self, destination, budget, group_size, num_days, source=""):
        """Fallback when no historical data or knowledge base available."""
        itineraries = []
        default_ratios = {
            "accommodation": 0.22, "transport": 0.22, "food": 0.40,
            "activities": 0.06, "miscellaneous": 0.10
        }
        food_descs = pk.get_food_descriptions(destination)
        travel_distance = gmaps.get_source_to_destination_distance(source, destination) if source else None
        fallback_budget_ratio = 1.0
        available_places = self._collect_places(destination, fallback_budget_ratio)
        available_activities = self._collect_activities(destination, fallback_budget_ratio)

        for variant, util_target in [("budget", 0.85), ("balanced", 0.95), ("premium", 1.0)]:
            spend_budget = budget * util_target
            daily_budget_total = spend_budget / max(num_days, 1)
            daily_plan = []
            total_cost = 0

            category_totals = {
                "accommodation": spend_budget * default_ratios["accommodation"],
                "transport": spend_budget * default_ratios["transport"],
                "food": spend_budget * default_ratios["food"],
                "activities": spend_budget * default_ratios["activities"],
                "sightseeing": spend_budget * 0.08,
            }

            food_day_total = category_totals["food"] / max(num_days, 1)
            transport_day_total = category_totals["transport"] / max(num_days, 1)
            activities_day_total = category_totals["activities"] / max(num_days, 1)
            sightseeing_day_total = category_totals["sightseeing"] / max(num_days, 1)
            nights = max(num_days - 1, 1)
            accommodation_night_total = category_totals["accommodation"] / nights

            total_km = 0
            total_places_count = 0
            total_activities_count = 0
            trip_place_sequence = []
            places_per_day = self._allocate_places_to_days(available_places, num_days, variant, fallback_budget_ratio)
            activities_per_day = self._allocate_activities_to_days(
                available_activities, num_days, variant, fallback_budget_ratio, category_totals["activities"], group_size
            )
            for day in range(1, num_days + 1):
                day_places = places_per_day.get(day, [])
                if not day_places:
                    day_places = [
                        {"name": f"Local Sightseeing Spot {i+1}", "type": "attraction", "description": "Explore local attractions", "duration_hours": 1.0}
                        for i in range(2)
                    ]

                day_activities = activities_per_day.get(day, [])
                if not day_activities:
                    day_activities = self._build_fallback_day_activities(
                        destination,
                        day_places,
                        max_items=1,
                    )

                food_day_pp = food_day_total / max(group_size, 1)
                b_pp = round(food_day_pp * 0.28, 2)
                l_pp = round(food_day_pp * 0.34, 2)
                d_pp = round(food_day_pp * 0.38, 2)

                food_plan = {
                    "breakfast": {"description": random.choice(food_descs.get("breakfast", ["Local Breakfast"])),
                                  "cost_pp": b_pp, "cost_total": round(b_pp * group_size, 2)},
                    "lunch": {"description": random.choice(food_descs.get("lunch", ["Local Meals"])),
                              "cost_pp": l_pp, "cost_total": round(l_pp * group_size, 2)},
                    "dinner": {"description": random.choice(food_descs.get("dinner", ["Local Dinner"])),
                               "cost_pp": d_pp, "cost_total": round(d_pp * group_size, 2)},
                }

                est_km = gmaps.estimate_daily_km(destination, len(day_places))
                local_km = round(est_km, 1)
                local_fuel_cost = gmaps.calculate_fuel_cost(local_km)
                local_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(local_km)
                has_night = day < num_days
                acc_total = round(accommodation_night_total, 2) if has_night else 0
                acc_pp = round(acc_total / max(group_size, 1), 2)

                travel_info = None
                travel_km = 0
                travel_fuel = 0
                travel_vehicle_distance_cost = 0
                if travel_distance:
                    if day == 1:
                        travel_km = travel_distance["one_way_km"]
                        travel_fuel = travel_distance["one_way_fuel"]
                        travel_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(travel_km)
                        travel_info = {
                            "label": f"{travel_distance['source']} -> {travel_distance['destination']}",
                            "distance_km": travel_km,
                            "fuel_cost": travel_fuel,
                            "fuel_cost_pp": round(travel_fuel / max(group_size, 1), 2),
                            "vehicle_distance_cost": travel_vehicle_distance_cost,
                            "vehicle_distance_cost_pp": round(travel_vehicle_distance_cost / max(group_size, 1), 2),
                            "direction": "outbound",
                        }
                    elif day == num_days:
                        travel_km = travel_distance["one_way_km"]
                        travel_fuel = travel_distance["one_way_fuel"]
                        travel_vehicle_distance_cost = gmaps.calculate_vehicle_distance_cost(travel_km)
                        travel_info = {
                            "label": f"{travel_distance['destination']} -> {travel_distance['source']}",
                            "distance_km": travel_km,
                            "fuel_cost": travel_fuel,
                            "fuel_cost_pp": round(travel_fuel / max(group_size, 1), 2),
                            "vehicle_distance_cost": travel_vehicle_distance_cost,
                            "vehicle_distance_cost_pp": round(travel_vehicle_distance_cost / max(group_size, 1), 2),
                            "direction": "return",
                        }

                total_day_km = round(local_km + travel_km, 1)
                day_vehicle_rent = gmaps.VEHICLE_BASE_RENT if day == 1 else 0
                total_fuel_cost = local_fuel_cost + travel_fuel
                total_vehicle_distance_cost = local_vehicle_distance_cost + travel_vehicle_distance_cost
                total_transport_cost = total_fuel_cost + total_vehicle_distance_cost + day_vehicle_rent

                sightseeing_total = round(sightseeing_day_total, 2)
                activities_total = round(activities_day_total, 2)
                place_count = max(len(day_places), 1)
                activity_count = max(len(day_activities), 1)
                per_place_total = round(sightseeing_total / place_count, 2)
                per_place_pp = round(per_place_total / max(group_size, 1), 2)
                per_activity_total = round(activities_total / activity_count, 2)
                per_activity_pp = round(per_activity_total / max(group_size, 1), 2)

                place_items = []
                for p in day_places:
                    place_items.append({
                        "name": p.get("name", "Local Sightseeing Spot"),
                        "type": p.get("type", "attraction"),
                        "entry_cost_pp": per_place_pp,
                        "entry_cost_total": per_place_total,
                        "duration": f"{p.get('duration_hours', 1.0):.1f} hrs",
                        "description": p.get("description", "Explore local attractions"),
                        "distance_from_prev_km": None,
                    })
                    total_places_count += 1

                activity_items = []
                for a in day_activities:
                    activity_items.append({
                        "name": a.get("name", "Local Activity"),
                        "cost_pp": per_activity_pp,
                        "cost_total": per_activity_total,
                        "duration": f"{a.get('duration_hours', 1.0):.1f} hrs",
                        "type": a.get("type", "leisure"),
                    })
                    total_activities_count += 1

                food_total = (b_pp + l_pp + d_pp) * group_size
                day_total = food_total + total_transport_cost + acc_total + sightseeing_total + activities_total
                total_cost += day_total
                total_km += total_day_km
                place_queries = [
                    p.get("map_query") or (
                        f"{p.get('lat')},{p.get('lng')}" if p.get("lat") and p.get("lng") else f"{p.get('name', '')}, {destination}"
                    )
                    for p in day_places
                    if p.get("name")
                ]
                trip_place_sequence.extend(place_queries)

                place_names = [p.get("name", "") for p in day_places if p.get("name")]
                local_directions_url = None
                if len(place_queries) >= 2:
                    local_directions_url = gmaps.build_directions_url(place_queries[0], place_queries[-1], place_queries[1:-1])

                travel_directions_url = None
                if travel_info and travel_distance:
                    if travel_info.get("direction") == "outbound":
                        travel_directions_url = gmaps.build_directions_url(travel_distance["source"], travel_distance["destination"], place_queries[:6])
                    elif travel_info.get("direction") == "return":
                        travel_directions_url = gmaps.build_directions_url(travel_distance["destination"], travel_distance["source"], place_queries[:6])

                transport_block = {
                    "total_km": total_day_km,
                    "local_km": local_km,
                    "fuel_cost_total": round(total_fuel_cost, 2),
                    "fuel_cost_pp": round(total_fuel_cost / max(group_size, 1), 2),
                    "fuel_rate_per_km": gmaps.FUEL_RATE_PER_KM,
                    "vehicle_distance_cost_total": round(total_vehicle_distance_cost, 2),
                    "vehicle_distance_cost_pp": round(total_vehicle_distance_cost / max(group_size, 1), 2),
                    "vehicle_rate_per_km": gmaps.VEHICLE_RATE_PER_KM,
                    "vehicle_rent_total": round(day_vehicle_rent, 2),
                    "vehicle_rent_pp": round(day_vehicle_rent / max(group_size, 1), 2),
                    "transport_total": round(total_transport_cost, 2),
                    "transport_cost_pp": round(total_transport_cost / max(group_size, 1), 2),
                    "routes": [],
                    "google_maps_directions_url": travel_directions_url or local_directions_url,
                    "google_maps_embed_url": None,
                }
                if travel_directions_url:
                    if travel_info and travel_distance:
                        if travel_info.get("direction") == "outbound":
                            transport_block["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                                travel_distance["source"],
                                travel_distance["destination"],
                                place_queries[:6],
                            )
                        elif travel_info.get("direction") == "return":
                            transport_block["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                                travel_distance["destination"],
                                travel_distance["source"],
                                place_queries[:6],
                            )
                elif local_directions_url and len(place_queries) >= 2:
                    transport_block["google_maps_embed_url"] = gmaps.build_directions_embed_url(
                        place_queries[0],
                        place_queries[-1],
                        place_queries[1:-1],
                    )
                if travel_info:
                    transport_block["travel_info"] = travel_info

                daily_plan.append({
                    "day": day,
                    "places": place_items,
                    "activities": activity_items,
                    "food": food_plan,
                    "transport": transport_block,
                    "accommodation": {"type": "Budget Stay" if variant == "budget" else "Comfort Stay",
                                      "cost_pp": acc_pp if has_night else 0, "cost_total": acc_total},
                    "day_total": round(day_total, 2),
                    "day_total_pp": round(day_total / max(group_size, 1), 2),
                })

            cost_pp = round(total_cost / max(group_size, 1), 2)
            budget_pp = round(budget / max(group_size, 1), 2)
            variant_labels = {"budget": "Budget-Friendly Explorer", "balanced": "Best Value Experience", "premium": "Full Experience Package"}
            overview_url = None
            if travel_distance and travel_distance.get("source"):
                waypoints = [destination] + [p for p in trip_place_sequence[:8] if p] + [destination]
                overview_url = gmaps.build_directions_url(travel_distance["source"], travel_distance["source"], waypoints)
                overview_embed_url = gmaps.build_directions_embed_url(travel_distance["source"], travel_distance["source"], waypoints)
            elif len(trip_place_sequence) >= 2:
                overview_url = gmaps.build_directions_url(trip_place_sequence[0], trip_place_sequence[-1], trip_place_sequence[1:-1])
                overview_embed_url = gmaps.build_directions_embed_url(trip_place_sequence[0], trip_place_sequence[-1], trip_place_sequence[1:-1])
            else:
                overview_embed_url = None
            itineraries.append({
                "variant": variant,
                "name": variant_labels[variant],
                "description": self._get_variant_description(variant, destination),
                "tip": "", "daily_plan": daily_plan,
                "summary": {
                    "total_days": num_days, "group_size": group_size,
                    "total_places": total_places_count, "total_activities": total_activities_count,
                    "total_km": round(total_km, 1),
                    "estimated_total_cost": round(total_cost, 2),
                    "cost_per_person": cost_pp, "your_budget_per_person": budget_pp,
                    "savings_per_person": round(budget_pp - cost_pp, 2),
                    "budget_used_pct": round((total_cost / max(budget, 1)) * 100, 1),
                    "hist_avg_cost_pp": 0, "hist_avg_price_pp": 0,
                    "google_maps_overview_url": overview_url,
                    "google_maps_overview_embed_url": overview_embed_url,
                    "travel_distance": {
                        "source": travel_distance["source"],
                        "destination": travel_distance["destination"],
                        "one_way_km": travel_distance["one_way_km"],
                        "round_trip_km": travel_distance["round_trip_km"],
                        "round_trip_fuel": travel_distance["round_trip_fuel"],
                        "round_trip_fuel_pp": round(travel_distance["round_trip_fuel"] / max(group_size, 1), 2),
                        "round_trip_vehicle_distance_cost": gmaps.calculate_vehicle_distance_cost(travel_distance["round_trip_km"]),
                        "round_trip_vehicle_base_rent": gmaps.VEHICLE_BASE_RENT,
                        "method": travel_distance.get("method", "unknown"),
                    } if travel_distance else None,
                },
                "cost_breakdown": {
                    "accommodation": round(sum(d["accommodation"]["cost_total"] for d in daily_plan), 2),
                    "food": round(sum(d["food"]["breakfast"]["cost_total"] + d["food"]["lunch"]["cost_total"] + d["food"]["dinner"]["cost_total"] for d in daily_plan), 2),
                    "transport": round(sum(d["transport"].get("transport_total", d["transport"]["fuel_cost_total"]) for d in daily_plan), 2),
                    "sightseeing": round(sum(sum(p["entry_cost_total"] for p in d["places"]) for d in daily_plan), 2),
                    "activities": round(sum(sum(a["cost_total"] for a in d["activities"]) for d in daily_plan), 2),
                },
                "expense_ratios_used": default_ratios,
                "ml_confidence": "low",
                "google_maps_used": gmaps.is_available(),
            })
        return itineraries


class DestinationRecommender:
    """Recommends destinations using KMeans clustering on trip features."""

    def __init__(self):
        self.kmeans = None
        self.cluster_profiles = {}
        self.scaler = StandardScaler()

    def train(self, df):
        if df.empty or len(df) < 5:
            return False

        features = ["total_days", "group_size", "cost_per_person_per_day",
                     "profit_margin_pct"]
        X = df[features].fillna(0).values
        X_scaled = self.scaler.fit_transform(X)

        n_clusters = min(5, len(df) // 3)
        if n_clusters < 2:
            n_clusters = 2

        self.kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        df = df.copy()
        df["cluster"] = self.kmeans.fit_predict(X_scaled)

        for cluster_id in range(n_clusters):
            cluster_data = df[df["cluster"] == cluster_id]
            top_destinations = cluster_data["destination"].value_counts().head(3)
            self.cluster_profiles[cluster_id] = {
                "avg_days": round(float(cluster_data["total_days"].mean()), 1),
                "avg_group": round(float(cluster_data["group_size"].mean()), 1),
                "avg_cost_ppd": round(float(cluster_data["cost_per_person_per_day"].mean()), 2),
                "avg_profit": round(float(cluster_data["profit_margin_pct"].mean()), 1),
                "top_destinations": {k: int(v) for k, v in top_destinations.items()},
            }

        return True

    def recommend(self, budget, group_size, num_days):
        if not self.kmeans:
            return []

        budget_per_person_day = budget / max(group_size * num_days, 1)
        X = np.array([[num_days, group_size, budget_per_person_day, 20]])
        X_scaled = self.scaler.transform(X)

        distances = self.kmeans.transform(X_scaled)[0]
        closest_clusters = np.argsort(distances)[:3]

        recommendations = []
        seen_dests = set()
        for cluster_id in closest_clusters:
            profile = self.cluster_profiles.get(int(cluster_id), {})
            for dest, count in profile.get("top_destinations", {}).items():
                if dest not in seen_dests and dest != "Other":
                    seen_dests.add(dest)
                    recommendations.append({
                        "destination": dest,
                        "match_score": round(100 - (distances[cluster_id] * 10), 1),
                        "typical_days": profile["avg_days"],
                        "typical_group": profile["avg_group"],
                        "avg_cost_per_person_per_day": profile["avg_cost_ppd"],
                        "past_trips": count,
                    })

        recommendations.sort(key=lambda x: x["match_score"], reverse=True)
        return recommendations[:5]


# ---------------------------------------------------------------------------
# Custom Budget Calculator
# ---------------------------------------------------------------------------

def calculate_custom_budget(items):
    total = 0
    breakdown = {
        "accommodation": 0, "food": 0, "transport": 0,
        "activities": 0, "miscellaneous": 0,
    }
    for item in items:
        cost = float(item.get("cost", 0))
        category = item.get("category", "miscellaneous").lower()
        total += cost
        if category in breakdown:
            breakdown[category] += cost
        else:
            breakdown["miscellaneous"] += cost

    return {
        "total_cost": round(total, 2),
        "breakdown": {k: round(v, 2) for k, v in breakdown.items()},
        "suggested_price": round(total * 1.25, 2),
        "suggested_price_per_person": None,
    }


# ---------------------------------------------------------------------------
# Global model instances
# ---------------------------------------------------------------------------

cost_predictor = TripCostPredictor()
itinerary_optimizer = ItineraryOptimizer()
destination_recommender = DestinationRecommender()
_models_trained = False
_last_trained_at = None
_last_trained_trip_count = 0
_last_training_attempt_at = None
_TRAIN_RETRY_SECONDS = int(os.getenv("ML_TRAIN_RETRY_SECONDS", "60"))


def ensure_models_trained():
    """Attempt model training with cooldown so requests don't repeatedly block on DB failures."""
    global _last_training_attempt_at

    if _models_trained:
        return True

    now = datetime.now()
    if _last_training_attempt_at and (now - _last_training_attempt_at).total_seconds() < _TRAIN_RETRY_SECONDS:
        return False

    _last_training_attempt_at = now
    try:
        return train_models()
    except Exception:
        logger.exception("Auto-training failed")
        return False


def train_models():
    """Load data and train all models."""
    global _models_trained, _last_trained_at, _last_trained_trip_count
    logger.info("Loading trip data from database...")
    trips_df = load_trip_data()
    places_catalog = load_places_catalog()
    food_plans_df = load_food_plans()
    accommodation_df = load_accommodation_data()

    logger.info(f"Loaded {len(trips_df)} trips, {len(places_catalog)} place records, "
                f"{len(food_plans_df)} food plans, {len(accommodation_df)} accommodation records")

    if trips_df.empty:
        logger.warning("No trip data available for training")
        return False

    cost_predictor.train(trips_df)
    itinerary_optimizer.train(trips_df, places_catalog, food_plans_df, accommodation_df)
    destination_recommender.train(trips_df)

    # Update knowledge base dynamically from new trip data
    _update_knowledge_base_from_db(trips_df, places_catalog, food_plans_df)

    _models_trained = True
    _last_trained_at = datetime.now().isoformat()
    _last_trained_trip_count = len(trips_df)
    logger.info(f"All models trained successfully with {len(trips_df)} trips")
    return True


def _update_knowledge_base_from_db(trips_df, places_catalog, food_plans_df):
    """Dynamically augment the knowledge base with places/food from completed trips.

    This function learns new places, activities, and food items from the database
    and merges them into the in-memory knowledge base so future suggestions
    include data from recently completed trips.
    """
    try:
        # Get destinations from trips
        for dest in trips_df["destination"].unique():
            if dest == "Other" or dest == "Unknown":
                continue

            dest_trips = trips_df[trips_df["destination"] == dest]
            if dest_trips.empty:
                continue

            # Get places visited for this destination
            dest_places = places_catalog[
                places_catalog["trip_name"].apply(lambda n: extract_destination(n) == dest)
            ] if not places_catalog.empty else pd.DataFrame()

            if dest_places.empty:
                continue

            # Check if destination exists in knowledge base
            existing_kb = pk.DESTINATION_PLACES.get(dest, {})
            existing_place_names = {p["name"].lower() for p in existing_kb.get("places", [])}

            # Add new places from DB to knowledge base
            new_places = []
            for _, row in dest_places.iterrows():
                pname = str(row.get("place_name", "")).strip()
                if not pname or pname.lower() in existing_place_names:
                    continue
                # Filter out generic names and expense category names
                generic = {"hotel", "resort", "restaurant", "check-in", "checkout",
                           "departure", "arrival", "return", "drive", "travel",
                           "bus", "stop", "break", "lunch", "dinner", "breakfast",
                           "personal expenses", "entry tickets", "shopping",
                           "miscellaneous", "toll", "permit", "parking", "fuel",
                           "driver", "tips", "snacks", "drinks", "tea",
                           "adventure activities", "water sports", "nightlife",
                           "trekking equipment", "camera charges", "bicycle rental"}
                if any(g in pname.lower() for g in generic) or pname.lower() in generic:
                    continue

                entry_cost = float(row.get("entry_ticket_cost", 0) or 0)
                new_places.append({
                    "name": pname,
                    "type": "attraction",
                    "entry_cost": entry_cost,
                    "duration_hours": 1.0,
                    "description": f"Discovered from past trip data",
                    "distance_from_center_km": 5,
                })
                existing_place_names.add(pname.lower())

            if new_places:
                if dest not in pk.DESTINATION_PLACES:
                    pk.DESTINATION_PLACES[dest] = {
                        "places": [],
                        "activities": [],
                        "food_descriptions": {
                            "breakfast": ["Local Breakfast"],
                            "lunch": ["Local Meals"],
                            "dinner": ["Local Dinner"],
                        },
                        "distances_between": {},
                    }
                pk.DESTINATION_PLACES[dest]["places"].extend(new_places)
                logger.info(f"Added {len(new_places)} new places to KB for {dest}: "
                            f"{[p['name'] for p in new_places[:5]]}")

            # Learn food descriptions from DB
            if not food_plans_df.empty:
                dest_food = food_plans_df[
                    food_plans_df["trip_id"].isin(dest_trips["trip_id"])
                ] if "trip_id" in food_plans_df.columns else pd.DataFrame()

                if not dest_food.empty and dest in pk.DESTINATION_PLACES:
                    existing_food = pk.DESTINATION_PLACES[dest].get("food_descriptions", {})
                    for meal_type in ["breakfast", "lunch", "dinner"]:
                        meal_col = "description" if "description" in dest_food.columns else "food_description"
                        type_col = "meal_type" if "meal_type" in dest_food.columns else "type"
                        if meal_col in dest_food.columns and type_col in dest_food.columns:
                            meal_data = dest_food[dest_food[type_col].str.lower() == meal_type]
                            new_descriptions = meal_data[meal_col].dropna().unique().tolist()
                            current = set(existing_food.get(meal_type, []))
                            for desc in new_descriptions:
                                desc = str(desc).strip()
                                if desc and desc not in current and len(desc) > 3:
                                    existing_food.setdefault(meal_type, []).append(desc)
                                    current.add(desc)
                    pk.DESTINATION_PLACES[dest]["food_descriptions"] = existing_food

        logger.info("Knowledge base dynamically updated from DB data")
    except Exception as e:
        logger.warning(f"Knowledge base auto-update encountered an issue: {e}")


# ---------------------------------------------------------------------------
# API Routes
# ---------------------------------------------------------------------------

@app.route("/api/ml/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "models_trained": _models_trained,
        "last_trained_at": _last_trained_at,
        "last_trained_trip_count": _last_trained_trip_count,
        "google_maps_available": gmaps.is_available(),
        "timestamp": datetime.now().isoformat(),
    })


@app.route("/api/ml/train", methods=["POST"])
def retrain():
    try:
        success = train_models()
        return jsonify({
            "success": success,
            "message": "Models retrained" if success else "Not enough data",
            "last_trained_at": _last_trained_at,
            "trip_count": _last_trained_trip_count,
        })
    except Exception as e:
        logger.exception("Training failed")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ml/notify-trip-completed", methods=["POST"])
def notify_trip_completed():
    """Called by PHP backend when a trip is marked as completed.
    Triggers automatic model retraining to incorporate new data."""
    data = request.get_json() or {}
    trip_id = data.get("trip_id")
    trip_name = data.get("trip_name", "Unknown")

    logger.info(f"Trip completion notification received: trip_id={trip_id}, name={trip_name}")

    try:
        # Check if new trips have been added since last training
        current_count_df = fetch_dataframe(
            "SELECT COUNT(*) as cnt FROM trips WHERE status = 'completed'"
        )
        current_count = int(current_count_df.iloc[0]["cnt"]) if not current_count_df.empty else 0

        if current_count > _last_trained_trip_count:
            logger.info(f"New trips detected ({current_count} vs {_last_trained_trip_count}). Retraining models...")
            success = train_models()
            return jsonify({
                "success": success,
                "message": f"Models retrained with {current_count} trips (was {_last_trained_trip_count})",
                "new_trips_incorporated": current_count - _last_trained_trip_count,
                "last_trained_at": _last_trained_at,
            })
        else:
            return jsonify({
                "success": True,
                "message": "No new data to incorporate",
                "trip_count": current_count,
            })
    except Exception as e:
        logger.exception("Auto-retrain after trip completion failed")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ml/suggest", methods=["POST"])
def suggest_itinerary():
    """Main endpoint: suggest itineraries with real places, activities, food, transport."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    destination = data.get("destination", "").strip()
    source = data.get("source", "").strip()
    per_person_cost = float(data.get("per_person_cost", 0))
    group_size = int(data.get("group_size", 10))
    num_days = int(data.get("num_days", 3))

    if not destination:
        return jsonify({"error": "destination is required"}), 400
    if per_person_cost <= 0:
        return jsonify({"error": "per_person_cost must be positive"}), 400

    resolved_destination = gmaps.resolve_location_input(destination, location_type="destination")
    resolved_source = gmaps.resolve_location_input(source, location_type="source") if source else ""

    budget = per_person_cost * group_size

    ensure_models_trained()

    cost_prediction = cost_predictor.predict(num_days, group_size, resolved_destination)

    itineraries = itinerary_optimizer.suggest_itinerary(
        resolved_destination, budget, group_size, num_days, cost_prediction, source=resolved_source
    )

    recommendations = destination_recommender.recommend(budget, group_size, num_days)

    # Destination insights (use in-memory templates to avoid extra DB latency per request)
    insights = {}
    hist_comparison = {}
    past_trip_history = {
        "show": False,
        "destination": resolved_destination,
        "past_trips_count": 0,
        "avg_trip_days": 0,
        "avg_group_size": 0,
        "top_places": [],
        "top_activities": [],
    }
    template = itinerary_optimizer.destination_templates.get(resolved_destination)
    if template:
        avg_hist_cost_pp = float(template.get("avg_cost_per_person", 0) or 0)
        min_hist_cost_pp = float(template.get("min_cost_per_person", 0) or 0)
        db_places = template.get("db_sightseeing", []) or []
        db_activities = template.get("db_activities", []) or []
        past_trips_count = int(template.get("num_past_trips", 0) or 0)

        insights = {
            "past_trips_count": past_trips_count,
            "avg_group_size": round(float(template.get("avg_group_size", 0) or 0), 1),
            "avg_trip_duration": round(float(template.get("avg_days", 0) or 0), 1),
            "avg_cost_per_person": round(avg_hist_cost_pp, 2),
            "min_cost_per_person": round(min_hist_cost_pp, 2),
            "best_season": "October - March",
        }

        uses_history = past_trips_count > 0
        if uses_history:
            top_places = [
                {
                    "name": p.get("name", ""),
                    "frequency": int(p.get("frequency", 0) or 0),
                    "typical_days": p.get("typical_days", []) or [],
                }
                for p in db_places[:6]
                if p.get("name")
            ]
            top_activities = [
                {
                    "name": a.get("name", ""),
                    "frequency": int(a.get("frequency", 0) or 0),
                    "typical_days": a.get("typical_days", []) or [],
                }
                for a in db_activities[:6]
                if a.get("name")
            ]

            past_trip_history = {
                "show": True,
                "destination": resolved_destination,
                "past_trips_count": past_trips_count,
                "avg_trip_days": round(float(template.get("avg_days", 0) or 0), 1),
                "avg_group_size": round(float(template.get("avg_group_size", 0) or 0), 1),
                "top_places": top_places,
                "top_activities": top_activities,
            }

        hist_comparison = {
            "historical_avg_cost_pp": round(avg_hist_cost_pp, 2),
            "historical_min_cost_pp": round(min_hist_cost_pp, 2),
            "your_budget_pp": per_person_cost,
            "budget_vs_avg_pct": round((per_person_cost / max(avg_hist_cost_pp, 1)) * 100, 1),
        }
        if per_person_cost < min_hist_cost_pp:
            hist_comparison["note"] = (
                f"Your budget (Rs.{int(per_person_cost)}/person) is below our lowest historical cost "
                f"(Rs.{int(min_hist_cost_pp)}/person). The itinerary has been scaled down with budget-friendly options."
            )
        elif per_person_cost < avg_hist_cost_pp:
            hist_comparison["note"] = (
                f"Your budget (Rs.{int(per_person_cost)}/person) is below the historical average "
                f"(Rs.{int(avg_hist_cost_pp)}/person). We've optimized the itinerary to fit your budget."
            )
        else:
            hist_comparison["note"] = (
                f"Your budget (Rs.{int(per_person_cost)}/person) is comfortable for {resolved_destination}. "
                f"Historical average was Rs.{int(avg_hist_cost_pp)}/person."
            )

    return jsonify({
        "success": True,
            "destination": resolved_destination,
            "source": resolved_source,
            "input_destination": destination,
            "input_source": source,
        "per_person_cost": per_person_cost,
        "budget": budget,
        "group_size": group_size,
        "num_days": num_days,
        "itineraries": itineraries,
        "alternative_destinations": recommendations,
        "insights": insights,
        "budget_comparison": hist_comparison,
        "past_trip_history": past_trip_history,
        "google_maps_used": gmaps.is_available(),
    })


@app.route("/api/ml/destinations", methods=["GET"])
def get_destinations():
    ensure_models_trained()

    destinations = []
    for dest, template in itinerary_optimizer.destination_templates.items():
        if dest != "Other":
            destinations.append({
                "name": dest,
                "avg_days": template["avg_days"],
                "avg_group_size": template["avg_group_size"],
                "num_past_trips": template["num_past_trips"],
                "avg_cost_per_person_per_day": template["avg_cost_per_person_per_day"],
            })

    destinations.sort(key=lambda x: x["num_past_trips"], reverse=True)
    return jsonify({"success": True, "destinations": destinations})


@app.route("/api/ml/calculate-budget", methods=["POST"])
def calculate_budget():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    items = data.get("items", [])
    group_size = int(data.get("group_size", 1))

    result = calculate_custom_budget(items)
    result["group_size"] = group_size
    result["suggested_price_per_person"] = round(
        result["suggested_price"] / max(group_size, 1), 2
    )
    result["cost_per_person"] = round(
        result["total_cost"] / max(group_size, 1), 2
    )

    return jsonify({"success": True, **result})


@app.route("/api/ml/analytics", methods=["GET"])
def analytics():
    trips_df = load_trip_data()
    if trips_df.empty:
        return jsonify({"success": True, "analytics": {}})

    return jsonify({
        "success": True,
        "analytics": {
            "total_completed_trips": len(trips_df),
            "total_destinations": int(trips_df["destination"].nunique()),
            "avg_profit_margin": round(float(trips_df["profit_margin_pct"].mean()), 1),
            "avg_group_size": round(float(trips_df["group_size"].mean()), 1),
            "avg_trip_duration": round(float(trips_df["total_days"].mean()), 1),
            "top_destinations": trips_df["destination"].value_counts().head(5).to_dict(),
            "models_trained": _models_trained,
            "cost_model_features": cost_predictor.feature_names if cost_predictor.is_trained else [],
        },
    })


@app.route("/api/ml/location-suggestions", methods=["GET"])
def location_suggestions():
    query = (request.args.get("q") or "").strip()
    field = (request.args.get("field") or "").strip().lower()
    if len(query) < 2:
        return jsonify({"success": True, "suggestions": []})

    suggestions = gmaps.suggest_locations(query, location_type=field, max_results=8)
    return jsonify({
        "success": True,
        "query": query,
        "field": field,
        "google_maps_used": gmaps.is_available(),
        "suggestions": suggestions,
    })


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("Starting Travel Planner ML Service...")
    logger.info("ML API booting in non-blocking mode; models will train on demand.")
    logger.info("ML host=%s port=%s debug=%s", ML_HOST, ML_PORT, ML_DEBUG)

    app.run(host=ML_HOST, port=ML_PORT, debug=ML_DEBUG)
