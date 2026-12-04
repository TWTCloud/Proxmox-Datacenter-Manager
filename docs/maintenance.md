# Container maintenance

[English README](../README.md) · [README français](../README.fr.md)

## Configuration

Set the following options in `docker-compose.yml`. The first defaults below are those of the image. The example Compose file sets its own password placeholder, subscription popup preference and timezone.

| Environment variable | Image default | Behavior |
| --- | --- | --- |
| `PDM_ROOT_PASSWORD` | Unset | Sets the `root@pam` password on each start. |
| `PDM_PORT` | `8443` | Changes the web/API port. Update the Compose port mapping and health check to match. |
| `DISABLE_SUBSCRIPTION_NAG` | `false` | Hides the subscription dialog. |
| `DISABLE_UPDATES_TAB` | `true` | Hides the Updates tab. Replace the image to update. |
| `DISABLE_POWER_BUTTONS` | `true` | Hides power controls in the UI. |
| `DISABLE_SUBSCRIPTION_PANEL` | `true` | Hides the local subscription panel. |
| `DISABLE_NETWORK_EDIT` | `true` | Makes the Network & Time view read-only. |
| `DISABLE_REPOSITORIES` | `true` | Hides the Repositories tab and clears apt sources. |
| `TZ` | Unset | Sets the container time zone. |

Configure DNS and search domains with Docker’s `dns` and `dns_search` settings. Provide a resolvable hostname and search domain when the container needs to generate its own HTTPS certificate. For a disposable local test, the CI uses hostname `pdm` and search domain `test`.

The container runs the privileged API and the web API via `tini`. The web API runs as `www-data`. The health check calls `/api2/json/ping` over localhost HTTPS. The Compose volumes persist `/etc/proxmox-datacenter-manager` (configuration and TLS keys) and `/var/lib/proxmox-datacenter-manager` (state).

## Build locally

```sh
docker build --platform linux/amd64 -t pdm:local .
```

To build an available historical version, pass `--build-arg PDM_VERSION=<version>`. The build pins the core package and selects compatible UI and documentation packages. Publishing and historical build workflows are maintainer operations.

## Standalone utilities

This repository also includes separate scripts for [PDM](../scripts/disable-pdm-popup.sh) and [PVE/PBS](../scripts/disable-proxmox-popup.sh). They change the managed host and run as root. Review the script before use. `--persist` reapplies the change after boot and package updates, and `--revert` undoes it. These utilities are community-maintained.
