import re

ROLE_MAP = {
    # Songwriting
    "written-by": "Songwriter",
    "written by": "Songwriter",
    "composed by": "Songwriter",
    "music by": "Songwriter",
    "lyrics by": "Songwriter",
    "songwriter": "Songwriter",
    "author": "Songwriter",

    # Arranging and direction
    "arranged by": "Arranger",
    "arranger": "Arranger",
    "directed by": "Musical Director",
    "leader": "Musical Director",
    "conductor": "Musical Director",
    "music director": "Musical Director",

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
    "soprano saxophone": "Saxophone",
    "flute": "Flute",
    "clarinet": "Clarinet",
    "bass clarinet": "Clarinet",
    "reeds": "Reeds",
    "bass trombone": "Trombone",
    "french horn": "French Horn",
    
    # Strings
    "strings": "Strings",
    "cello": "Cello",
    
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
    "synthesizer": "Keyboards",
    "electric piano": "Keyboards",
    "organ": "Keyboards",
    "electric guitar": "Guitar",
    "acoustic guitar": "Guitar",
    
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
    "bata": "Batá",
    "cowbell": "Cowbell",
    "claves": "Claves",

    # Production
    "producer": "Producer",
    "executive-producer": "Producer",
    "executive producer": "Producer",
    "co-producer": "Producer",
    "engineer": "Engineer",
    "recorded by": "Engineer",
    "mixed by": "Mixing Engineer",
    "mastered by": "Mastering Engineer",
    "lacquer cut by": "Mastering Engineer",
    "compiled by": "Compiler",
    "compilation producer": "Compiler",
    "edited by": "Engineer",
    "remastered by": "Mastering Engineer",
    "supervised by": "Producer",
    
    # Non-musical
    "liner notes": "Liner Notes",
    "photography by": "Artwork",
    "design": "Artwork",
    "art direction": "Artwork",
    "artwork": "Artwork",
    "cover": "Artwork",
    "illustration": "Artwork",
    "concept by": "Artwork",
    "sleeve notes": "Liner Notes",
    "management": "Business",
    "a&r": "Business",
    "design concept": "Artwork",

    # Main credits
    "main artist": "Main Artist",
    "accompanied by": "Accompanied By",
}

ROLE_GROUP = {
    # Main credits
    "Main Artist": "Main",
    "Accompanied By": "Main",
    "Orchestra": "Main",

    # Vocals
    "Lead Vocals": "Vocals",
    "Coro": "Vocals",
    "Featured Vocalist": "Vocals",

    # Brass and winds
    "Trumpet": "Brass & Winds",
    "Trombone": "Brass & Winds",
    "Saxophone": "Brass & Winds",
    "Flute": "Brass & Winds",
    "Flugelhorn": "Brass & Winds",
    "Clarinet": "Brass & Winds",
    "French Horn": "Brass & Winds",

    # Strings
    "Violin": "Strings",

    # Rhythm section
    "Piano": "Rhythm Section",
    "Bass": "Rhythm Section",
    "Keyboards": "Rhythm Section",
    "Vibraphone": "Rhythm Section",
    "Guitar": "Rhythm Section",
    "Tres": "Rhythm Section",
    "Cuatro": "Rhythm Section",

    # Percussion
    "Percussion": "Percussion",
    "Congas": "Percussion",
    "Timbales": "Percussion",
    "Bongos": "Percussion",
    "Drums": "Percussion",
    "Güiro": "Percussion",
    "Maracas": "Percussion",
    "Shekere": "Percussion",
    "Batá": "Percussion",
    "Marimba": "Percussion",

    # Composition (shapes the sound)
    "Songwriter": "Composition",
    "Arranger": "Composition",
    "Musical Director": "Composition",

    # Production
    "Producer": "Production",
    "Engineer": "Production",
    "Mixing Engineer": "Production",
    "Mastering Engineer": "Production",
    "Remix": "Production",
    "Compiler": "Production",
    "Programmed By": "Production",
    "Coordinator": "Production",
    "Recording Supervisor": "Production",

    # Non-musical
    "Artwork": "Non-musical",
    "Liner Notes": "Non-musical",

    # Generic musician credits
    "Performer": "Other Musician",
    "Musician": "Other Musician",
    "Soloist": "Other Musician",
    "Guest": "Other Musician",
    "Reeds": "Brass & Winds",
    "Strings": "Strings",
    "Cello": "Strings",
    "Cowbell": "Percussion",
    "Claves": "Percussion",
    "Ensemble": "Other Musician",
    "Business": "Non-musical",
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