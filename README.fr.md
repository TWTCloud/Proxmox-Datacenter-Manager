# Proxmox Datacenter Manager pour Docker

**Image non officielle pour les labs personnels et les tests · Linux amd64 uniquement**

[Read in English](README.md)

Utilisez l’interface web de Proxmox Datacenter Manager pour administrer vos clusters Proxmox VE depuis un hôte Docker. TWT Cloud maintient le packaging du conteneur. Pour la production, suivez le [guide d’installation officiel de Proxmox](https://pdm.proxmox.com/docs/installation.html).

[Docker Hub](https://hub.docker.com/r/twtcloud/proxmox-datacenter-manager) · [Versions GitHub](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/releases) · [CI](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/actions/workflows/ci.yml)

## Démarrage rapide

Utilisez Docker Engine et Docker Compose v2 sur un hôte Linux amd64 avec le port 8443 disponible. Réservez le port d’administration à un réseau de confiance.

```sh
git clone https://github.com/TWTCloud/Proxmox-Datacenter-Manager.git pdm-docker
cd pdm-docker
```

Dans `docker-compose.yml`, remplacez la valeur d’exemple de `PDM_ROOT_PASSWORD` par un mot de passe unique et robuste avant le démarrage.

```sh
docker compose up -d
docker compose ps
```

Ouvrez `https://<hôte>:8443` et connectez-vous en tant que `root@pam`. Une nouvelle instance utilise un certificat autosigné. Les volumes nommés conservent la configuration, les clés TLS et l’état. Gardez-les lors d’une recréation du conteneur et sauvegardez-les avant une mise à jour.

## Images et mises à jour

TWT Cloud publie les mêmes images Linux amd64 dans ses deux registres. Le paquet GHCR historique est gelé : ses tags existants restent disponibles, mais il ne reçoit plus de nouvelle version.

| Distribution | Image publique |
| --- | --- |
| **TWT Cloud / GHCR** | [`ghcr.io/twtcloud/proxmox-datacenter-manager`](https://github.com/orgs/TWTCloud/packages/container/package/proxmox-datacenter-manager) |
| **TWT Cloud / Docker Hub** | [`docker.io/twtcloud/proxmox-datacenter-manager`](https://hub.docker.com/r/twtcloud/proxmox-datacenter-manager) |
| GHCR historique (gelé) | [`ghcr.io/williamboglietti/proxmox-datacenter-manager`](https://github.com/users/williamboglietti/packages/container/package/proxmox-datacenter-manager) |

Le fichier Compose d’exemple fixe une version exacte. Fixez un tag de version ou un digest d’image pour reproduire l’installation ; `latest` est un tag mobile. Consultez les [notes de version](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/releases) pour choisir une version. Pour mettre à jour, indiquez l’image souhaitée dans Compose, puis exécutez `docker compose pull` et `docker compose up -d`. Docker pilote le conteneur et applique les mises à jour en remplaçant l’image.

Le [guide de maintenance](docs/maintenance.md) décrit la configuration, la persistance, la construction locale et les scripts autonomes.

## Support et licences

Pour un problème de packaging, [ouvrez une issue GitHub](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/issues/new/choose). Pour une vulnérabilité, suivez la [politique de sécurité](SECURITY.md). Le [guide de contribution](CONTRIBUTING.md) détaille les vérifications locales.

Les fichiers de packaging relèvent de la [licence MIT](LICENSE). La [notice des composants tiers](NOTICE) précise les licences et l’accès aux sources des logiciels embarqués. Proxmox est une marque déposée de Proxmox Server Solutions GmbH.
