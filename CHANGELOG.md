# Journal des versions

## 1.4.5

- **Compatibilité Home Assistant 2027.1+** : suppression des imports de constantes `ATTR_*` dépréciées de `homeassistant.components.light` (retrait prévu en HA 2028.2).

## 1.4.4

- **Marketplace officiel** : Light Sync Plus s'installe directement depuis le Marketplace HACS.
- **Éditeur visuel** de la carte (`getConfigForm`) et taille par défaut dans la grille des sections (`getGridOptions`).
- **Carte** : le bouton « Éteindre » occupe toute la largeur en bas de la grille d'ambiances.

## 1.4.3

- **Sécurité (carte Lovelace)** : validation stricte de la couleur hexadécimale (`#RRGGBB`) avant insertion dans les styles CSS de la carte, avec repli sur la couleur par défaut sinon.
- **Extinction douce** : le champ `lumieres` de l'action `light_sync_plus.extinction_douce` devient facultatif (par défaut : les lumières configurées dans l'intégration). Sans `fade_lights` dans le YAML de la carte, le bouton « Extinction douce » n'éteint plus les autres lumières de Home Assistant.
- **Documentation** : ajout de `fade_lights` et `fade_duration` dans le README.

## 1.4.2

- **Reconfigurer** : l'intégration ne se recharge plus deux fois de suite après la modification.

## 1.4.1

- **Correction** : la carte se met à jour toute seule après une nouvelle version. Avant, le navigateur pouvait garder l'ancienne pendant des heures.

## 1.4.0

- **Trois ambiances** : Noël, Coucher de soleil et Océan.
- **Extinction douce** : nouvelle action `light_sync_plus.extinction_douce` qui baisse les lumières allumées puis les éteint, en 1 à 120 minutes. Une lumière rallumée à la main est laissée tranquille.
- **Carte refaite** : bandeau aux couleurs de l'ambiance, pastilles plus grandes et bouton « Extinction douce ».

## 1.3.0

- **Carte Lovelace intégrée** pour piloter synchro et ambiances depuis le tableau de bord.
- **Réveil lumineux progressif** : capteurs « Réveil actif » et « Progression du réveil », bouton et action pour l'arrêter.
- **Capteur « Température circadienne »**.
- **Reconfigurer** les lumières synchronisées et la source écran sans supprimer l'intégration.
- Nouvelle action pour **supprimer une ambiance** enregistrée ; toutes les actions peuvent cibler une instance précise.
- **Blueprints** « Réveil » et « Synchro TV ».
- Synchro écran plus fiable (récupération d'image sécurisée avec nouvel essai), icônes et textes français et anglais complets.

## 1.2.1

- **Diagnostics téléchargeables** (Paramètres → Appareils et services → Light Sync Plus → ⋮ → Télécharger les diagnostics) ; l'adresse de l'image source n'y figure jamais.
- **Sécurité** : la vérification du certificat HTTPS est de nouveau active lors de la
  lecture de l'image source, et l'adresse de l'image (qui contient un jeton d'accès)
  n'apparaît plus dans les journaux.
- Documentation : installation via le **Marketplace** de Home Assistant (au lieu de HACS),
  README réorganisé (démarrage rapide, ambiances, actions, exemples, dépannage).
- Image d'aperçu des fonctionnalités et vignette de partage (`docs/`).

## 1.2.0

- **Alerte lumineuse** : faire clignoter toutes les lumières d'une couleur.
- **Lumière selon l'heure** (température de couleur qui suit la journée).
- **Réveil progressif**.
- Carte de tableau de bord et blueprint.

## 1.1.1

- Nouveau logo : écran avec halo ambilight et pastille de synchro.

## 1.1.0

- **Synchro automatique** selon la source.
- Ambiance **Musique** et **ambiances personnalisées**.

## 1.0.2

- Ambiances traduites ; corrections Hassfest.

## 1.0.1

- Première version publique : synchro écran TV/PC et ambiances pour toutes les lumières,
  vérifications automatiques (Hassfest, HACS, Ruff, tests), licence MIT, icônes et logo.
