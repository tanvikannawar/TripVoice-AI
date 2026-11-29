
# TripVoice AI - Interest-Based Recommendation Engine


# -----------------------------------
# INTEREST KEYWORDS
# -----------------------------------

INTEREST_KEYWORDS = {
    "history": [
        "fort", "palace", "museum", "monument",
        "tomb", "mahal", "heritage", "historic",
        "memorial", "gate"
    ],

    "forts": [
        "fort", "garh", "qila", "quila"
    ],

    "palaces": [
        "palace", "mahal", "royal", "haveli"
    ],

    "nature": [
        "nature", "garden", "park", "lake",
        "talao", "talav", "waterfall", "hill",
        "forest", "viewpoint", "beach", "sea",
        "coast", "shore", "botanical",
        "wildlife", "sanctuary"
    ],

    "religious": [
        "temple", "mandir", "masjid", "mosque",
        "church", "gurudwara", "shrine"
    ],

    "museums": [
        "museum", "gallery", "exhibition"
    ],

    "beaches": [
        "beach", "coast", "shore"
    ],

    "shopping": [
        "market", "bazaar", "mall"
    ]
}


# -----------------------------------
# INTEREST CATEGORIES
# -----------------------------------

INTEREST_CATEGORIES = {
    "history": ["monument", "castle", "museum"],
    "forts": ["castle"],
    "palaces": ["castle"],
    "nature": ["park", "garden", "viewpoint", "beach"],
    "religious": ["place_of_worship"],
    "museums": ["museum"],
    "beaches": ["beach"],
    "shopping": ["marketplace"],
    "sightseeing": ["attraction", "viewpoint"]
}


# -----------------------------------
# BASIC RECOMMENDATION FUNCTION
# -----------------------------------

def recommend_places(places, interests, limit=20):
    """
    Recommend tourist places based on attraction names.
    Used as a fallback when metadata is unavailable.
    """

    normalized_interests = [
        interest.strip().lower()
        for interest in interests
    ]

    ranked_places = []

    for place in places:

        place_name = place.lower()
        score = 0

        for interest in normalized_interests:

            keywords = INTEREST_KEYWORDS.get(interest, [])

            for keyword in keywords:
                if keyword in place_name:
                    score += 3

        ranked_places.append({
            "name": place,
            "score": score
        })

    ranked_places.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    matching_places = [
        item["name"]
        for item in ranked_places
        if item["score"] > 0
    ]

    return matching_places[:limit]


# -----------------------------------
# METADATA-BASED RECOMMENDATIONS
# -----------------------------------

def recommend_places_with_metadata(places, interests, limit=20):
    """
    Recommend tourist attractions using:
    1. Attraction names
    2. Attraction categories
    3. Existing importance scores
    4. Additional nature ranking rules
    """

    if not interests or not places:
        return []

    interests = [
        interest.strip().lower()
        for interest in interests
    ]

    scored_places = []

    for place in places:

        name = place.get("name", "").lower()
        category = place.get("category", "").lower()

        score = place.get("score", 0)
        interest_score = 0

        # -----------------------------------
        # NATURE ATTRACTION RANKING
        # -----------------------------------

        if "nature" in interests:

            important_nature_keywords = [
                "botanical",
                "public garden",
                "national park",
                "wildlife",
                "sanctuary",
                "lake",
                "viewpoint",
                "rose garden",
                "rani garden"
            ]

            for keyword in important_nature_keywords:
                if keyword in name:
                    score += 8

            # Lower priority for residential parks
            low_priority_keywords = [
                "colony",
                "society",
                "residential"
            ]

            for keyword in low_priority_keywords:
                if keyword in name:
                    score -= 5

        # -----------------------------------
        # INTEREST MATCHING
        # -----------------------------------

        for interest in interests:

            keywords = INTEREST_KEYWORDS.get(
                interest, []
            )

            # Match attraction names
            for keyword in keywords:
                if keyword in name:
                    interest_score += 3

            # Match attraction categories
            categories = INTEREST_CATEGORIES.get(
                interest, []
            )

            if category in categories:
                interest_score += 5

        # Keep only matching attractions
        if interest_score > 0:
            final_score = score + interest_score

            scored_places.append(
                (final_score, place)
            )

    # Highest-ranked attractions first
    scored_places.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return [
        place
        for score, place in scored_places[:limit]
    ]
