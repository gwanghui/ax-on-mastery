PRESIDIO_TO_GLINER = {
    "LOCATION": ["location", "place", "address"],
    "DATE_TIME": ["date", "time", "date of birth"],
    "PERSON": ["person", "name"],
    "PHONE_NUMBER": [
        "phone number",
    ],
    "CREDIT_CARD": ["credit card"]
}

GLINER_TO_PRESIDIO = {}
for presidio, entities in PRESIDIO_TO_GLINER.items():
    for entity in entities:
        GLINER_TO_PRESIDIO[entity] = presidio

DEFAULT_THRESHOLDS = {
    "LOCATION": 0.5,
    "DATE_TIME": 0.5,
    "PERSON": 0.5,
    "PHONE_NUMBER": 0.5,
    "EMAIL_ADDRESS": 1.0,
    "KO_MOBILE_PHONE": 0.6,
    "KO_RRN": 0.8,
    "KO_BANK_ACCOUNT": 0.5,
    "KO_CREDIT_CARD": 0.6,
    "KO_DRIVER_LICENSE": 0.7,
    "KO_ADDRESS": 0.5,
    "KO_PASSPORT": 0.6,
    "KO_HEALTH_INSURANCE": 0.6,
}
