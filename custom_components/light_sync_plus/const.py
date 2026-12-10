"""Constantes de Light Sync Plus."""

from __future__ import annotations

DOMAIN = "light_sync_plus"
PLATFORMS = ["switch", "select", "number", "sensor"]

CONF_LIGHTS = "lights"
CONF_SOURCE = "source"
CONF_INTERVAL = "interval"
CONF_SLOW_INTERVAL = "slow_interval"
CONF_TRANSITION = "transition"
CONF_ONLY_ON = "only_on"
CONF_NATIVE_SYNC = "native_sync"
CONF_BRIGHTNESS = "brightness"
CONF_THRESHOLD = "threshold"
CONF_AUTO_SYNC = "auto_sync"

DEFAULT_NAME = "Synchro lumières"
DEFAULT_INTERVAL = 3  # secondes
DEFAULT_SLOW_INTERVAL = 10  # secondes, lumières cloud (Tuya, Govee cloud)
DEFAULT_TRANSITION = 1.0
DEFAULT_ONLY_ON = True
DEFAULT_NATIVE_SYNC = True
DEFAULT_BRIGHTNESS = 60
DEFAULT_THRESHOLD = 30
DEFAULT_AUTO_SYNC = False  # écart RVB minimal pour renvoyer une couleur

# Lumières recommandées pour la maison de Kévin (une seule entité par lampe
# physique : les doublons Matter/HomeKit, Tuya cloud et Govee cloud sont exclus).
RECOMMENDED_LIGHTS = [
    "light.sejour_plafond",
    "light.sejour_veilleuse",
    "light.sejour_hue_pc",
    "light.sejour_hue_canape",
    "light.sejour_led_ecran_pc",
    "light.led_meuble_tv",
    "light.ampoule_couloir",
    "light.plafond",
    "light.veilleuse_2",
    "light.chambre_plafond_chambre",
    "light.neon_bureau_2",
    "light.battletron_gaming_monitor_strip_2024_2",
    "light.govee_h6199",
    "light.wled",
    "light.guirlande_exterieur_balcon",
    "light.signalrgb_192_168_1_63",
]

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
SERVICE_DELETE_AMBIANCE = "supprimer_ambiance"
ATTR_NAME = "nom"
STORAGE_VERSION = 1
ATTR_AMBIANCE = "ambiance"

# États d'un lecteur média qui lancent / coupent la synchro automatique.
AUTO_START_STATES = {"playing"}
AUTO_STOP_STATES = {"off", "idle", "standby", "unavailable"}
