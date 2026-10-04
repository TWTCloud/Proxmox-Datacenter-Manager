# Proxmox Datacenter Manager — Image Docker

Exécutez [Proxmox Datacenter Manager](https://www.proxmox.com/en/products/proxmox-datacenter-manager/overview)
dans un conteneur Docker, à partir des paquets officiels Proxmox et sans utiliser
systemd comme PID 1.

[![Version PDM](https://img.shields.io/docker/v/williamboglietti/proxmox-datacenter-manager?sort=semver&label=PDM)](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager/tags)
[![Téléchargements Docker](https://img.shields.io/docker/pulls/williamboglietti/proxmox-datacenter-manager)](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager)
[![Publication](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions/workflows/docker-publish.yml)
[![Licence](https://img.shields.io/github/license/williamboglietti/Proxmox-Datacenter-Manager)](../LICENSE)

**[English documentation](../README.md)**
· [Docker Hub](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager)
· [GHCR](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/pkgs/container/proxmox-datacenter-manager)
· [Releases](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/releases)

> **Projet communautaire :** cette image n'est ni affiliée à, ni supportée par
> Proxmox Server Solutions GmbH. Elle est destinée aux labs et à l'évaluation.
> Pour un déploiement de production supporté, utilisez la
> [méthode d'installation officielle](https://pdm.proxmox.com/docs/installation.html).

## Pourquoi cette image ?

- **Paquets amont officiels** — PDM est installé depuis le dépôt signé
  `pdm-no-subscription` ; la somme de contrôle du keyring est verrouillée.
- **Cycle de vie adapté aux conteneurs** — `tini` est PID 1, les signaux sont
  gérés proprement, sans conteneur privilégié ni init systemd complet.
- **Données persistantes** — configuration, certificats, clés et base PDM sont
  conservés dans des volumes nommés.
- **Valeurs par défaut opérationnelles** — healthcheck, HTTPS, mises à jour par
  image et contrôles UI adaptés à Docker.
- **Historique complet** — les versions PDM amont sont publiées sur GHCR et
  Docker Hub avec les mêmes tags.

## Prérequis

| Prérequis | Valeur |
| --- | --- |
| Architecture | `linux/amd64` |
| Runtime | Docker Engine avec Compose v2 |
| Interface web | HTTPS sur le port `8443` par défaut |
| Base amont | Debian 13 (`trixie`) + paquets PDM officiels |

Proxmox ne publie actuellement PDM que pour amd64. Cette image n'utilise ni
émulation ni paquets arm64 non officiels.

## Démarrage rapide

```bash
git clone https://github.com/williamboglietti/Proxmox-Datacenter-Manager.git
cd Proxmox-Datacenter-Manager
cp .env.example .env
chmod 600 .env
```

Définissez un `PDM_ROOT_PASSWORD` robuste dans `.env`, puis démarrez PDM :

```bash
docker compose up -d
```

Ouvrez `https://<hôte-docker>:8443`, acceptez le certificat auto-signé initial,
puis connectez-vous avec `root@pam`.

Contrôlez le service :

```bash
docker compose ps
docker compose logs -f pdm
```

## Images et tags

La même image est publiée sur les deux registres :

| Registre | Image |
| --- | --- |
| GHCR | `ghcr.io/williamboglietti/proxmox-datacenter-manager` |
| Docker Hub | `docker.io/williamboglietti/proxmox-datacenter-manager` |

| Tag | Signification | Usage recommandé |
| --- | --- | --- |
| `1.1.7` | Version PDM amont exacte | Déploiements reproductibles |
| `1.1` | Dernier correctif de la série `1.1` | Ligne mineure contrôlée |
| `latest` | Dernière version du dépôt Proxmox | Labs suivant les versions amont |

Un tag exact verrouille la version PDM, mais peut être reconstruit après une
correction du packaging du conteneur. Verrouillez aussi le digest de l'image si
vous avez besoin d'une immutabilité octet par octet.

## Mise à jour

PDM se met à jour en remplaçant l'image, pas avec `apt upgrade` dans le conteneur :

```bash
docker compose pull
docker compose up -d
```

Les volumes sont préservés pendant la recréation. Le workflow de publication
planifié détecte les nouveaux paquets PDM amont et publie leur tag exact ;
`latest` et les alias `X.Y` ne changent que lorsque nécessaire.

## Configuration

| Variable | Défaut de l'image | Description |
| --- | --- | --- |
| `PDM_ROOT_PASSWORD` | — | Mot de passe `root@pam`, réappliqué à chaque démarrage |
| `PDM_PORT` | `8443` | Port HTTPS de l'API et de l'UI |
| `TZ` | défaut système | Fuseau horaire, par exemple `Europe/Paris` |
| `DISABLE_SUBSCRIPTION_NAG` | `false` | Masque le dialogue d'absence d'abonnement |
| `DISABLE_UPDATES_TAB` | `true` | Masque les mises à jour de paquets dans le conteneur |
| `DISABLE_POWER_BUTTONS` | `true` | Masque les actions reboot/arrêt gérées par Docker |
| `DISABLE_SUBSCRIPTION_PANEL` | `true` | Masque le menu d'abonnement local |
| `DISABLE_NETWORK_EDIT` | `true` | Verrouille les réglages réseau/heure gérés par Docker |
| `DISABLE_REPOSITORIES` | `true` | Masque les dépôts et vide les sources APT au runtime |

Le Compose fourni active les réglages UI adaptés au conteneur. Chaque option peut
être placée à `false` pour restaurer le contrôle PDM correspondant.

Le hostname Docker devient le nom du nœud PDM. Le DNS est hérité de l'hôte et
peut être remplacé avec les clés Compose `dns` et `dns_search`.

## Persistance

| Volume | Contenu |
| --- | --- |
| `/etc/proxmox-datacenter-manager` | Configuration, certificats et clés |
| `/var/lib/proxmox-datacenter-manager` | État et base de données PDM |

Sauvegardez les deux volumes avant une mise à jour majeure. Le mot de passe root
est déclaratif : avec `PDM_ROOT_PASSWORD`, il est réappliqué après chaque
recréation du conteneur.

## Sécurité et confiance

- L'image ne nécessite ni `privileged: true`, ni capability Linux supplémentaire.
- Le daemon API/UI public tourne avec `www-data` ; le daemon privilégié amont
  reste root et communique par son socket Unix.
- Les signatures des paquets sont vérifiées avec le keyring officiel Proxmox,
  lui-même contrôlé avec une somme SHA-256 verrouillée.
- PDM active HTTPS. Le certificat initial est auto-signé ; utilisez un reverse
  proxy de confiance ou limitez le port `8443` à un réseau d'administration.
- Ne versionnez jamais `.env` et limitez ses permissions. Ne commitez jamais un
  vrai `PDM_ROOT_PASSWORD`.
- Consultez la [politique de sécurité](../SECURITY.md) avant de signaler une faille.

La provenance des builds est visible dans
[GitHub Actions](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions),
et chaque release GitHub renvoie vers ses images versionnées.

## Fonctionnement

PDM est normalement livré sous forme de services systemd. Cette image démarre les
mêmes daemons amont sous `tini` :

1. `systemd-journald` tourne seul pour alimenter le journal système PDM.
2. `proxmox-datacenter-privileged-api` tourne en root et expose son socket Unix.
3. `proxmox-datacenter-api` tourne avec `www-data` et sert l'API/UI HTTPS.
4. Si un daemon PDM s'arrête, le conteneur s'arrête pour laisser Docker appliquer
   sa politique de redémarrage.

Aucun service PDM n'est réimplémenté. L'entrypoint remplace uniquement la
supervision et applique la configuration propre au conteneur.

## Build local

Dernière version amont :

```bash
docker build -t pdm:local .
```

Version PDM précise :

```bash
docker build --build-arg PDM_VERSION=1.1.7 -t pdm:1.1.7 .
```

Le Dockerfile verrouille le paquet PDM principal et sélectionne des versions UI
et documentation compatibles lorsque la numérotation amont comporte des trous.

## Scripts complémentaires

Le dossier `scripts/` contient aussi des helpers optionnels pour masquer le
dialogue d'abonnement sur une installation bare-metal PDM, PVE ou PBS. Ils sont
indépendants de l'image, nécessitent root et doivent être relus avant exécution :

- [`disable-pdm-popup.sh`](../scripts/disable-pdm-popup.sh)
- [`disable-proxmox-popup.sh`](../scripts/disable-proxmox-popup.sh)

## Support

Utilisez les [GitHub Issues](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/issues)
pour les bugs et demandes liés au conteneur. Pour un problème PDM reproduit sur
une installation officielle, utilisez les canaux de support Proxmox.

Indiquez le tag ou digest de l'image, les versions Docker/Compose, l'architecture
de l'hôte et les logs utiles après suppression des secrets.

## Licence et marque

Les fichiers de packaging de ce dépôt sont sous licence MIT. Les composants
Proxmox embarqués conservent leurs licences amont, dont AGPL-3.0 ; consultez
[`NOTICE`](../NOTICE) pour les sources et licences.

Proxmox® est une marque déposée de Proxmox Server Solutions GmbH. Ce projet n'est
ni affilié à, ni approuvé par, ni supporté par Proxmox.
