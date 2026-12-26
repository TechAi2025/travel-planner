import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os, math, json
import urllib.request, urllib.parse

GOOGLE_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
COORDS_CACHE = {}

def get_coords(place_name):
    if place_name in COORDS_CACHE:
        return COORDS_CACHE[place_name]
    if not GOOGLE_API_KEY:
        return None
    try:
        q = urllib.parse.quote(f"{place_name}, Patna, Bihar")
        url = f"https://maps.googleapis.com/maps/api/geocode/json?address={q}&key={GOOGLE_API_KEY}"
        with urllib.request.urlopen(url, timeout=3) as resp:
            data = json.loads(resp.read().decode())
            if data.get("status") == "OK":
                loc = data["results"][0]["geometry"]["location"]
                COORDS_CACHE[place_name] = (loc["lat"], loc["lng"])
                return COORDS_CACHE[place_name]
    except Exception:
        pass
    return None

def calc_leg_info(p1, p2):
    c1, c2 = get_coords(p1), get_coords(p2)
    if not c1 or not c2:
        return ""
    R = 6371
    dlat = math.radians(c2[0] - c1[0])
    dlon = math.radians(c2[1] - c1[1])
    a = math.sin(dlat/2)**2 + math.cos(math.radians(c1[0])) * math.cos(math.radians(c2[0])) * math.sin(dlon/2)**2
    dist_km = round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)) * 1.3, 1)
    mins = max(5, int((dist_km / 22) * 60))
    fare = max(30, int(dist_km * 15))
    return f"🚗 Next stop: {dist_km} km • ~{mins} mins • Est. Auto ₹{fare}"
app = FastAPI(title="Patna Travel Planner API")

# Frontend को Backend से कनेक्ट करने के लिए CORS ज़रूरी है
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# JSON डेटा लोड करें
with open("places.json", "r", encoding="utf-8") as f:
    PLACES = json.load(f)

class TripRequest(BaseModel):
    day: str          # जैसे: "Monday", "Sunday"
    vibe: str         # जैसे: "all", "history", "museum", "nature", "spiritual", "park"
    duration: str     # "half_day" या "full_day"

@app.get("/")
def home():
    return {"message": "Patna Travel Planner API is Live!"}

@app.post("/plan-trip")
def plan_trip(req: TripRequest):
    # 1. जो जगहें उस दिन बंद हैं उन्हें हटाओ
    open_places = [
        p for p in PLACES 
        if p["closed_on"].lower() != req.day.lower()
    ]

    # 2. Vibe के हिसाब से फिल्टर करो (अगर "all" नहीं है)
    if req.vibe.lower() != "all":
        filtered = [p for p in open_places if p["category"].lower() == req.vibe.lower()]
        # अगर उस Vibe की जगहें उस दिन बंद हों, तो बाकी खुली जगहें दिखा दो
        if not filtered:
            filtered = open_places
    else:
        filtered = open_places

    # 3. Half Day (2 जगहें) या Full Day (4 जगहें) का स्लॉट बनाओ
    limit = 2 if req.duration == "half_day" else 4
    selected = filtered[:limit]
# Smart Time-of-Day Sorting (Morning -> Afternoon -> Evening)
    def get_time_priority(place):
        text = (place.get("name", "") + " " + place.get("tip", "")).lower()
        if any(k in text for k in ["ganga path", "marine drive", "ghat", "sunset", "शाम", "evening"]):
            return 3  # Evening
        if any(k in text for k in ["museum", "planetarium", "दोपहर", "ac"]):
            return 2  # Afternoon
        return 1      # Morning
    selected.sort(key=get_time_priority)

    time_slots = ["9:30 AM", "12:00 PM", "3:00 PM", "5:30 PM"]
    itinerary = []
    for i, place in enumerate(selected):
        item = place.copy()
        if get_time_priority(place) == 3 and i == len(selected) - 1:
            item["suggested_time"] = "5:30 PM"
        else:
            item["suggested_time"] = time_slots[i]
        itinerary.append(item)
    for i in range(len(itinerary) - 1):
        itinerary[i]["next_leg"] = calc_leg_info(itinerary[i]["name"], itinerary[i + 1]["name"])
    alert = ""
    if req.day.lower() == "monday":
        alert = "Note: सोमवार को पटना के ज़्यादातर म्यूज़ियम और पार्क बंद रहते हैं, इसलिए सिर्फ खुली हुई जगहें चुनी गई हैं।"

    return {
        "day": req.day,
        "alert": alert,
        "total_places": len(itinerary),
        "itinerary": itinerary
    }
