"""
Google Maps Service – Places discovery & distance calculation.
==============================================================
Provides tourist place discovery, distance matrix, and fuel cost calculations.
Gracefully falls back when no API key is configured.

Set the environment variable GOOGLE_MAPS_API_KEY to enable.
"""

import os
import logging
import difflib
import math
import re
import requests
from urllib.parse import quote_plus
from functools import lru_cache

logger = logging.getLogger(__name__)

GOOGLE_MAPS_API_KEY = (os.getenv("GOOGLE_MAPS_API_KEY", "") or "").strip()
FUEL_RATE_PER_KM = float(os.getenv("FUEL_RATE_PER_KM", "7"))  # ₹/km
VEHICLE_RATE_PER_KM = float(os.getenv("VEHICLE_RATE_PER_KM", "7"))  # ₹/km
VEHICLE_BASE_RENT = float(os.getenv("VEHICLE_BASE_RENT", "4000"))  # ₹ per trip
MAX_ATTRACTION_DISTANCE_KM = float(os.getenv("MAX_ATTRACTION_DISTANCE_KM", "60"))

EXCLUDED_PLACE_TYPES = {
    "hindu_temple", "mosque", "church", "synagogue", "place_of_worship", "cemetery",
}
EXCLUDED_NAME_KEYWORDS = {
    "temple", "church", "shrine", "masjid", "mosque", "cathedral", "dargah", "gurudwara",
}
ALLOWED_TOURIST_TYPES = {
    "tourist_attraction", "natural_feature", "museum", "park", "zoo",
    "amusement_park", "art_gallery", "aquarium", "campground",
}
DISALLOWED_COMMERCIAL_TYPES = {
    "lodging", "restaurant", "food", "store", "shopping_mall", "supermarket",
    "gas_station", "car_repair", "car_dealer", "hospital", "doctor", "pharmacy",
    "school", "university", "bank", "atm",
}

TOURIST_NAME_HINTS = {
    "park", "museum", "palace", "fort", "lake", "falls", "waterfall", "dam",
    "beach", "garden", "hill", "view", "viewpoint", "sanctuary", "reserve",
    "cave", "aquarium", "zoo", "gallery", "monument", "heritage", "tower",
}

BUSINESS_NAME_KEYWORDS = {
    "hotel", "residency", "lodge", "restaurant", "restro", "cafe", "bar", "pub",
    "bakery", "store", "shop", "mall", "mart", "complex", "agency", "travels",
    "motors", "hospital", "clinic", "pharmacy", "school", "college", "salon",
}

MIN_PLACE_RATING = float(os.getenv("MIN_PLACE_RATING", "4.0"))
MIN_PLACE_REVIEWS = int(os.getenv("MIN_PLACE_REVIEWS", "40"))

# Destination center coordinates (lat, lng) for nearby search
DESTINATION_COORDS = {
    "Vagamon": (9.6862, 76.9059),
    "Munnar": (10.0889, 77.0595),
    "Coorg": (12.3375, 75.8069),
    "Ooty": (11.4102, 76.6950),
    "Goa": (15.2993, 74.1240),
    "Wayanad": (11.6854, 76.1320),
    "Alleppey": (9.4981, 76.3388),
    "Mysore": (12.2958, 76.6394),
    "Bangalore": (12.9716, 77.5946),
    "Pondicherry": (11.9416, 79.8083),
    "Chikmagalur": (13.3161, 75.7720),
    "Hampi": (15.3350, 76.4600),
    "Kochi": (9.9312, 76.2673),
    "Thekkady": (9.6000, 77.1667),
    "Kovalam": (8.3988, 76.9780),
    "Varkala": (8.7379, 76.7163),
    "Kumarakom": (9.5916, 76.4292),
    "Yercaud": (11.7750, 78.2017),
    "Coimbatore": (11.0168, 76.9558),
    "Kodaikanal": (10.2381, 77.4892),
}

