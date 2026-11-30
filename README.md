# Proxmox Datacenter Manager for Docker

**Unofficial container image for homelabs and testing · Linux amd64 only**

[Lire en français](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/README.fr.md)

Use the Proxmox Datacenter Manager web interface to manage Proxmox VE clusters from a Docker host. TWT Cloud maintains the container packaging. For production deployments, follow the [official Proxmox installation guide](https://pdm.proxmox.com/docs/installation.html).

[Docker Hub](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager) · [GitHub Releases](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/releases) · [CI](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/actions/workflows/ci.yml)

## Quick start

Use Docker Engine and Docker Compose v2 on a Linux amd64 host with port 8443 available. Keep the management port on a trusted network.

```sh
git clone https://github.com/TWTCloud/Proxmox-Datacenter-Manager.git pdm-docker
cd pdm-docker
```

In `docker-compose.yml`, replace the example `PDM_ROOT_PASSWORD` value with a strong, unique password before starting the service.

```sh
docker compose up -d
docker compose ps
```

Open `https://<host>:8443` and sign in as `root@pam`. A new instance uses a self-signed certificate. The named volumes store configuration, TLS keys and state. Keep them when recreating the container and back them up before an upgrade.

## Images and upgrades

Both registries publish Linux amd64 images under the established package names.

| Registry | Image |
| --- | --- |
| GitHub Container Registry | `ghcr.io/williamboglietti/proxmox-datacenter-manager` |
| Docker Hub | `docker.io/williamboglietti/proxmox-datacenter-manager` |

Use an exact version tag or image digest for a repeatable installation. See the [release notes](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/releases) for available versions. To upgrade, set the desired image reference in Compose, then run `docker compose pull` and `docker compose up -d`. Docker manages the container lifecycle and updates are delivered by replacing the image.

The [maintenance guide](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/docs/maintenance.md) covers configuration, persistence, local builds and standalone scripts.

## Support and licensing

For container packaging bugs, [open a GitHub issue](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/issues/new/choose). Report vulnerabilities through the [security policy](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/SECURITY.md). See the [contribution guide](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/CONTRIBUTING.md) for local checks.

The packaging files use the [MIT License](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/LICENSE). The [third-party notice](https://github.com/TWTCloud/Proxmox-Datacenter-Manager/blob/main/NOTICE) identifies the licenses and source locations for bundled software. Proxmox is a registered trademark of Proxmox Server Solutions GmbH.
