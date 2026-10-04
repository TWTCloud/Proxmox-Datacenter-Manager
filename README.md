# Proxmox Datacenter Manager — Docker Image

Run [Proxmox Datacenter Manager](https://www.proxmox.com/en/products/proxmox-datacenter-manager/overview)
in a Docker container, using the official Proxmox packages and without running
systemd as PID 1.

[![PDM version](https://img.shields.io/docker/v/williamboglietti/proxmox-datacenter-manager?sort=semver&label=PDM)](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager/tags)
[![Docker pulls](https://img.shields.io/docker/pulls/williamboglietti/proxmox-datacenter-manager)](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager)
[![Publish image](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions/workflows/docker-publish.yml)
[![License](https://img.shields.io/github/license/williamboglietti/Proxmox-Datacenter-Manager)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-linux%2Famd64-2496ED)](#requirements)

**[Documentation française](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/blob/main/docs/README.fr.md)**
· [Docker Hub](https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager)
· [GHCR](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/pkgs/container/proxmox-datacenter-manager)
· [Releases](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/releases)

> **Community project:** this image is not affiliated with or supported by
> Proxmox Server Solutions GmbH. It is designed for labs and evaluation. For a
> supported production deployment, use the
> [official installation method](https://pdm.proxmox.com/docs/installation.html).

## Why this image?

- **Official upstream packages** — PDM is installed from Proxmox's signed
  `pdm-no-subscription` repository; the archive keyring is checksum-pinned.
- **Container-native lifecycle** — `tini` is PID 1, signals are handled cleanly,
  and PDM runs without a privileged container or a full systemd init.
- **Persistent state** — configuration, certificates, keys, and the PDM database
  live in named volumes.
- **Operational defaults** — healthcheck, HTTPS, Docker-managed updates, and UI
  controls adapted to a container environment.
- **Complete version history** — upstream PDM versions are published to both
  GHCR and Docker Hub with matching tags.

## Requirements

| Requirement | Value |
| --- | --- |
| Architecture | `linux/amd64` |
| Runtime | Docker Engine with Compose v2 |
| Web interface | HTTPS on port `8443` by default |
| Upstream base | Debian 13 (`trixie`) + official Proxmox PDM packages |

Proxmox currently publishes PDM packages for amd64 only. This image does not use
emulation or unofficial arm64 packages.

## Quick start

```bash
git clone https://github.com/williamboglietti/Proxmox-Datacenter-Manager.git
cd Proxmox-Datacenter-Manager
cp .env.example .env
chmod 600 .env
```

Set a strong `PDM_ROOT_PASSWORD` in `.env`, then start PDM:

```bash
docker compose up -d
```

Open `https://<docker-host>:8443`, accept the initial self-signed certificate,
and sign in as `root@pam`.

Check the service:

```bash
docker compose ps
docker compose logs -f pdm
```

## Images and tags

The same image is published to both registries:

| Registry | Image |
| --- | --- |
| GHCR | `ghcr.io/williamboglietti/proxmox-datacenter-manager` |
| Docker Hub | `docker.io/williamboglietti/proxmox-datacenter-manager` |

| Tag | Meaning | Recommended use |
| --- | --- | --- |
| `1.1.7` | Exact upstream PDM version | Reproducible deployments |
| `1.1` | Newest patch release in the `1.1` series | Controlled minor line |
| `latest` | Newest PDM version available in the Proxmox repository | Labs that should follow upstream |

Exact version tags keep the PDM version fixed, but may be rebuilt when this
repository receives container-packaging fixes. Pin the image digest as well when
byte-for-byte immutability is required.

## Updating

PDM is updated by replacing the container image, not by running `apt upgrade`
inside the container:

```bash
docker compose pull
docker compose up -d
```

Volumes are preserved when the container is recreated. The scheduled publication
workflow detects new upstream PDM packages and publishes their exact version tag;
the `latest` and `X.Y` aliases move only when appropriate.

## Configuration

| Variable | Image default | Description |
| --- | --- | --- |
| `PDM_ROOT_PASSWORD` | — | Password for `root@pam`, reapplied on every start |
| `PDM_PORT` | `8443` | HTTPS port used by the PDM API and UI |
| `TZ` | system default | Timezone, for example `Europe/Paris` |
| `DISABLE_SUBSCRIPTION_NAG` | `false` | Hide the “No valid subscription” dialog |
| `DISABLE_UPDATES_TAB` | `true` | Hide in-container package updates |
| `DISABLE_POWER_BUTTONS` | `true` | Hide reboot/shutdown actions managed by Docker |
| `DISABLE_SUBSCRIPTION_PANEL` | `true` | Hide the local subscription menu |
| `DISABLE_NETWORK_EDIT` | `true` | Make Docker-managed network/time settings read-only |
| `DISABLE_REPOSITORIES` | `true` | Hide repository management and clear runtime APT sources |

The supplied Compose file enables the container-oriented UI defaults. Each toggle
can be set to `false` when the original PDM control must remain visible.

The Docker hostname becomes the PDM node name. DNS is inherited from the host by
default and can be overridden with Compose `dns` and `dns_search` settings.

## Persistence

| Volume | Contents |
| --- | --- |
| `/etc/proxmox-datacenter-manager` | Configuration, certificates, and keys |
| `/var/lib/proxmox-datacenter-manager` | PDM state and database |

Back up both volumes before a major upgrade. The root password is declarative:
when `PDM_ROOT_PASSWORD` is set, it is applied again after every container
recreation.

## Security and trust

- The image requires no `privileged: true` mode and no additional Linux
  capabilities.
- The public API/UI daemon runs as `www-data`; the upstream privileged daemon
  remains root and communicates through its Unix socket.
- Package signatures are verified through the official Proxmox archive keyring.
  The downloaded keyring is additionally checked against a pinned SHA-256.
- HTTPS is enabled by PDM. The first-run certificate is self-signed; use a trusted
  reverse proxy or restrict port `8443` to a management network when appropriate.
- Keep `.env` out of source control and restrict its permissions. Never commit a
  real `PDM_ROOT_PASSWORD`.
- Review the [security policy](SECURITY.md) before reporting a vulnerability.

Build provenance is visible in
[GitHub Actions](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/actions),
and each GitHub release links to its versioned images.

## How it works

PDM normally ships as systemd services. This image starts the same upstream
daemons under `tini`:

1. `systemd-journald` runs standalone so the PDM System Log view remains useful.
2. `proxmox-datacenter-privileged-api` runs as root and exposes its Unix socket.
3. `proxmox-datacenter-api` runs as `www-data` and serves the HTTPS API and UI.
4. If either PDM daemon exits, the container stops so Docker can apply its restart
   policy.

No PDM service is reimplemented. The container entrypoint only replaces service
supervision and applies container-specific configuration.

## Build locally

Build the newest upstream version:

```bash
docker build -t pdm:local .
```

Build a specific PDM version:

```bash
docker build --build-arg PDM_VERSION=1.1.7 -t pdm:1.1.7 .
```

The Dockerfile pins the main PDM package and selects compatible UI and
documentation package versions when upstream numbering contains gaps.

## Related helper scripts

The `scripts/` directory also contains optional helpers for suppressing the
subscription dialog on bare-metal PDM, PVE, or PBS installations. They are
independent from this container image, require root access, and should be reviewed
before use:

- [`disable-pdm-popup.sh`](scripts/disable-pdm-popup.sh)
- [`disable-proxmox-popup.sh`](scripts/disable-proxmox-popup.sh)

## Support

Use [GitHub Issues](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/issues)
for container-specific bugs and feature requests. For PDM product issues that also
occur on an official installation, use the Proxmox support channels.

When reporting a problem, include the image tag or digest, Docker/Compose version,
host architecture, and relevant container logs with secrets removed.

## License and trademark

The packaging files in this repository are licensed under MIT. Bundled Proxmox
components retain their upstream licenses, including AGPL-3.0; see
[`NOTICE`](NOTICE) for source and license details.

Proxmox® is a registered trademark of Proxmox Server Solutions GmbH. This project
is not affiliated with, endorsed by, or supported by Proxmox.
