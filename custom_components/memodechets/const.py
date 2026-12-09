"""Configuration keys and dates shared by the integration."""

from zoneinfo import ZoneInfo

DOMAIN = "memodechets"
CONF_MUNICIPALITY = "municipality"
CONF_ZONE = "zone"
CONF_PAPER_ANNOTATIONS = "paper_annotations"
CONF_EXCLUDED_TYPE_IDS = "excluded_type_ids"
CONF_COLLECTION_TYPES = "collection_types"

SWISS_TIME_ZONE = ZoneInfo("Europe/Zurich")
