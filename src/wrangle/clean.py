import re

ROLE_MAP = {
    # Songwriting
    "written-by": "Songwriter",
    "written by": "Songwriter",
    "composed by": "Songwriter",
    "music by": "Songwriter",
    "lyrics by": "Songwriter",
    "songwriter": "Songwriter",

    # Arranging
    "arranged by": "Arranger",
    "arranger": "Arranger",

    # Vocals
    "vocals": "Lead Vocals",
    "lead vocals": "Lead Vocals",
    "voice": "Lead Vocals",
    "featuring": "Featured Vocalist",
    "backing vocals": "Coro",
    "coro": "Coro",
    "chorus": "Coro",

    # Brass and winds
    "trombone": "Trombone",
    "trumpet": "Trumpet",
    "flugelhorn": "Flugelhorn",
    "saxophone": "Saxophone",
    "tenor saxophone": "Saxophone",
    "alto saxophone": "Saxophone",
    "baritone saxophone": "Saxophone",
    "flute": "Flute",

    # Rhythm section
    "piano": "Piano",
    "bass": "Bass",
    "electric bass": "Bass",
    "acoustic bass": "Bass",
    "double bass": "Bass",
    "cuatro": "Cuatro",
    "tres": "Tres",
    "guitar": "Guitar",
    "vibraphone": "Vibraphone",

    # Percussion
    "congas": "Congas",
    "conga": "Congas",
    "bongos": "Bongos",
    "bongo": "Bongos",
    "timbales": "Timbales",
    "timbal": "Timbales",
    "percussion": "Percussion",
    "drums": "Drums",
    "güiro": "Güiro",
    "guiro": "Güiro",
    "maracas": "Maracas",
    "shekere": "Shekere",

    # Production
    "producer": "Producer",
    "executive-producer": "Producer",
    "executive producer": "Producer",
    "co-producer": "Producer",
    "engineer": "Engineer",
    "recorded by": "Engineer",
    "mixed by": "Mixing Engineer",
    "mastered by": "Mastering Engineer",

    # Non-musical
    "liner notes": "Liner Notes",
    "photography by": "Artwork",
    "design": "Artwork",
    "art direction": "Artwork",
    "artwork": "Artwork",

    # Main credits
    "main artist": "Main Artist",
    "accompanied by": "Accompanied By",
}

def clean_name(name):
    pattern = r"\s*\(\d+\)$"
    processed_name = re.sub(pattern, "", name)
    processed_name = processed_name.strip()
    
    # use re.sub(pattern, replacement, text) to replace the pattern with ""
    # then strip any leftover whitespace from the ends
    return processed_name

def normalize_role(raw):
    extract_pattern = r"\[[^\]]*\]"
    
    cleaned = re.sub(extract_pattern, "", raw)
    cleaned = cleaned.strip().lower()
    
    return ROLE_MAP.get(cleaned, cleaned.title())

def split_roles(raw):

    # 3. normalize_role each piece, skipping empty pieces
    # 4. return the list
    extract_pattern = r"\[[^\]]*\]"
    
    cleaned = re.sub(extract_pattern, "", raw)
    cleaned = cleaned.split(",")
    
    processed_list = [normalize_role(role) for role in cleaned if role.strip]
    
    return processed_list