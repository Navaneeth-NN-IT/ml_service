"""
Places Knowledge Base – Curated tourist attractions for popular destinations.
=============================================================================
This serves as the primary fallback when Google Maps API is not configured.
Each destination has a list of well-known places with metadata:
  - name, type, entry_cost (typical per person), time_to_visit (recommended),
    duration_hours, description, distance_from_center_km

Activities are listed separately from sightseeing places.
Food descriptions per destination are also included.
"""

# ── Place types ──
# viewpoint, waterfall, lake, nature, temple, museum, garden,
# fort, beach, backwater, heritage, wildlife, dam, plantation

DESTINATION_PLACES = {
    "Vagamon": {
        "places": [
            {"name": "Thangal Para", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Sacred hilltop with panoramic valley views", "distance_from_center_km": 3},
            {"name": "Vagamon Meadows", "type": "nature", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Rolling green meadows perfect for picnics and walks", "distance_from_center_km": 1},
            {"name": "Kurisumala", "type": "viewpoint", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Cross-topped hill with trekking trail and stunning views", "distance_from_center_km": 5},
            {"name": "Pine Forest", "type": "nature", "entry_cost": 30, "duration_hours": 1.0,
             "description": "Serene pine woodland ideal for nature walks", "distance_from_center_km": 2},
            {"name": "Marmala Waterfalls", "type": "waterfall", "entry_cost": 50, "duration_hours": 2.0,
             "description": "Scenic waterfall with trekking trail through forest", "distance_from_center_km": 8},
            {"name": "Vagamon Lake", "type": "lake", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Peaceful lake surrounded by green hills", "distance_from_center_km": 1.5},
            {"name": "Murugan Mala", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Hilltop with Lord Murugan temple and views", "distance_from_center_km": 4},
            {"name": "Ulipooni Wildlife Sanctuary", "type": "wildlife", "entry_cost": 50, "duration_hours": 2.0,
             "description": "Protected area with diverse flora and fauna", "distance_from_center_km": 6},
            {"name": "Mooppanpara", "type": "viewpoint", "entry_cost": 20, "duration_hours": 1.0,
             "description": "Cliff viewpoint with misty valley views", "distance_from_center_km": 7},
            {"name": "Elaveezha Poonchira", "type": "nature", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Crater-like valley with unique terrain", "distance_from_center_km": 15},
        ],
        "activities": [
            {"name": "Paragliding", "cost": 2500, "duration_hours": 0.5, "type": "adventure"},
            {"name": "Horse Riding", "cost": 100, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Cycling through Tea Gardens", "cost": 80, "duration_hours": 1.5, "type": "leisure"},
            {"name": "Rock Climbing", "cost": 300, "duration_hours": 1.0, "type": "adventure"},
            {"name": "Camping", "cost": 500, "duration_hours": 12.0, "type": "adventure"},
        ],
        "food_descriptions": {
            "breakfast": ["Puttu & Kadala Curry", "Appam with Stew", "Idli & Sambar", "Dosa & Chutney"],
            "lunch": ["Kerala Meals (Sadya Style)", "Fish Curry Meals", "Veg Thali", "Biryani"],
            "dinner": ["Kerala Parotta & Chicken Curry", "Grilled Fish", "South Indian Thali", "BBQ Dinner"],
        },
        "distances_between": {
            ("Vagamon Meadows", "Thangal Para"): 3.5,
            ("Thangal Para", "Pine Forest"): 4.0,
            ("Pine Forest", "Marmala Waterfalls"): 7.5,
            ("Vagamon Meadows", "Kurisumala"): 5.5,
            ("Kurisumala", "Mooppanpara"): 8.0,
            ("Vagamon Lake", "Vagamon Meadows"): 1.5,
            ("Vagamon Lake", "Murugan Mala"): 4.5,
            ("Murugan Mala", "Ulipooni Wildlife Sanctuary"): 5.0,
        },
    },

    "Munnar": {
        "places": [
            {"name": "Eravikulam National Park", "type": "wildlife", "entry_cost": 125, "duration_hours": 2.5,
             "description": "Home to endangered Nilgiri Tahr, stunning grasslands", "distance_from_center_km": 13},
            {"name": "Top Station", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Highest point on Munnar-Kodaikanal road with panoramic views", "distance_from_center_km": 32},
            {"name": "Mattupetty Dam", "type": "dam", "entry_cost": 30, "duration_hours": 1.5,
             "description": "Scenic dam surrounded by tea gardens and hills", "distance_from_center_km": 13},
            {"name": "Echo Point", "type": "nature", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Natural echo phenomenon by a serene lake", "distance_from_center_km": 15},
            {"name": "Kundala Lake", "type": "lake", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Beautiful lake with pedal boat rides", "distance_from_center_km": 20},
            {"name": "Tea Museum", "type": "museum", "entry_cost": 75, "duration_hours": 1.0,
             "description": "History of tea cultivation in Munnar", "distance_from_center_km": 2},
            {"name": "Attukal Waterfalls", "type": "waterfall", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Cascading waterfall amidst rocky terrain", "distance_from_center_km": 9},
            {"name": "Pothamedu Viewpoint", "type": "viewpoint", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Panoramic view of tea, coffee and cardamom plantations", "distance_from_center_km": 5},
            {"name": "Chinnakanal Waterfalls", "type": "waterfall", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Also known as Power House Falls", "distance_from_center_km": 18},
            {"name": "Lakkam Waterfalls", "type": "waterfall", "entry_cost": 20, "duration_hours": 1.0,
             "description": "Secluded waterfall inside Eravikulam area", "distance_from_center_km": 15},
            {"name": "Rose Garden", "type": "garden", "entry_cost": 40, "duration_hours": 0.5,
             "description": "Beautiful garden with rare rose varieties", "distance_from_center_km": 3},
            {"name": "Blossom International Park", "type": "garden", "entry_cost": 100, "duration_hours": 1.5,
             "description": "Theme park with gardens, sculptures and activities", "distance_from_center_km": 3},
        ],
        "activities": [
            {"name": "Boating at Kundala Lake", "cost": 60, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Tea Plantation Walk", "cost": 0, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Bamboo Rafting at Periyar", "cost": 100, "duration_hours": 1.5, "type": "adventure"},
            {"name": "Trekking to Meesapulimala", "cost": 200, "duration_hours": 4.0, "type": "adventure"},
            {"name": "Jeep Safari", "cost": 120, "duration_hours": 2.0, "type": "adventure"},
        ],
        "food_descriptions": {
            "breakfast": ["Pongal with Coconut Chutney", "Idiyappam & Egg Curry", "Bread Omelette", "Puttu & Banana"],
            "lunch": ["Kerala Meals", "South Indian Thali", "Fish Curry Rice", "Chicken Biryani"],
            "dinner": ["Kerala Parotta & Beef Fry", "Multi-cuisine Dinner", "South Indian Thali", "Grilled Chicken with Rice"],
        },
        "distances_between": {
            ("Tea Museum", "Pothamedu Viewpoint"): 4.0,
            ("Pothamedu Viewpoint", "Attukal Waterfalls"): 5.0,
            ("Attukal Waterfalls", "Eravikulam National Park"): 6.0,
            ("Eravikulam National Park", "Mattupetty Dam"): 3.0,
            ("Mattupetty Dam", "Echo Point"): 5.0,
            ("Echo Point", "Kundala Lake"): 7.0,
            ("Kundala Lake", "Top Station"): 12.0,
            ("Kundala Lake", "Chinnakanal Waterfalls"): 4.0,
            ("Rose Garden", "Tea Museum"): 2.0,
        },
    },

    "Coorg": {
        "places": [
            {"name": "Abbey Falls", "type": "waterfall", "entry_cost": 15, "duration_hours": 1.0,
             "description": "Stunning waterfall surrounded by spice plantations", "distance_from_center_km": 8},
            {"name": "Raja's Seat", "type": "viewpoint", "entry_cost": 10, "duration_hours": 1.0,
             "description": "Garden viewpoint where Coorg kings watched sunsets", "distance_from_center_km": 1},
            {"name": "Talacauvery", "type": "temple", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Origin of River Cauvery, sacred temple", "distance_from_center_km": 44},
            {"name": "Dubare Elephant Camp", "type": "wildlife", "entry_cost": 60, "duration_hours": 2.0,
             "description": "Elephant bathing and interaction experience", "distance_from_center_km": 28},
            {"name": "Namdroling Monastery (Golden Temple)", "type": "temple", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Largest Tibetan Buddhist monastery in India", "distance_from_center_km": 34},
            {"name": "Mandalpatti Peak", "type": "viewpoint", "entry_cost": 50, "duration_hours": 2.0,
             "description": "Jeep ride to misty peak with panoramic views", "distance_from_center_km": 20},
            {"name": "Iruppu Falls", "type": "waterfall", "entry_cost": 15, "duration_hours": 1.5,
             "description": "Sacred waterfall near Brahmagiri Hills", "distance_from_center_km": 48},
            {"name": "Omkareshwara Temple", "type": "temple", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Unique blend of Gothic and Islamic architecture", "distance_from_center_km": 1},
            {"name": "Nisargadhama", "type": "nature", "entry_cost": 15, "duration_hours": 1.5,
             "description": "Island formed by River Cauvery, bamboo forest", "distance_from_center_km": 28},
            {"name": "Chettalli Coffee Plantation", "type": "plantation", "entry_cost": 100, "duration_hours": 1.5,
             "description": "Coffee plantation tour with tasting", "distance_from_center_km": 12},
        ],
        "activities": [
            {"name": "Jeep Safari to Mandalpatti", "cost": 250, "duration_hours": 3.0, "type": "adventure"},
            {"name": "River Rafting at Barapole", "cost": 400, "duration_hours": 2.0, "type": "adventure"},
            {"name": "Trekking at Tadiandamol", "cost": 100, "duration_hours": 4.0, "type": "adventure"},
            {"name": "Coffee Plantation Walk", "cost": 0, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Elephant Bathing at Dubare", "cost": 60, "duration_hours": 1.0, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Akki Roti & Chutney", "Pandi Curry with Rice Roti", "Kodava Dosai", "Bread Omelette"],
            "lunch": ["Coorgi Non-Veg Meals", "Pork Curry Rice", "South Indian Thali", "Mushroom Curry Meals"],
            "dinner": ["Coorgi Chicken Curry", "Bamboo Shoot Curry", "Multi-cuisine Dinner", "Tandoori & Naan"],
        },
        "distances_between": {
            ("Raja's Seat", "Abbey Falls"): 8.0,
            ("Abbey Falls", "Mandalpatti Peak"): 15.0,
            ("Raja's Seat", "Omkareshwara Temple"): 1.0,
            ("Omkareshwara Temple", "Chettalli Coffee Plantation"): 12.0,
            ("Dubare Elephant Camp", "Nisargadhama"): 3.0,
            ("Namdroling Monastery (Golden Temple)", "Dubare Elephant Camp"): 20.0,
            ("Talacauvery", "Iruppu Falls"): 35.0,
        },
    },

    "Ooty": {
        "places": [
            {"name": "Botanical Garden", "type": "garden", "entry_cost": 50, "duration_hours": 1.5,
             "description": "160-year-old garden with rare plant species", "distance_from_center_km": 1},
            {"name": "Ooty Lake", "type": "lake", "entry_cost": 30, "duration_hours": 1.5,
             "description": "Artificial lake with boating facilities", "distance_from_center_km": 2},
            {"name": "Doddabetta Peak", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Highest peak in Nilgiris at 2637m", "distance_from_center_km": 10},
            {"name": "Rose Garden", "type": "garden", "entry_cost": 30, "duration_hours": 1.0,
             "description": "20,000+ rose varieties in terraced garden", "distance_from_center_km": 4},
            {"name": "Pykara Lake & Falls", "type": "waterfall", "entry_cost": 15, "duration_hours": 2.0,
             "description": "Scenic lake and waterfall with boating", "distance_from_center_km": 20},
            {"name": "Avalanche Lake", "type": "lake", "entry_cost": 30, "duration_hours": 2.0,
             "description": "Pristine lake formed by a landslide", "distance_from_center_km": 28},
            {"name": "Tea Factory", "type": "museum", "entry_cost": 20, "duration_hours": 1.0,
             "description": "See tea processing and taste fresh varieties", "distance_from_center_km": 3},
            {"name": "Deer Park", "type": "wildlife", "entry_cost": 25, "duration_hours": 1.0,
             "description": "Deer and other animals in natural setting", "distance_from_center_km": 3},
            {"name": "Emerald Lake", "type": "lake", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Serene lake surrounded by tea estates", "distance_from_center_km": 25},
            {"name": "Pine Forest", "type": "nature", "entry_cost": 10, "duration_hours": 1.0,
             "description": "Dense pine forest perfect for walks", "distance_from_center_km": 15},
        ],
        "activities": [
            {"name": "Toy Train Ride", "cost": 60, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Boating at Ooty Lake", "cost": 50, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Horse Riding", "cost": 100, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Trekking to Doddabetta", "cost": 0, "duration_hours": 2.0, "type": "adventure"},
            {"name": "Village Tour", "cost": 80, "duration_hours": 2.0, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Fresh Bread & Jam", "Omelette & Toast", "Idli & Sambar", "Poori & Bhaji"],
            "lunch": ["Nilgiri Thali", "Veg Meals", "Biryani", "Chinese Noodles"],
            "dinner": ["Multi-cuisine Buffet", "Tandoori Dinner", "Continental Spread", "South Indian Thali"],
        },
        "distances_between": {
            ("Botanical Garden", "Ooty Lake"): 2.0,
            ("Ooty Lake", "Rose Garden"): 3.5,
            ("Rose Garden", "Tea Factory"): 2.0,
            ("Tea Factory", "Deer Park"): 1.5,
            ("Doddabetta Peak", "Botanical Garden"): 10.0,
            ("Pykara Lake & Falls", "Pine Forest"): 8.0,
        },
    },

    "Goa": {
        "places": [
            {"name": "Baga Beach", "type": "beach", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Popular beach with water sports and nightlife", "distance_from_center_km": 10},
            {"name": "Fort Aguada", "type": "fort", "entry_cost": 0, "duration_hours": 1.0,
             "description": "17th-century Portuguese fort with lighthouse", "distance_from_center_km": 12},
            {"name": "Basilica of Bom Jesus", "type": "heritage", "entry_cost": 0, "duration_hours": 1.0,
             "description": "UNESCO World Heritage church", "distance_from_center_km": 9},
            {"name": "Dudhsagar Falls", "type": "waterfall", "entry_cost": 400, "duration_hours": 4.0,
             "description": "Majestic 4-tier waterfall on Karnataka border", "distance_from_center_km": 60},
            {"name": "Calangute Beach", "type": "beach", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Queen of Beaches – biggest and most popular", "distance_from_center_km": 15},
            {"name": "Se Cathedral", "type": "heritage", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Largest church in Asia, Old Goa", "distance_from_center_km": 9},
            {"name": "Anjuna Flea Market", "type": "heritage", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Famous Wednesday market for souvenirs", "distance_from_center_km": 18},
            {"name": "Chapora Fort", "type": "fort", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Iconic Dil Chahta Hai fort with sunset views", "distance_from_center_km": 20},
            {"name": "Palolem Beach", "type": "beach", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Crescent-shaped beach in South Goa", "distance_from_center_km": 40},
            {"name": "Spice Plantation", "type": "plantation", "entry_cost": 400, "duration_hours": 2.0,
             "description": "Tour of spice gardens with lunch", "distance_from_center_km": 25},
        ],
        "activities": [
            {"name": "Water Sports at Baga", "cost": 300, "duration_hours": 1.0, "type": "adventure"},
            {"name": "Scuba Diving", "cost": 3000, "duration_hours": 2.0, "type": "adventure"},
            {"name": "Dolphin Watching Cruise", "cost": 200, "duration_hours": 1.5, "type": "leisure"},
            {"name": "Casino Visit", "cost": 2000, "duration_hours": 3.0, "type": "leisure"},
            {"name": "Kayaking in Backwaters", "cost": 500, "duration_hours": 1.5, "type": "adventure"},
        ],
        "food_descriptions": {
            "breakfast": ["Goan Poi Bread & Omelette", "Pao Bhaji", "Continental Breakfast", "Fresh Fruit Platter"],
            "lunch": ["Fish Thali (Goan Style)", "Prawn Curry Rice", "North Indian Thali", "Beach Shack Meal"],
            "dinner": ["Goan Vindaloo", "Seafood Platter", "Multi-cuisine Buffet", "BBQ by the Beach"],
        },
        "distances_between": {
            ("Baga Beach", "Calangute Beach"): 3.0,
            ("Calangute Beach", "Fort Aguada"): 5.0,
            ("Fort Aguada", "Chapora Fort"): 12.0,
            ("Basilica of Bom Jesus", "Se Cathedral"): 0.5,
            ("Baga Beach", "Anjuna Flea Market"): 8.0,
        },
    },

    "Wayanad": {
        "places": [
            {"name": "Edakkal Caves", "type": "heritage", "entry_cost": 40, "duration_hours": 2.0,
             "description": "Ancient rock art cave dating back 6000 years", "distance_from_center_km": 12},
            {"name": "Banasura Sagar Dam", "type": "dam", "entry_cost": 20, "duration_hours": 1.5,
             "description": "Largest earth dam in India, scenic views", "distance_from_center_km": 21},
            {"name": "Chembra Peak", "type": "viewpoint", "entry_cost": 50, "duration_hours": 3.0,
             "description": "Heart-shaped lake on trek to highest peak in Wayanad", "distance_from_center_km": 8},
            {"name": "Soochipara Falls", "type": "waterfall", "entry_cost": 30, "duration_hours": 1.5,
             "description": "3-tier waterfall with natural pool for swimming", "distance_from_center_km": 22},
            {"name": "Thirunelli Temple", "type": "temple", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Ancient Vishnu temple in forest setting", "distance_from_center_km": 32},
            {"name": "Meenmutty Falls", "type": "waterfall", "entry_cost": 20, "duration_hours": 2.0,
             "description": "Largest waterfall in Wayanad requiring a trek", "distance_from_center_km": 29},
            {"name": "Wayanad Wildlife Sanctuary", "type": "wildlife", "entry_cost": 75, "duration_hours": 2.5,
             "description": "Part of Nilgiri Biosphere Reserve", "distance_from_center_km": 16},
            {"name": "Pookode Lake", "type": "lake", "entry_cost": 20, "duration_hours": 1.0,
             "description": "Freshwater lake surrounded by forest", "distance_from_center_km": 3},
            {"name": "Kuruvadweep (Kuruva Island)", "type": "nature", "entry_cost": 50, "duration_hours": 2.0,
             "description": "River delta island with unique ecosystem", "distance_from_center_km": 17},
        ],
        "activities": [
            {"name": "Bamboo Rafting at Banasura", "cost": 100, "duration_hours": 1.0, "type": "adventure"},
            {"name": "Jungle Safari", "cost": 150, "duration_hours": 2.0, "type": "adventure"},
            {"name": "Zipline Adventure", "cost": 300, "duration_hours": 0.5, "type": "adventure"},
            {"name": "Village Walk", "cost": 50, "duration_hours": 1.5, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Puttu & Kadala", "Appam & Stew", "Idiyappam & Curry", "Dosa & Chutney"],
            "lunch": ["Wayanad Special Meals", "Bamboo Biryani", "Kerala Fish Meals", "Veg Sadya"],
            "dinner": ["Tribal Cuisine", "Kerala Parotta & Curry", "BBQ Night", "Rice & Curry"],
        },
        "distances_between": {
            ("Pookode Lake", "Edakkal Caves"): 12.0,
            ("Edakkal Caves", "Soochipara Falls"): 15.0,
            ("Soochipara Falls", "Meenmutty Falls"): 12.0,
            ("Banasura Sagar Dam", "Thirunelli Temple"): 25.0,
            ("Chembra Peak", "Pookode Lake"): 6.0,
            ("Wayanad Wildlife Sanctuary", "Kuruvadweep (Kuruva Island)"): 10.0,
        },
    },

    "Alleppey": {
        "places": [
            {"name": "Alleppey Backwaters", "type": "backwater", "entry_cost": 0, "duration_hours": 4.0,
             "description": "Famous Kerala backwater cruise on houseboats", "distance_from_center_km": 2},
            {"name": "Alappuzha Beach", "type": "beach", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Historic beach with old lighthouse", "distance_from_center_km": 1},
            {"name": "Marari Beach", "type": "beach", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Secluded beach with fishing village vibes", "distance_from_center_km": 11},
            {"name": "Pathiramanal Island", "type": "nature", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Island of midnight sands with migratory birds", "distance_from_center_km": 15},
            {"name": "Krishnapuram Palace", "type": "heritage", "entry_cost": 20, "duration_hours": 1.0,
             "description": "18th-century palace with mural paintings", "distance_from_center_km": 47},
            {"name": "Revi Karunakaran Museum", "type": "museum", "entry_cost": 130, "duration_hours": 1.0,
             "description": "Rare collection of art, crystals, and antiques", "distance_from_center_km": 1},
        ],
        "activities": [
            {"name": "Houseboat Cruise", "cost": 500, "duration_hours": 6.0, "type": "leisure"},
            {"name": "Canoe Ride through Canals", "cost": 80, "duration_hours": 2.0, "type": "leisure"},
            {"name": "Snake Boat Race (seasonal)", "cost": 0, "duration_hours": 2.0, "type": "leisure"},
            {"name": "Fishing with Locals", "cost": 100, "duration_hours": 1.5, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Appam with Fish Curry", "Puttu & Banana", "Idli & Sambar", "Kerala Parotta & Egg"],
            "lunch": ["Karimeen Fry Meals", "Kerala Sadya", "Fish Biryani", "Prawns Curry Rice"],
            "dinner": ["Houseboat Dinner", "Kerala Parotta & Chicken", "Sea Food Platter", "Traditional Rice & Curry"],
        },
        "distances_between": {
            ("Alappuzha Beach", "Alleppey Backwaters"): 2.0,
            ("Alleppey Backwaters", "Pathiramanal Island"): 15.0,
            ("Alappuzha Beach", "Marari Beach"): 12.0,
            ("Revi Karunakaran Museum", "Alappuzha Beach"): 1.0,
        },
    },

    "Mysore": {
        "places": [
            {"name": "Mysore Palace", "type": "heritage", "entry_cost": 70, "duration_hours": 2.0,
             "description": "Magnificent royal palace with Indo-Saracenic architecture", "distance_from_center_km": 0},
            {"name": "Chamundi Hills", "type": "temple", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Hilltop temple with Nandi statue and city views", "distance_from_center_km": 13},
            {"name": "Brindavan Gardens", "type": "garden", "entry_cost": 40, "duration_hours": 1.5,
             "description": "Musical fountain garden by KRS Dam", "distance_from_center_km": 21},
            {"name": "St. Philomena's Cathedral", "type": "heritage", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Neo-Gothic style cathedral, one of tallest churches in Asia", "distance_from_center_km": 3},
            {"name": "Mysore Zoo", "type": "wildlife", "entry_cost": 60, "duration_hours": 2.0,
             "description": "One of the oldest and best zoos in India", "distance_from_center_km": 1},
            {"name": "Devaraja Market", "type": "heritage", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Century-old market with flowers, spices, and silk", "distance_from_center_km": 0.5},
            {"name": "Ranganathittu Bird Sanctuary", "type": "wildlife", "entry_cost": 50, "duration_hours": 1.5,
             "description": "River island bird sanctuary with boat rides", "distance_from_center_km": 18},
            {"name": "Srirangapatna", "type": "heritage", "entry_cost": 20, "duration_hours": 2.0,
             "description": "Tipu Sultan's island fort and summer palace", "distance_from_center_km": 15},
        ],
        "activities": [
            {"name": "Sound & Light Show at Palace", "cost": 50, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Boat Ride at Ranganathittu", "cost": 60, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Sand Sculpture Museum Visit", "cost": 80, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Silk Shopping at Devaraja", "cost": 0, "duration_hours": 1.0, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Mysore Masala Dosa", "Idli Vada Sambar", "Filter Coffee & Buns", "Poori Sagu"],
            "lunch": ["Mysore Thali", "Biryani", "North Karnataka Meals", "Ragi Mudde Meals"],
            "dinner": ["Mysore Pak Dinner", "Multi-cuisine Buffet", "Andhra Meals", "Chinese Dinner"],
        },
        "distances_between": {
            ("Mysore Palace", "Chamundi Hills"): 13.0,
            ("Mysore Palace", "Mysore Zoo"): 1.5,
            ("Mysore Palace", "Devaraja Market"): 1.0,
            ("Mysore Palace", "St. Philomena's Cathedral"): 3.0,
            ("Brindavan Gardens", "Srirangapatna"): 8.0,
            ("Srirangapatna", "Ranganathittu Bird Sanctuary"): 5.0,
        },
    },

    "Kodaikanal": {
        "places": [
            {"name": "Kodaikanal Lake", "type": "lake", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Star-shaped man-made lake, heart of Kodaikanal", "distance_from_center_km": 0},
            {"name": "Coaker's Walk", "type": "viewpoint", "entry_cost": 10, "duration_hours": 1.0,
             "description": "Paved pedestrian path with valley views", "distance_from_center_km": 1},
            {"name": "Pillar Rocks", "type": "viewpoint", "entry_cost": 15, "duration_hours": 0.5,
             "description": "Three granite pillars rising 122m high", "distance_from_center_km": 7},
            {"name": "Bryant Park", "type": "garden", "entry_cost": 30, "duration_hours": 1.0,
             "description": "Botanical garden with glass house", "distance_from_center_km": 0.5},
            {"name": "Green Valley View", "type": "viewpoint", "entry_cost": 10, "duration_hours": 0.5,
             "description": "Breathtaking view of Vaigai Dam reservoir", "distance_from_center_km": 5},
            {"name": "Silver Cascade Falls", "type": "waterfall", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Shimmering waterfall on Kodai-Madurai road", "distance_from_center_km": 8},
            {"name": "Bear Shola Falls", "type": "waterfall", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Seasonal falls in dense forest", "distance_from_center_km": 2},
            {"name": "Pine Forest", "type": "nature", "entry_cost": 10, "duration_hours": 1.0,
             "description": "Dense pine woodland perfect for walks", "distance_from_center_km": 5},
            {"name": "Dolphin's Nose", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Flat rock projecting over 6500ft drop", "distance_from_center_km": 8},
        ],
        "activities": [
            {"name": "Boating at Kodaikanal Lake", "cost": 50, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Cycling around the Lake", "cost": 60, "duration_hours": 1.0, "type": "leisure"},
            {"name": "Horse Riding at Lake", "cost": 100, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Trekking to Dolphin's Nose", "cost": 0, "duration_hours": 2.0, "type": "adventure"},
        ],
        "food_descriptions": {
            "breakfast": ["Dosai & Chutney", "Bread Omelette", "Pongal", "Poori & Bhaji"],
            "lunch": ["South Indian Meals", "Pazhani Panchamirtham", "Chinese Rice", "Biryani"],
            "dinner": ["Multi-cuisine Dinner", "North Indian Thali", "BBQ Night", "Parotta & Chicken"],
        },
        "distances_between": {
            ("Kodaikanal Lake", "Bryant Park"): 0.5,
            ("Kodaikanal Lake", "Coaker's Walk"): 1.0,
            ("Coaker's Walk", "Green Valley View"): 4.5,
            ("Green Valley View", "Pillar Rocks"): 3.0,
            ("Pillar Rocks", "Pine Forest"): 3.0,
            ("Pine Forest", "Dolphin's Nose"): 5.0,
        },
    },

    "Thekkady": {
        "places": [
            {"name": "Periyar Wildlife Sanctuary", "type": "wildlife", "entry_cost": 50, "duration_hours": 3.0,
             "description": "Famous tiger reserve with elephant sightings", "distance_from_center_km": 4},
            {"name": "Periyar Lake", "type": "lake", "entry_cost": 200, "duration_hours": 2.0,
             "description": "Boat cruise to see wildlife on shore", "distance_from_center_km": 4},
            {"name": "Spice Plantation Tour", "type": "plantation", "entry_cost": 200, "duration_hours": 2.0,
             "description": "Tour of cardamom, pepper and vanilla plantations", "distance_from_center_km": 3},
            {"name": "Chellarkovil", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Village viewpoint overlooking Tamil Nadu plains", "distance_from_center_km": 15},
            {"name": "Mangala Devi Temple", "type": "temple", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Ancient temple in deep forest (seasonal access)", "distance_from_center_km": 18},
            {"name": "Mudra Kadai", "type": "heritage", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Traditional handicrafts and tribal artifacts", "distance_from_center_km": 1},
        ],
        "activities": [
            {"name": "Bamboo Rafting", "cost": 100, "duration_hours": 3.0, "type": "adventure"},
            {"name": "Jungle Night Patrol", "cost": 80, "duration_hours": 3.0, "type": "adventure"},
            {"name": "Periyar Tiger Trail", "cost": 300, "duration_hours": 6.0, "type": "adventure"},
            {"name": "Kathakali Dance Show", "cost": 150, "duration_hours": 1.5, "type": "leisure"},
            {"name": "Martial Arts (Kalaripayattu)", "cost": 150, "duration_hours": 1.0, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Appam & Stew", "Puttu & Kadala", "Eggs & Parotta", "Idiyappam & Kurma"],
            "lunch": ["Kerala Fish Thali", "Spice Plantation Lunch", "Veg Sadya", "Chicken Biryani"],
            "dinner": ["Seafood Dinner", "Kerala Parotta & Curry", "Campfire BBQ", "Traditional Sadya"],
        },
        "distances_between": {
            ("Periyar Wildlife Sanctuary", "Spice Plantation Tour"): 3.0,
            ("Spice Plantation Tour", "Chellarkovil"): 14.0,
            ("Periyar Wildlife Sanctuary", "Periyar Lake"): 1.0,
            ("Periyar Lake", "Mangala Devi Temple"): 16.0,
        },
    },

    "Chikmagalur": {
        "places": [
            {"name": "Mullayanagiri Peak", "type": "viewpoint", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Highest peak in Karnataka at 1930m", "distance_from_center_km": 22},
            {"name": "Baba Budangiri", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Sacred hill with Dargah and stunning views", "distance_from_center_km": 25},
            {"name": "Hebbe Falls", "type": "waterfall", "entry_cost": 0, "duration_hours": 2.0,
             "description": "Two-stage waterfall in coffee estate", "distance_from_center_km": 28},
            {"name": "Z Point", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Zig-zag road viewpoint with valley panorama", "distance_from_center_km": 20},
            {"name": "Coffee Museum", "type": "museum", "entry_cost": 50, "duration_hours": 1.0,
             "description": "History and process of coffee making", "distance_from_center_km": 2},
            {"name": "Hirekolale Lake", "type": "lake", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Peaceful lake with mountain backdrop", "distance_from_center_km": 6},
            {"name": "Kudremukh National Park", "type": "wildlife", "entry_cost": 50, "duration_hours": 3.0,
             "description": "UNESCO heritage site with rich biodiversity", "distance_from_center_km": 50},
        ],
        "activities": [
            {"name": "Coffee Plantation Tour", "cost": 100, "duration_hours": 1.5, "type": "leisure"},
            {"name": "Jeep Ride to Hebbe Falls", "cost": 200, "duration_hours": 2.0, "type": "adventure"},
            {"name": "Trekking to Mullayanagiri", "cost": 0, "duration_hours": 3.0, "type": "adventure"},
            {"name": "Camp Fire Evening", "cost": 100, "duration_hours": 2.0, "type": "leisure"},
        ],
        "food_descriptions": {
            "breakfast": ["Filter Coffee & Buns", "Akki Roti Combo", "Dosa Platter", "Poha & Upma"],
            "lunch": ["Malnad Meals", "Gowda Cuisine", "Biryani", "North Karnataka Thali"],
            "dinner": ["BBQ Night", "Multi-cuisine Dinner", "Dum Biryani", "Tandoori Spread"],
        },
        "distances_between": {
            ("Coffee Museum", "Hirekolale Lake"): 5.0,
            ("Hirekolale Lake", "Mullayanagiri Peak"): 18.0,
            ("Mullayanagiri Peak", "Baba Budangiri"): 6.0,
            ("Baba Budangiri", "Z Point"): 8.0,
            ("Z Point", "Hebbe Falls"): 12.0,
        },
    },

    "Hampi": {
        "places": [
            {"name": "Virupaksha Temple", "type": "temple", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Functioning temple since 7th century, UNESCO site", "distance_from_center_km": 0},
            {"name": "Vitthala Temple (Stone Chariot)", "type": "heritage", "entry_cost": 40, "duration_hours": 1.5,
             "description": "Iconic stone chariot and musical pillars", "distance_from_center_km": 3},
            {"name": "Elephant Stables", "type": "heritage", "entry_cost": 30, "duration_hours": 0.5,
             "description": "Indo-Islamic royal elephant quarters", "distance_from_center_km": 2},
            {"name": "Lotus Mahal", "type": "heritage", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Ornate palace in the royal zenana enclosure", "distance_from_center_km": 2},
            {"name": "Matanga Hill", "type": "viewpoint", "entry_cost": 0, "duration_hours": 1.5,
             "description": "Panoramic sunrise/sunset views of Hampi ruins", "distance_from_center_km": 1},
            {"name": "Hemakuta Hill Temple", "type": "temple", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Cluster of ancient temples on hilltop", "distance_from_center_km": 0.5},
            {"name": "Queen's Bath", "type": "heritage", "entry_cost": 0, "duration_hours": 0.5,
             "description": "Royal bathing chamber with balconies", "distance_from_center_km": 2},
            {"name": "Tungabhadra River", "type": "nature", "entry_cost": 0, "duration_hours": 1.0,
             "description": "Sacred river with coracle rides", "distance_from_center_km": 0.5},
        ],
        "activities": [
            {"name": "Coracle Ride on Tungabhadra", "cost": 100, "duration_hours": 0.5, "type": "leisure"},
            {"name": "Sunrise Trek to Matanga Hill", "cost": 0, "duration_hours": 1.5, "type": "adventure"},
            {"name": "Cycling through Ruins", "cost": 60, "duration_hours": 2.0, "type": "leisure"},
            {"name": "Boulder Climbing", "cost": 200, "duration_hours": 2.0, "type": "adventure"},
        ],
        "food_descriptions": {
            "breakfast": ["Mango Lassi & Toast", "Banana Pancakes", "Thatte Idli", "Fresh Juice & Sandwich"],
            "lunch": ["North Karnataka Meals", "Israeli Cuisine", "Biryani", "Falafel Plate"],
            "dinner": ["Rooftop Dinner", "Tandoori Platter", "South Indian Thali", "Multi-cuisine"],
        },
        "distances_between": {
            ("Virupaksha Temple", "Hemakuta Hill Temple"): 0.5,
            ("Hemakuta Hill Temple", "Matanga Hill"): 1.0,
            ("Virupaksha Temple", "Vitthala Temple (Stone Chariot)"): 3.0,
            ("Elephant Stables", "Lotus Mahal"): 0.3,
            ("Queen's Bath", "Elephant Stables"): 0.5,
        },
    },
}

_DESTINATION_KEY_BY_LOWER = {k.lower(): k for k in DESTINATION_PLACES.keys()}


def _resolve_destination_key(destination):
    """Resolve destination name to canonical key using case-insensitive matching."""
    if not destination:
        return destination
    if destination in DESTINATION_PLACES:
        return destination
    return _DESTINATION_KEY_BY_LOWER.get(str(destination).strip().lower(), destination)


# ── Helper to get distance between two places (from knowledge base) ──
def get_distance_between(destination, place_a, place_b):
    """Get known distance between two places in a destination.
    Returns distance_km or None if not known.
    """
    destination = _resolve_destination_key(destination)
    dest_data = DESTINATION_PLACES.get(destination, {})
    distances = dest_data.get("distances_between", {})

    # Check both orderings
    dist = distances.get((place_a, place_b))
    if dist is not None:
        return dist
    dist = distances.get((place_b, place_a))
    if dist is not None:
        return dist
    return None


def get_all_places(destination):
    """Get all known places for a destination from the knowledge base."""
    destination = _resolve_destination_key(destination)
    dest_data = DESTINATION_PLACES.get(destination, {})
    return dest_data.get("places", [])


def get_all_activities(destination):
    """Get all known activities for a destination from the knowledge base."""
    destination = _resolve_destination_key(destination)
    dest_data = DESTINATION_PLACES.get(destination, {})
    return dest_data.get("activities", [])


def get_food_descriptions(destination):
    """Get food descriptions for a destination."""
    destination = _resolve_destination_key(destination)
    dest_data = DESTINATION_PLACES.get(destination, {})
    return dest_data.get("food_descriptions", {
        "breakfast": ["South Indian Breakfast", "Local Breakfast", "Continental Breakfast"],
        "lunch": ["Local Meals", "Traditional Thali", "Biryani"],
        "dinner": ["Multi-cuisine Dinner", "Local Special Dinner", "BBQ Dinner"],
    })


def estimate_route_distance(destination, places_list):
    """Estimate total route distance for a list of place names in a destination.

    Uses knowledge base distances where known, estimates for unknown pairs.
    Returns total_km and list of route segments.
    """
    if len(places_list) < 2:
        return 0, []

    destination = _resolve_destination_key(destination)
    dest_data = DESTINATION_PLACES.get(destination, {})
    all_places = {p["name"]: p for p in dest_data.get("places", [])}

    segments = []
    total_km = 0

    for i in range(len(places_list) - 1):
        from_place = places_list[i]
        to_place = places_list[i + 1]

        dist = get_distance_between(destination, from_place, to_place)
        if dist is None:
            # Estimate from center distances
            from_center = all_places.get(from_place, {}).get("distance_from_center_km", 5)
            to_center = all_places.get(to_place, {}).get("distance_from_center_km", 5)
            # Triangle inequality heuristic
            dist = round(abs(from_center - to_center) + 2, 1)  # +2 for non-direct routes

        segments.append({
            "from": from_place,
            "to": to_place,
            "distance_km": dist,
        })
        total_km += dist

    return round(total_km, 1), segments
