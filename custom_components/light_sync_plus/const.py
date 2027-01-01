"""Constantes de Light Sync Plus."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "light_sync_plus"
PLATFORMS: list[Platform] = [
    Platform.SWITCH,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
]

CONF_LIGHTS = "lights"
CONF_CEILING_LIGHTS = "ceiling_lights"
CONF_SOURCE = "source"
CONF_INTERVAL = "interval"
CONF_SLOW_INTERVAL = "slow_interval"
CONF_TRANSITION = "transition"
CONF_ONLY_ON = "only_on"
CONF_NATIVE_SYNC = "native_sync"
CONF_BRIGHTNESS = "brightness"
CONF_THRESHOLD = "threshold"
CONF_AUTO_SYNC = "auto_sync"
CONF_MULTI_COLOR = "multi_color_mode"
CONF_CONFIG_ENTRY_ID = "config_entry_id"

DEFAULT_NAME = "Light Sync Plus"
DEFAULT_INTERVAL = 3  # secondes
DEFAULT_SLOW_INTERVAL = 10  # secondes, lumières cloud (Tuya, Govee cloud)
DEFAULT_TRANSITION = 1.0
DEFAULT_ONLY_ON = True
DEFAULT_NATIVE_SYNC = True
DEFAULT_BRIGHTNESS = 60
DEFAULT_THRESHOLD = 30  # écart RVB minimal pour renvoyer une couleur
DEFAULT_AUTO_SYNC = False
DEFAULT_MULTI_COLOR = False

# Mots-clés neutres de repli si aucune lumière principale/plafonnier n'est configurée.
DEFAULT_CEILING_KEYWORDS = ("ceiling", "plafond", "overhead")

# Taille maximale autorisée pour le téléchargement d'une image source (5 Mo).
MAX_IMAGE_BYTES = 5 * 1024 * 1024

# Ressource statique pour la carte Lovelace intégrée.
FRONTEND_URL = "/light_sync_plus"
CARD_JS_FILE = "light-sync-plus-card.js"

# Plateformes cloud lentes / limitées en nombre de requêtes.
SLOW_PLATFORMS = {"tuya", "govee", "govee_cloud", "smartlife", "ifttt"}

# Effets natifs de synchronisation d'écran (priorité dans l'ordre).
NATIVE_SCREEN_EFFECTS = [
    "Video: Movie",  # Govee DreamView (caméra sur la TV)
    "Screen Ambience",  # SignalRGB (écran du PC)
]

SIGNAL_UPDATE = f"{DOMAIN}_update_{{}}"

SERVICE_APPLY_AMBIANCE = "appliquer_ambiance"
SERVICE_SYNC_COLOR = "synchroniser_couleur"
SERVICE_SAVE_AMBIANCE = "enregistrer_ambiance"
SERVICE_FLASH = "alerte_lumineuse"
SERVICE_WAKE = "reveil"
SERVICE_STOP_WAKE = "arreter_reveil"
SERVICE_FADE_OUT = "extinction_douce"
SERVICE_DELETE_AMBIANCE = "supprimer_ambiance"
ATTR_NAME = "nom"
STORAGE_VERSION = 1
ATTR_AMBIANCE = "ambiance"

# Clés des attributs et services light. Écrites en toutes lettres : les
# constantes ATTR_* sont dépréciées depuis HA 2027.1 (retrait prévu en 2028.2).
ATTR_BRIGHTNESS = "brightness"
ATTR_BRIGHTNESS_PCT = "brightness_pct"
ATTR_COLOR_MODE = "color_mode"
ATTR_COLOR_TEMP_KELVIN = "color_temp_kelvin"
ATTR_EFFECT = "effect"
ATTR_EFFECT_LIST = "effect_list"
ATTR_RGB_COLOR = "rgb_color"
ATTR_SUPPORTED_COLOR_MODES = "supported_color_modes"
ATTR_TRANSITION = "transition"

# États d'un lecteur média qui lancent / coupent la synchro automatique.
AUTO_START_STATES = {"playing"}
AUTO_STOP_STATES = {"off", "idle", "standby", "unavailable"}
