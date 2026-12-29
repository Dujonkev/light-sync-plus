<p align="center"><img src="custom_components/light_sync_plus/brand/logo@2x.png" alt="Light Sync Plus" width="420"></p>

<h1 align="center">💡 Light Sync Plus</h1>

<p align="center">
  <b>Toutes les lumières de la maison synchronisées, quelle que soit leur marque.</b><br>
  Synchro TV / PC, ambiances pour toute la maison, alerte lumineuse, lumière selon l'heure et réveil progressif.
</p>

<p align="center">
  <a href="https://github.com/Dujonkev/light-sync-plus/releases/latest"><img src="https://img.shields.io/github/v/release/Dujonkev/light-sync-plus?label=version" alt="Dernière version"></a>
  <img src="https://img.shields.io/badge/Marketplace-officiel-41BDF5.svg" alt="Marketplace officiel">
  <img src="https://img.shields.io/badge/Home%20Assistant-2024.12%2B-blue.svg" alt="Home Assistant 2024.12+">
  <a href="https://github.com/Dujonkev/light-sync-plus/actions/workflows/validate.yaml"><img src="https://github.com/Dujonkev/light-sync-plus/actions/workflows/validate.yaml/badge.svg" alt="Validation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Dujonkev/light-sync-plus" alt="Licence MIT"></a>
  <a href="https://forum.hacf.fr/t/86725"><img src="https://img.shields.io/badge/forum-HACF-18BCF2" alt="Sujet sur le forum HACF"></a>
  <a href="https://buymeacoffee.com/mrdjango"><img src="https://img.shields.io/badge/M'offrir%20un%20caf%C3%A9-FF813F?logo=buymeacoffee&logoColor=white" alt="M'offrir un café"></a>
</p>

Govee, Hue, WLED, SignalRGB, Zigbee2MQTT, Tuya, Twinkly… Light Sync Plus pilote toutes vos lumières ensemble, depuis une seule intégration, en utilisant le meilleur de chacune : son mode écran natif ou ses effets quand elle en a, sinon une couleur.


<p align="center"><img src="docs/apercu.png" alt="Aperçu" width="900"></p>

## Sommaire

