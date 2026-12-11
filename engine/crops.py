"""Crop catalogue: the crops a farmer can register (same list and order as the
registration form: قمح صلب, قمح لين, شعير, تريتيكال, شوفان)."""

CROPS = {
    "durum_wheat": {"ar": "قمح صلب", "fr": "Blé dur", "en": "Durum wheat"},
    "soft_wheat": {"ar": "قمح لين", "fr": "Blé tendre", "en": "Soft wheat"},
    "barley": {"ar": "شعير", "fr": "Orge", "en": "Barley"},
    "triticale": {"ar": "تريتيكال", "fr": "Triticale", "en": "Triticale"},
    "oats": {"ar": "شوفان", "fr": "Avoine", "en": "Oats"},
}
CROP_CODES = list(CROPS)


def label(code: str, lang: str = "en") -> str:
    return CROPS.get(code, {}).get(lang, code)