# Common source/pickup cities (lat, lng) for distance calculations
SOURCE_COORDS = {
    "Kochi": (9.9312, 76.2673),
    "Ernakulam": (9.9816, 76.2999),
    "Bangalore": (12.9716, 77.5946),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Trivandrum": (8.5241, 76.9366),
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Coimbatore": (11.0168, 76.9558),
    "Mysore": (12.2958, 76.6394),
    "Mysuru": (12.2958, 76.6394),
    "Mangalore": (12.9141, 74.8560),
    "Hyderabad": (17.3850, 78.4867),
    "Madurai": (9.9252, 78.1198),
    "Thrissur": (10.5276, 76.2144),
    "Kozhikode": (11.2588, 75.7804),
    "Calicut": (11.2588, 75.7804),
    "Palakkad": (10.7867, 76.6548),
    "Kottayam": (9.5916, 76.5222),
    "Kollam": (8.8932, 76.6141),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
    "Goa": (15.2993, 74.1240),
}

# Known road distances (one-way, km) for high-traffic routes.
# Used when live Google distance is unavailable to avoid unrealistic straight-line estimates.
ROUTE_DISTANCE_OVERRIDES_KM = {
    ("coimbatore", "ooty"): 98.0,
    ("ooty", "coimbatore"): 98.0,
}

_DESTINATION_COORDS_BY_LOWER = {k.lower(): v for k, v in DESTINATION_COORDS.items()}
_SOURCE_COORDS_BY_LOWER = {k.lower(): v for k, v in SOURCE_COORDS.items()}
_KNOWN_LOCATION_NAMES = set(DESTINATION_COORDS.keys()) | set(SOURCE_COORDS.keys())
_LOCATION_NAME_BY_LOWER = {name.lower(): name for name in _KNOWN_LOCATION_NAMES}

# Common user spellings/aliases mapped to canonical names.
LOCATION_ALIASES = {
    "banglore": "Bangalore",
    "bangalore": "Bangalore",
    "bengaluru": "Bangalore",
    "cochin": "Kochi",
    "trivandrum": "Thiruvananthapuram",
    "mysuru": "Mysore",
    "calicut": "Kozhikode",
}


