<p align="center"><img src="custom_components/light_sync_plus/brand/logo@2x.png" alt="Light Sync Plus" width="420"></p>

# Light Sync Plus

Intégration Home Assistant pour **synchroniser toutes les lumières de la maison** :

- **Synchro écran (TV / PC)** : les lumières suivent les couleurs de ce que tu regardes.
  - Les lumières qui ont un mode écran natif le lancent elles-mêmes, en temps réel :
    Govee DreamView (`Video: Movie`) et SignalRGB (`Screen Ambience`).
  - Toutes les autres (Hue, WLED, Zigbee2MQTT, Tuya, Twinkly…) prennent la **couleur dominante**
    de la source : pochette/vignette d'un lecteur média, image d'une caméra qui filme la TV,
    ou couleur d'une autre lumière.
  - Les lumières cloud (Tuya, Govee cloud) sont mises à jour moins souvent pour éviter les limites de requêtes.
- **Ambiances pour toute la maison** : Cinéma, Gaming néon, Néon, Aurore boréale, Musique, Soirée, Détente,
  Lecture, Nuit, Tout éteindre. Chaque lumière utilise son propre effet si elle en a un
  (Govee, SignalRGB, WLED), sinon une couleur de la palette.

- **Synchro automatique** (option) : la synchro démarre quand le lecteur source joue et s'arrête
  quand il s'éteint ou devient inactif.
- **Tes propres ambiances** : règle tes lumières comme tu veux, puis
  `light_sync_plus.enregistrer_ambiance` avec un nom ; l'ambiance apparaît dans la liste « Ambiance ».

- **Alerte lumineuse** : `light_sync_plus.alerte_lumineuse` fait clignoter les lumières (rouge par défaut)
  puis remet exactement leur état d'avant. Blueprint fourni pour Frigate, une sonnette, une porte…
- **Lumière selon l'heure** (interrupteur) : blanc froid quand le soleil est haut, de plus en plus chaud
  le soir. Ne touche que les lumières déjà allumées et garde leur luminosité.
- **Réveil progressif** : `light_sync_plus.reveil` monte doucement les lumières, de l'orangé au blanc.

## Installation (HACS)

1. HACS → ⋮ → **Dépôts personnalisés** → `https://github.com/Dujonkev/light-sync-plus`, catégorie **Intégration**.
2. Installe **Light Sync Plus**, puis redémarre Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → Light Sync Plus**.

Installation manuelle : copie `custom_components/light_sync_plus` dans `/config/custom_components/`, puis redémarre.

## Réglages

| Réglage | Rôle |
|---|---|
| Lumières à synchroniser | Une seule entité par lampe physique (pas les doublons Matter/HomeKit ou Tuya cloud + local) |
| Source de la synchro écran | `media_player` (pochette), `camera`, `image` ou `light` |
| Modes écran natifs | Lance DreamView / Screen Ambience quand la synchro démarre |
| Seulement les lumières allumées | La synchro écran ne rallume pas les lampes éteintes |
| Intervalle / intervalle cloud | Fréquence de lecture de la source / minimum entre deux envois Tuya-Govee cloud |
| Seuil de changement | Écart de couleur minimal avant de renvoyer une commande (anti-clignotement) |

Tout se modifie ensuite via **Configurer** sur l'intégration.

## Entités

- `switch` **Synchro écran**
- `select` **Ambiance**
- `number` **Luminosité synchro**
- `sensor` **Couleur synchro** (`#RRVVBB`, attributs : `rgb_color`, source, dernière mise à jour)

## Services

```yaml
action: light_sync_plus.appliquer_ambiance
data:
  ambiance: gaming   # cinema, gaming, neon, aurore, fete, detente, lecture, nuit, eteint
```

```yaml
action: light_sync_plus.synchroniser_couleur
data:
  rgb_color: [255, 0, 200]
  brightness_pct: 70
```

```yaml
action: light_sync_plus.enregistrer_ambiance
data:
  nom: Soirée canapé
```

## 🎨 Carte prête à l'emploi

Colle [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml) dans une carte manuelle :
synchro, lumière selon l'heure, ambiance, luminosité et trois raccourcis.

## 🚨 Blueprint : alerte lumineuse sur détection

[![Importer le blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Flight-sync-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flight_sync_plus%2Falerte_detection.yaml)

```yaml
action: light_sync_plus.reveil
data:
  lumieres: [light.chambre_plafond_chambre]
  duree: 20
  luminosite: 80
```

## Exemple d'automatisation

```yaml
alias: Synchro auto quand la TV joue
triggers:
  - trigger: state
    entity_id: media_player.tv_salon
    to: playing
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.synchro_lumieres_synchro_ecran
```

## Limites

- HA n'a pas accès à l'image affichée à l'écran en direct : la couleur vient de la pochette/vignette
  ou d'une caméra. Le vrai temps réel reste assuré par les modes natifs (Govee DreamView, SignalRGB).
- Une lampe infrarouge (Broadlink) ou on/off n'a pas de couleur : elle est seulement allumée/éteinte.
