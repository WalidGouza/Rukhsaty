"""The Moroccan public holidays every company starts with (RUK-28). HR adjusts its own copy."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DefaultHoliday:
    series: str
    name: str
    date: date
    days: int
    estimated: bool


# series: (MM-DD, name)
FIXED = {
    "new_year": ("01-01", "Nouvel an"),
    "independence_manifesto": ("01-11", "Manifeste de l'indépendance"),
    "amazigh_new_year": ("01-14", "Nouvel an amazigh"),
    "labour_day": ("05-01", "Fête du travail"),
    "throne_day": ("07-30", "Fête du Trône"),
    "oued_eddahab": ("08-14", "Allégeance Oued Eddahab"),
    "revolution": ("08-20", "Révolution du Roi et du peuple"),
    "youth_day": ("08-21", "Fête de la jeunesse"),
    "unity_day": ("10-31", "Fête de l'unité"),
    "green_march": ("11-06", "Marche verte"),
    "independence_day": ("11-18", "Fête de l'indépendance"),
}

# series: (name, usual number of days)
RELIGIOUS = {
    "eid_al_fitr": ("Aïd al-Fitr", 2),
    "eid_al_adha": ("Aïd al-Adha", 2),
    "islamic_new_year": ("1er Moharram", 1),
    "mawlid": ("Aïd al-Mawlid", 2),
}

# First day of each religious holiday. Estimates: Morocco confirms them by moon sighting.
# shortcut: extend by hand before each new year; a lunar calendar library if that gets forgotten
RELIGIOUS_DATES = {
    2026: {
        "eid_al_fitr": "03-20",
        "eid_al_adha": "05-27",
        "islamic_new_year": "06-16",
        "mawlid": "08-25",
    },
    2027: {
        "eid_al_fitr": "03-10",
        "eid_al_adha": "05-17",
        "islamic_new_year": "06-06",
        "mawlid": "08-15",
    },
}


def kind(series: str | None) -> str | None:
    """fixed or religious; None for a holiday the company added itself."""
    return "fixed" if series in FIXED else "religious" if series in RELIGIOUS else None


def defaults(year: int) -> list[DefaultHoliday]:
    fixed = [
        DefaultHoliday(series, name, date.fromisoformat(f"{year}-{day}"), 1, False)
        for series, (day, name) in FIXED.items()
    ]
    religious = [
        DefaultHoliday(
            series,
            RELIGIOUS[series][0],
            date.fromisoformat(f"{year}-{day}"),
            RELIGIOUS[series][1],
            True,
        )
        for series, day in RELIGIOUS_DATES.get(year, {}).items()
    ]
    return fixed + religious