- [Démarrage rapide](#-démarrage-rapide)
- [Fonctionnalités](#-fonctionnalités)
- [Installation](#-installation)
- [Réglages](#️-réglages)
- [Synchro écran](#-synchro-écran)
- [Ambiances](#-ambiances)
- [Entités](#-entités)
- [Actions](#️-actions)
- [Carte et blueprints](#-carte-et-blueprints)
- [Exemples d'automatisations](#-exemples-dautomatisations)
- [Limites et dépannage](#️-limites-et-dépannage)

## 🚀 Démarrage rapide

1. **Installer** depuis le Marketplace officiel, puis redémarrer Home Assistant :

   **Paramètres → Marketplace** → recherchez **Light Sync Plus** → **Installer**. *(Ou en secours : Ajouter grâce à un lien → `https://github.com/Dujonkev/light-sync-plus`.)*

2. **Ajouter l'intégration** et choisir vos lumières et la source (par exemple le lecteur média de la TV) :

   [![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=light_sync_plus)

3. **Allumer** l'interrupteur **Synchro écran**, ou choisir une **Ambiance**. C'est tout.

## ✨ Fonctionnalités

| | |
| --- | --- |
| 📺 **Synchro écran** | Les lumières suivent la TV ou le PC. Govee DreamView et SignalRGB lancent leur mode écran natif en temps réel ; les autres prennent la couleur dominante (ou une palette multi-couleurs jusqu'à 3 teintes) de la source. |
| ▶️ **Synchro automatique** | (option) Démarre quand le lecteur joue, s'arrête quand il s'éteint ou devient inactif. |
| 🎨 **Ambiances** | Cinéma, Gaming néon, Néon, Aurore boréale, Musique, Soirée, Détente, Lecture, Nuit, Coucher de soleil, Océan, Noël, Tout éteindre : en un clic sur toute la maison. |
| 💾 **Vos ambiances** | Réglez vos lumières, enregistrez-les sous un nom : l'ambiance apparaît dans la liste. |
| 🚨 **Alerte lumineuse** | Les lumières clignotent (rouge par défaut) puis reviennent **exactement** à leur état d'avant. Blueprint fourni (Frigate, sonnette, porte…). |
| 🌞 **Lumière selon l'heure** | Blanc froid quand le soleil est haut, de plus en plus chaud le soir. Applique immédiatement la bonne teinte dès qu'une lumière s'allume et garde sa luminosité. |
| ⏰ **Réveil progressif** | Les lumières montent doucement, de l'orangé au blanc, avec suivi de progression, détection d'extinction manuelle et arrêt instantané. |
| 🃏 **Carte Lovelace intégrée** | Carte `custom:light-sync-plus-card` prête à l'emploi (lueur RVB en direct, palette d'ambiances, sauvegarde en un clic, alerte et réveil). |
| ☁️ **Lumières cloud ménagées** | Tuya et Govee cloud sont mises à jour moins souvent pour éviter les limites de requêtes. |

## 📦 Installation

### Avec le Marketplace officiel (recommandé)

1. Ouvrez **Paramètres → Marketplace**, recherchez **Light Sync Plus** et cliquez sur **Installer**.
2. Redémarrez Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → Light Sync Plus**.

*(En secours, vous pouvez aussi l'ajouter manuellement via **Marketplace → Ajouter grâce à un lien** avec `https://github.com/Dujonkev/light-sync-plus`.)*

### Manuelle

Copiez `custom_components/light_sync_plus` dans `/config/custom_components/`, puis redémarrez.

Prérequis : Home Assistant **2024.12 ou ultérieur**.

## ⚙️ Réglages

Tout se règle à l'ajout, puis à tout moment avec **Configurer** sur l'intégration.

| Réglage | Rôle |
|---|---|
| Lumières à synchroniser | **Une seule entité par lampe physique** (pas de doublons Matter/HomeKit, ni Tuya cloud + local) |
| Lumières principales / plafonniers | (facultatif) Lumières éteintes automatiquement par les ambiances sombres (`cinema`, `gaming`, `nuit`) |
| Source de la synchro écran | `media_player` (pochette/vignette), `camera` qui filme la TV (lecture directe en mémoire), `image` ou `light` dont on copie la couleur |
| Modes écran natifs | Lance Govee DreamView (`Video: Movie`) et SignalRGB (`Screen Ambience`) au démarrage de la synchro |
| Mode palette multi-couleurs | Extrait jusqu'à 3 couleurs vives distinctes de la source et les répartit sur les lumières synchronisées |
| Seulement les lumières allumées | La synchro écran ne rallume pas les lampes éteintes |
| Synchro automatique | Suit l'état du lecteur source (source « lecteur média » uniquement) |
| Luminosité, transition | Appliquées à chaque envoi de couleur |
| Intervalle / intervalle cloud | Fréquence de lecture de la source / délai minimum entre deux envois aux lumières cloud |
| Seuil de changement | Écart de couleur minimal avant de renvoyer une commande (anti-clignotement) |

## 📺 Synchro écran

Deux mécanismes travaillent ensemble :

- **Modes natifs (vrai temps réel)** : les lampes Govee DreamView et SignalRGB analysent l'écran elles-mêmes. Light Sync Plus se contente de lancer leur mode écran.
- **Couleur dominante** : pour toutes les autres lampes, l'intégration lit la source à intervalle régulier (pochette d'un lecteur, image d'une caméra, couleur d'une autre lumière), calcule la couleur dominante et l'envoie, seulement si elle a assez changé.

Le capteur **Couleur synchro** indique la couleur envoyée et sa source.

## 🎨 Ambiances

Choisissez une ambiance dans l'entité **Ambiance** ou avec l'action `light_sync_plus.appliquer_ambiance`. Chaque lampe utilise son propre effet si elle en a un (Govee, SignalRGB, WLED), sinon une couleur de la palette de l'ambiance.

| Ambiance | Valeur |
| --- | --- |
| 🎬 Cinéma | `cinema` |
| 🎮 Gaming néon | `gaming` |
| 💜 Néon | `neon` |
| 🌌 Aurore boréale | `aurore` |
| 🎵 Musique | `musique` |
| 🎉 Soirée | `fete` |
| 🛋️ Détente | `detente` |
| 📖 Lecture | `lecture` |
| 🌙 Nuit | `nuit` |
| 🌇 Coucher de soleil | `coucher_soleil` |
| 🌊 Océan | `ocean` |
| 🎄 Noël | `noel` |
| ⚫ Tout éteindre | `eteint` |

**Vos propres ambiances** : réglez vos lumières comme vous le souhaitez, puis appelez `light_sync_plus.enregistrer_ambiance` avec un nom. Elle s'ajoute à la liste; `light_sync_plus.supprimer_ambiance` la retire.

## 🧩 Entités

| Entité | Rôle |
| --- | --- |
| `switch` **Synchro écran** | Démarre / arrête la synchro TV-PC |
| `switch` **Lumière selon l'heure** | Température de couleur qui suit le soleil |
| `select` **Ambiance** | Applique une ambiance (intégrée ou enregistrée) |
| `number` **Luminosité synchro** | Luminosité utilisée par la synchro |
| `sensor` **Couleur synchro** | Couleur envoyée (`#RRVVBB`) ; `rgb_color`, `palette`, source et dernière mise à jour en attributs |
| `sensor` **Température circadienne** | Température de couleur actuelle du mode circadien (en `K`) |
| `sensor` **Progression du réveil** | Pourcentage d'avancement du réveil lumineux en cours (`%`) |
| `binary_sensor` **Réveil actif** | Indique si une rampe de réveil lumineux est en cours |
| `button` **Arrêter le réveil** | Interrompt immédiatement le réveil progressif en cours |

## 🛠️ Actions

| Action | Champs |
| --- | --- |
| `light_sync_plus.appliquer_ambiance` | `ambiance` (voir le tableau des ambiances, ou le nom d'une ambiance enregistrée) |
| `light_sync_plus.synchroniser_couleur` | `rgb_color`, `brightness_pct` : envoie une couleur à toutes les lumières |
| `light_sync_plus.enregistrer_ambiance` | `nom` : enregistre l'état actuel des lumières |
| `light_sync_plus.supprimer_ambiance` | `nom` |
| `light_sync_plus.extinction_douce` | `lumieres` (facultatif, toutes les lumières de l'intégration par défaut), `duree` (1 à 120 minutes, 15 par défaut) : baisse les lumières puis les éteint |
| `light_sync_plus.alerte_lumineuse` | `couleur` (rouge par défaut), `clignotements` (1 à 10, 3 par défaut), `lumieres` (facultatif) |
| `light_sync_plus.reveil` | `lumieres`, `duree` en minutes (1 à 120, 20 par défaut), `luminosite` finale en % (80 par défaut), `config_entry_id` (facultatif) |
| `light_sync_plus.arreter_reveil` | Interrompt immédiatement tout réveil en cours (`config_entry_id` facultatif) |

> Toutes les actions acceptent un champ facultatif `config_entry_id` pour cibler une instance précise lorsque plusieurs entrées Light Sync Plus sont configurées.

```yaml
action: light_sync_plus.appliquer_ambiance
data:
  ambiance: gaming
```

```yaml
action: light_sync_plus.synchroniser_couleur
data:
  rgb_color: [255, 0, 200]
  brightness_pct: 70
```

```yaml
action: light_sync_plus.reveil
data:
  lumieres: [light.chambre]
  duree: 20
  luminosite: 80
```

## 🃏 Carte et blueprints

<p align="center"><img src="docs/carte.png" alt="Carte Light Sync Plus, thèmes clair et sombre" width="720"></p>

**Carte Lovelace personnalisée (enregistrée automatiquement)** : ajoutez simplement la carte **Light Sync Plus** depuis le sélecteur de cartes ou en YAML :

```yaml
type: custom:light-sync-plus-card
title: Light Sync Plus
wake_lights:
  - light.chambre
fade_lights:
  - light.salon
  - light.lampe_canape
fade_duration: 15
```

> `fade_lights` (facultatif) : liste des lumières ciblées par le bouton **Extinction douce**. Si omis, l'extinction douce s'applique uniquement aux lumières configurées dans l'intégration (`fade_duration` règle la durée en minutes, 15 par défaut).

**Alternative 100 % cartes natives** : collez [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml) dans une carte **Manuel**. Elle regroupe la synchro, la lumière selon l'heure, l'ambiance, la luminosité et trois raccourcis.

| Blueprint | Rôle | Importer |
| --- | --- | --- |
| 🚨 **Alerte lumineuse sur détection** | Les lumières clignotent quand un capteur se déclenche (Frigate, sonnette, porte…), avec couleur, nombre de clignotements, lumières et délai entre deux alertes | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Flight-sync-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flight_sync_plus%2Falerte_detection.yaml) |
| 📺 **Synchro écran quand la TV joue** | Synchro lancée quand la TV joue, arrêtée après une pause; facultatif : seulement la nuit tombée, seulement si quelqu'un est là | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Flight-sync-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flight_sync_plus%2Fsynchro_tv.yaml) |
| ⏰ **Réveil lumineux** | Montée progressive de la lumière à l'heure et les jours choisis, seulement si tu es à la maison | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Flight-sync-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flight_sync_plus%2Freveil.yaml) |
| 🌙 **Ambiance à heure fixe** | Applique une ambiance (Nuit, Détente…) à une heure donnée ou au coucher du soleil | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Flight-sync-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flight_sync_plus%2Fambiance_horaire.yaml) |

Après l'import : **Paramètres → Automatisations et scènes → Blueprints**, puis créez l'automatisation.

## 🤖 Exemples d'automatisations

<details>
<summary>📺 Synchro quand la TV joue</summary>

> La **synchro automatique** des réglages fait la même chose sans automatisation. Cet exemple sert si vous voulez ajouter des conditions.

```yaml
alias: Synchro quand la TV joue
triggers:
  - trigger: state
    entity_id: media_player.tv_salon
    to: playing
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.synchro_lumieres_synchro_ecran
```
</details>

<details>
<summary>⏰ Réveil progressif en semaine</summary>

```yaml
alias: Réveil lumineux
triggers:
  - trigger: time
    at: "06:40:00"
conditions:
  - condition: time
    weekday: [mon, tue, wed, thu, fri]
actions:
  - action: light_sync_plus.reveil
    data:
      lumieres: [light.chambre]
      duree: 20
      luminosite: 80
```
</details>

<details>
<summary>🌙 Ambiance Nuit au coucher</summary>

```yaml
alias: Ambiance nuit
triggers:
  - trigger: time
    at: "23:00:00"
actions:
  - action: light_sync_plus.appliquer_ambiance
    data:
      ambiance: nuit
```
</details>

## ⚠️ Limites et dépannage

- **Pas d'image de l'écran en direct** : Home Assistant ne voit pas ce qu'affiche la TV. La couleur vient de la pochette ou de la vignette du lecteur, ou d'une caméra qui filme l'écran. Le vrai temps réel est assuré par les modes natifs (Govee DreamView, SignalRGB).
- **Lampes sans couleur** : une lampe infrarouge (Broadlink) ou simplement on/off est seulement allumée ou éteinte.
- **Une lampe change deux fois ou clignote** : elle est probablement sélectionnée deux fois (Matter + intégration native, ou Tuya cloud + local). Ne gardez qu'une entité par lampe, et augmentez si besoin le seuil de changement.
- **Les lampes Tuya / Govee cloud réagissent lentement** : c'est voulu, pour rester sous les limites de requêtes de ces services (réglage « intervalle cloud »).

Un problème ? Ouvrez une [issue](https://github.com/Dujonkev/light-sync-plus/issues) avec votre version de Home Assistant et les marques de lumières concernées.

## 📄 Licence

Distribué sous licence [MIT](LICENSE).
