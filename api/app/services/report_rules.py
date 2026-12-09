"""Allowed answers for the guided report form, and the daily limit. Kept in one place so the API and its tests agree."""
import hashlib

SEVERITY_USER = {
    "small": "Minor: a few bags or scattered litter (under 1 m²)",
    "medium": "Moderate: a noticeable heap, about the size of an auto-rickshaw (1 to 5 m²)",
    "large": "Severe: a big area, footpath blocked or road edge piled up (5 to 20 m²)",
    "massive": "Critical: a major dumpsite covering a plot or a stretch of road (20 m² or more)",
}
WASTE_TYPES = {
    "household": "Household waste", "construction": "Construction debris", "mixed": "Mixed waste",
    "e-waste": "E-waste", "biomedical": "Biomedical", "garden": "Tree and garden waste",
    "firecracker": "Firecracker waste", "flex": "Flex and banners",
}
COMPLAINT_TYPES = {
    "door_to_door": "Door-to-door collection missed", "public_place": "Garbage in a public place",
    "empty_plot": "Garbage in an empty plot", "cnd_waste": "Construction and demolition waste",
    "street_cleaning": "Street not swept or cleaned", "fallen_tree": "Fallen tree or branch",
    "garbage_burning": "Garbage being burnt", "illegal_flex": "Illegal flex or banner",
}
LANDMARK_MAX = 120


def device_digest(device: str) -> str:
    return hashlib.sha256(f"ecovision:report:{device}".encode()).hexdigest()


def clean_choice(value: str | None, allowed: dict) -> str | None:
    """None if not given; ValueError if given but not an allowed key."""
    if value in (None, ""):
        return None
    if value not in allowed:
        raise ValueError(value)
    return value