def suggest_locations(query, location_type="destination", max_results=8):
    """Suggest normalized place names for source/destination inputs.

    Prefers Google Places Autocomplete when API is available, with a
    deterministic local fallback so the UI still gets suggestions.
    """
    text = (query or "").strip()
    if len(text) < 2:
        return []

    suggestions = []
    seen = set()

    if is_available():
        url = "https://maps.googleapis.com/maps/api/place/autocomplete/json"
        params = {
            "input": text,
            "types": "(cities)",
            "components": "country:in",
            "key": GOOGLE_MAPS_API_KEY,
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            data = resp.json()
            if data.get("status") in {"OK", "ZERO_RESULTS"}:
                for pred in data.get("predictions", [])[:max_results]:
                    desc = (pred.get("description") or "").strip()
                    if not desc:
                        continue
                    main_text = (pred.get("structured_formatting", {}).get("main_text") or desc).strip()
                    normalized = _normalize_location_name(main_text)
                    key = normalized.lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    suggestions.append({
                        "name": normalized,
                        "display": desc,
                        "source": "google_maps",
                    })
            else:
                logger.warning(f"Places autocomplete error: {data.get('status')}")
        except Exception as e:
            logger.warning(f"Places autocomplete failed: {e}")

    pools = []
    location_type = (location_type or "").strip().lower()
    if location_type == "source":
        pools.append(list(SOURCE_COORDS.keys()))
    elif location_type == "destination":
        pools.append(list(DESTINATION_COORDS.keys()))
    else:
        pools.append(list(SOURCE_COORDS.keys()))
        pools.append(list(DESTINATION_COORDS.keys()))

    pools.append(list(_KNOWN_LOCATION_NAMES))

    q = text.lower()
    for names in pools:
        for name in names:
            if len(suggestions) >= max_results:
                break
            if q not in name.lower():
                continue
            normalized = _normalize_location_name(name)
            key = normalized.lower()
            if key in seen:
                continue
            seen.add(key)
            suggestions.append({
                "name": normalized,
                "display": normalized,
                "source": "local",
            })
        if len(suggestions) >= max_results:
            break

    # Fuzzy fallback for misspellings (e.g. "munar" -> "Munnar")
    if len(suggestions) < max_results:
        candidates = []
        for names in pools:
            candidates.extend(names)
        unique_candidates = sorted(set(candidates), key=lambda x: x.lower())
        close = difflib.get_close_matches(text, unique_candidates, n=max_results, cutoff=0.55)
        for name in close:
            if len(suggestions) >= max_results:
                break
            normalized = _normalize_location_name(name)
            key = normalized.lower()
            if key in seen:
                continue
            seen.add(key)
            suggestions.append({
                "name": normalized,
                "display": normalized,
                "source": "fuzzy",
            })

    pool = _location_pool(location_type)
    pool_lower = {p.lower() for p in pool}
    q = text.lower()

    def rank(item):
        name = (item.get("name") or "").strip()
        lname = name.lower()
        sim = difflib.SequenceMatcher(a=q, b=lname).ratio()
        known_bonus = 0.35 if lname in pool_lower else 0.0
        source_bonus = 0.1 if item.get("source") == "google_maps" else 0.0
        return sim + known_bonus + source_bonus

    suggestions.sort(key=rank, reverse=True)
    return suggestions[:max_results]


def _location_pool(location_type="destination"):
    kind = (location_type or "").strip().lower()
    if kind == "source":
        return list(SOURCE_COORDS.keys())
    if kind == "destination":
        return list(DESTINATION_COORDS.keys())
    return sorted(_KNOWN_LOCATION_NAMES)


def resolve_location_input(name, location_type="destination"):
    """Resolve free-text user input into the best canonical location name."""
    text = (name or "").strip()
    if not text:
        return text

    normalized = _normalize_location_name(text)
    if normalized.lower() in _LOCATION_NAME_BY_LOWER:
        return _LOCATION_NAME_BY_LOWER[normalized.lower()]

    # Prefer closest known local match for typo tolerance in planning requests.
    pool = _location_pool(location_type)
    close_local = difflib.get_close_matches(normalized, pool, n=1, cutoff=0.70)
    if close_local:
        return close_local[0]

    suggestions = suggest_locations(text, location_type=location_type, max_results=1)
    if suggestions:
        candidate = suggestions[0].get("name") or normalized
        close_from_google = difflib.get_close_matches(candidate, pool, n=1, cutoff=0.72)
        if close_from_google:
            return close_from_google[0]
        return candidate

    return normalized


def _normalize_location_name(name):
    """Normalize user-entered location names to canonical spellings."""
    if not name:
        return name

    cleaned = str(name).strip()
    lowered = cleaned.lower()
    if lowered in LOCATION_ALIASES:
        return LOCATION_ALIASES[lowered]
    if lowered in _LOCATION_NAME_BY_LOWER:
        return _LOCATION_NAME_BY_LOWER[lowered]
    return cleaned


def _lookup_coords(name):
    """Case-insensitive lookup across source and destination coordinate maps."""
    if not name:
        return None
    key = _normalize_location_name(name).strip().lower()
    known = _SOURCE_COORDS_BY_LOWER.get(key) or _DESTINATION_COORDS_BY_LOWER.get(key)
    if known:
        return known

    # Dynamic fallback for any city/place when not in static dictionaries.
    return geocode_location(name)


@lru_cache(maxsize=256)
def geocode_location(query):
    """Resolve place name to coordinates using Geocoding API when available."""
    if not is_available():
        return None

    q = (query or "").strip()
    if not q:
        return None

    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {
        "address": q,
        "region": "in",
        "key": GOOGLE_MAPS_API_KEY,
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if data.get("status") != "OK" or not data.get("results"):
            return None
        loc = data["results"][0].get("geometry", {}).get("location", {})
        lat = loc.get("lat")
        lng = loc.get("lng")
        if lat is None or lng is None:
            return None
        return (lat, lng)
    except Exception as e:
        logger.warning(f"Geocode failed for '{q}': {e}")
        return None


def _haversine_km(lat1, lng1, lat2, lng2):
    """Great-circle distance in km between two lat/lng points."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return r * c


def _has_tourist_name_hint(name):
    lname = (name or "").strip().lower()
    if not lname:
        return False
    return any(hint in lname for hint in TOURIST_NAME_HINTS)


def _looks_like_generic_business_name(name):
    lname = (name or "").strip().lower()
    if not lname:
        return True
    if any(keyword in lname for keyword in BUSINESS_NAME_KEYWORDS):
        return True
    if _has_tourist_name_hint(lname):
        return False

    words = [w for w in re.split(r"[^a-zA-Z]+", lname) if w]
    # Names like "lucky star" or "royal choice" are usually non-tourist businesses.
    if 1 <= len(words) <= 2:
        return True
    return False


def _passes_quality_threshold(result):
    rating = float(result.get("rating") or 0)
    reviews = int(result.get("user_ratings_total") or 0)
    return rating >= MIN_PLACE_RATING and reviews >= MIN_PLACE_REVIEWS


def is_available():
    """Check if Google Maps API is configured."""
    if not GOOGLE_MAPS_API_KEY:
        return False

    # Prevent accidental use of placeholder/demo keys in local environments.
    lowered = GOOGLE_MAPS_API_KEY.lower()
    placeholder_markers = ["your_", "replace", "changeme", "example", "demo", "test"]
    if any(marker in lowered for marker in placeholder_markers):
        return False

    return True


def discover_places(destination, max_results=20):
    """Discover tourist attractions near a destination using Google Places API.

    Returns list of dicts: [{name, type, lat, lng, rating, entry_cost_estimate}, ...]
    """
    if not is_available():
        logger.info("Google Maps API key not set – skipping place discovery")
        return []

    coords = _lookup_coords(destination)
    if not coords:
        # Try text search instead
        return _text_search_places(destination, max_results)

    lat, lng = coords
    url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
    params = {
        "location": f"{lat},{lng}",
        "radius": 25000,  # 25km radius
        "type": "tourist_attraction",
        "key": GOOGLE_MAPS_API_KEY,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if data.get("status") != "OK":
            logger.warning(f"Places API error: {data.get('status')} – {data.get('error_message', '')}")
            return []

        places = []
        for result in data.get("results", []):
            loc = result.get("geometry", {}).get("location", {})
            rlat = loc.get("lat")
            rlng = loc.get("lng")
            if rlat is None or rlng is None:
                continue

            # Keep only destination-local attractions.
            dist_from_center = _haversine_km(lat, lng, rlat, rlng)
            if dist_from_center > MAX_ATTRACTION_DISTANCE_KM:
                continue

            rtypes = set(result.get("types", []) or [])
            rname = (result.get("name", "") or "").strip()
            is_excluded_type = bool(rtypes.intersection(EXCLUDED_PLACE_TYPES))
            lname = rname.lower()
            is_excluded_name = any(k in lname for k in EXCLUDED_NAME_KEYWORDS)
            has_allowed_type = bool(rtypes.intersection(ALLOWED_TOURIST_TYPES))
            has_disallowed_type = bool(rtypes.intersection(DISALLOWED_COMMERCIAL_TYPES))
            if is_excluded_type or is_excluded_name or has_disallowed_type or not has_allowed_type:
                continue

            # Reject weak or generic business-like entries incorrectly tagged as attractions.
            strong_tourist_type = bool(rtypes.intersection({
                "museum", "park", "zoo", "amusement_park", "aquarium", "art_gallery", "natural_feature"
            }))
            if not strong_tourist_type and _looks_like_generic_business_name(rname):
                continue
            if not _passes_quality_threshold(result):
                continue

            places.append({
                "name": rname,
                "type": _classify_place_type(result.get("types", [])),
                "lat": rlat,
                "lng": rlng,
                "rating": result.get("rating", 0),
                "user_ratings_total": result.get("user_ratings_total", 0),
                "entry_cost_estimate": 0,  # Can't determine from API
                "source": "google_maps",
            })
            if len(places) >= max_results:
                break

        # Sort by rating * number of reviews
        places.sort(key=lambda p: p["rating"] * min(p["user_ratings_total"], 100), reverse=True)
        return places

    except Exception as e:
        logger.error(f"Places API request failed: {e}")
        return []


def _text_search_places(destination, max_results=20):
    """Fallback: text search for tourist places in a destination."""
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {
        "query": f"top tourist attractions in {destination} India",
        "key": GOOGLE_MAPS_API_KEY,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if data.get("status") != "OK":
            return []

        places = []
        for result in data.get("results", [])[:max_results]:
            loc = result.get("geometry", {}).get("location", {})
            rtypes = set(result.get("types", []) or [])
            rname = (result.get("name", "") or "").strip()
            is_excluded_type = bool(rtypes.intersection(EXCLUDED_PLACE_TYPES))
            lname = rname.lower()
            is_excluded_name = any(k in lname for k in EXCLUDED_NAME_KEYWORDS)
            has_allowed_type = bool(rtypes.intersection(ALLOWED_TOURIST_TYPES))
            has_disallowed_type = bool(rtypes.intersection(DISALLOWED_COMMERCIAL_TYPES))
            if is_excluded_type or is_excluded_name or has_disallowed_type or not has_allowed_type:
                continue

            strong_tourist_type = bool(rtypes.intersection({
                "museum", "park", "zoo", "amusement_park", "aquarium", "art_gallery", "natural_feature"
            }))
            if not strong_tourist_type and _looks_like_generic_business_name(rname):
                continue
            if not _passes_quality_threshold(result):
                continue

            places.append({
                "name": rname,
                "type": _classify_place_type(result.get("types", [])),
                "lat": loc.get("lat"),
                "lng": loc.get("lng"),
                "rating": result.get("rating", 0),
                "user_ratings_total": result.get("user_ratings_total", 0),
                "entry_cost_estimate": 0,
                "source": "google_maps",
            })

        places.sort(key=lambda p: p["rating"] * min(p["user_ratings_total"], 100), reverse=True)
        return places

    except Exception as e:
        logger.error(f"Text search failed: {e}")
        return []


def get_distances(origins, destinations_list):
    """Get distance matrix between list of places.

    Args:
        origins: list of "lat,lng" strings or place names
        destinations_list: list of "lat,lng" strings or place names

    Returns:
        list of lists: distance_km[i][j] from origins[i] to destinations[j]
        None if API unavailable
    """
    if not is_available():
        return None

    url = "https://maps.googleapis.com/maps/api/distancematrix/json"
    params = {
        "origins": "|".join(origins),
        "destinations": "|".join(destinations_list),
        "mode": "driving",
        "key": GOOGLE_MAPS_API_KEY,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if data.get("status") != "OK":
            logger.warning(f"Distance Matrix error: {data.get('status')}")
            return None

        distances = []
        for row in data.get("rows", []):
            row_distances = []
            for elem in row.get("elements", []):
                if elem.get("status") == "OK":
                    dist_m = elem["distance"]["value"]  # meters
                    row_distances.append(round(dist_m / 1000, 1))  # km
                else:
                    row_distances.append(None)
            distances.append(row_distances)

        return distances

    except Exception as e:
        logger.error(f"Distance Matrix request failed: {e}")
        return None


def get_route_distances(place_list):
    """Get sequential distances between a list of places (A→B→C→D).

    Args:
        place_list: list of dicts with 'lat' and 'lng', or 'name'

    Returns:
        list of dicts: [{from_name, to_name, distance_km, duration_text}, ...]
        Empty list if unavailable
    """
    if not is_available() or len(place_list) < 2:
        return []

    routes = []
    for i in range(len(place_list) - 1):
        origin = place_list[i]
        dest = place_list[i + 1]

        if origin.get("lat") and origin.get("lng") and dest.get("lat") and dest.get("lng"):
            o = f"{origin['lat']},{origin['lng']}"
            d = f"{dest['lat']},{dest['lng']}"
        else:
            o = origin.get("name", "")
            d = dest.get("name", "")

        distances = get_distances([o], [d])
        if distances and distances[0][0] is not None:
            routes.append({
                "from": origin.get("name", f"Point {i}"),
                "to": dest.get("name", f"Point {i+1}"),
                "distance_km": distances[0][0],
            })

    return routes


def calculate_fuel_cost(total_km, rate_per_km=None):
    """Calculate fuel cost for given distance.

    Args:
        total_km: total distance in kilometers
        rate_per_km: override fuel rate (default: ₹7/km)

    Returns:
        float: estimated fuel cost in ₹
    """
    rate = rate_per_km or FUEL_RATE_PER_KM
    return round(total_km * rate, 2)


def calculate_vehicle_distance_cost(total_km, rate_per_km=None):
    """Calculate vehicle running cost based on km (excluding base rent)."""
    rate = rate_per_km or VEHICLE_RATE_PER_KM
    return round(total_km * rate, 2)


def build_directions_url(origin, destination, waypoints=None):
    """Build a Google Maps directions URL for user-visible trip path links."""
    if not origin or not destination:
        return None

    origin_q = quote_plus(str(origin).strip())
    destination_q = quote_plus(str(destination).strip())
    url = f"https://www.google.com/maps/dir/?api=1&origin={origin_q}&destination={destination_q}&travelmode=driving"

    if waypoints:
        cleaned = [str(w).strip() for w in waypoints if str(w).strip()]
        if cleaned:
            url += "&waypoints=" + quote_plus("|".join(cleaned[:10]))

    return url


def build_directions_embed_url(origin, destination, waypoints=None):
    """Build an embeddable Google Maps directions URL for iframe usage."""
    if not origin or not destination:
        return None

    if GOOGLE_MAPS_API_KEY:
        url = (
            "https://www.google.com/maps/embed/v1/directions"
            f"?key={quote_plus(GOOGLE_MAPS_API_KEY)}"
            f"&origin={quote_plus(str(origin).strip())}"
            f"&destination={quote_plus(str(destination).strip())}"
            "&mode=driving"
        )
        if waypoints:
            cleaned = [str(w).strip() for w in waypoints if str(w).strip()]
            if cleaned:
                url += "&waypoints=" + quote_plus("|".join(cleaned[:10]))
        return url

    # Fallback for environments without embed API key support.
    return (
        "https://www.google.com/maps?output=embed"
        f"&saddr={quote_plus(str(origin).strip())}"
        f"&daddr={quote_plus(str(destination).strip())}"
    )


def get_source_to_destination_distance(source, destination):
    """Calculate driving distance from source/pickup point to destination.

    Uses Google Maps Distance Matrix API for accurate km data.
    Falls back to straight-line estimation if API fails.

    Args:
        source: source city name (e.g. "Kochi", "Bangalore")
        destination: destination name (e.g. "Munnar", "Vagamon")

    Returns:
        dict: {
            "source": str,
            "destination": str,
            "one_way_km": float,
            "round_trip_km": float,
            "one_way_fuel": float,
            "round_trip_fuel": float,
            "round_trip_fuel_pp": float (placeholder, caller divides by group_size),
            "method": "google_maps" | "coordinates_estimate" | "fallback"
        }
        Returns None if source is empty.
    """
    if not source or not source.strip():
        return None

    source = _normalize_location_name(source)
    destination = _normalize_location_name(destination)

    override_km = ROUTE_DISTANCE_OVERRIDES_KM.get((source.lower(), destination.lower()))
    if override_km is not None:
        return {
            "source": source,
            "destination": destination,
            "one_way_km": override_km,
            "round_trip_km": round(override_km * 2, 1),
            "one_way_fuel": calculate_fuel_cost(override_km),
            "round_trip_fuel": calculate_fuel_cost(override_km * 2),
            "method": "route_override",
        }

    # Try Google Maps Distance Matrix API first
    if is_available():
        try:
            src_coords = _lookup_coords(source)
            dst_coords = _lookup_coords(destination)
            if src_coords and dst_coords:
                src_input = f"{src_coords[0]},{src_coords[1]}"
                dst_input = f"{dst_coords[0]},{dst_coords[1]}"
                distances = get_distances([src_input], [dst_input])
            else:
                distances = get_distances([source], [destination])
            if distances and distances[0][0] is not None:
                one_way = distances[0][0]
                return {
                    "source": source,
                    "destination": destination,
                    "one_way_km": one_way,
                    "round_trip_km": round(one_way * 2, 1),
                    "one_way_fuel": calculate_fuel_cost(one_way),
                    "round_trip_fuel": calculate_fuel_cost(one_way * 2),
                    "method": "google_maps",
                }
        except Exception as e:
            logger.warning(f"Google Maps distance lookup failed for {source} → {destination}: {e}")

    # Fallback: use coordinates for straight-line estimate (× 1.3 road factor)
    src_coords = _lookup_coords(source)
    dst_coords = _lookup_coords(destination)

    if src_coords and dst_coords:
        import math
        lat1, lon1 = math.radians(src_coords[0]), math.radians(src_coords[1])
        lat2, lon2 = math.radians(dst_coords[0]), math.radians(dst_coords[1])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        c = 2 * math.asin(math.sqrt(a))
        straight_line_km = 6371 * c  # Earth radius in km
        road_km = round(straight_line_km * 1.3, 1)  # Road distance factor

        return {
            "source": source,
            "destination": destination,
            "one_way_km": road_km,
            "round_trip_km": round(road_km * 2, 1),
            "one_way_fuel": calculate_fuel_cost(road_km),
            "round_trip_fuel": calculate_fuel_cost(road_km * 2),
            "method": "coordinates_estimate",
        }

    # Last resort: generic estimate
    logger.warning(f"No coordinates for {source} → {destination}, using generic estimate")
    return {
        "source": source,
        "destination": destination,
        "one_way_km": 200,
        "round_trip_km": 400,
        "one_way_fuel": calculate_fuel_cost(200),
        "round_trip_fuel": calculate_fuel_cost(400),
        "method": "fallback",
    }


def estimate_daily_km(destination, num_places):
    """Estimate daily travel distance when Google Maps is not available.

    Uses heuristics based on destination type:
    - Hill stations (Vagamon, Munnar, Ooty): ~40-60km/day (winding roads)
    - Coastal (Goa, Varkala): ~30-50km/day
    - City/Heritage (Mysore, Hampi): ~25-40km/day
    """
    hill_stations = {"vagamon", "munnar", "ooty", "kodaikanal", "chikmagalur",
                     "yercaud", "coorg", "wayanad", "thekkady"}
    coastal = {"goa", "varkala", "kovalam", "alleppey", "kumarakom", "kochi",
               "pondicherry"}
    destination_key = (destination or "").strip().lower()

    base_km = 15  # minimum travel per day

    if destination_key in hill_stations:
        per_place_km = 12  # places spread out, winding roads
    elif destination_key in coastal:
        per_place_km = 8   # usually closer together
    else:
        per_place_km = 10  # default

    return base_km + (num_places * per_place_km)


def _classify_place_type(google_types):
    """Classify Google place types into our categories."""
    type_map = {
        "point_of_interest": "attraction",
        "natural_feature": "nature",
        "park": "nature",
        "museum": "museum",
        "hindu_temple": "temple",
        "church": "temple",
        "mosque": "temple",
        "place_of_worship": "temple",
        "zoo": "nature",
        "amusement_park": "attraction",
        "aquarium": "attraction",
        "art_gallery": "museum",
        "campground": "nature",
    }
    for t in google_types:
        if t in type_map:
            return type_map[t]
    return "attraction"
