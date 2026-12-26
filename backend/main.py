import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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
    alert = ""
    if req.day.lower() == "monday":
        alert = "Note: सोमवार को पटना के ज़्यादातर म्यूज़ियम और पार्क बंद रहते हैं, इसलिए सिर्फ खुली हुई जगहें चुनी गई हैं।"

    return {
        "day": req.day,
        "alert": alert,
        "total_places": len(itinerary),
        "itinerary": itinerary
    }
