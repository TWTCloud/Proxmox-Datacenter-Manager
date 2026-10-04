# Security Policy

## Supported versions

Container-packaging security fixes are applied to the newest published image.
Historical PDM tags remain available for compatibility but do not receive
backported packaging fixes unless explicitly rebuilt.

Always prefer the newest supported PDM version for an internet-connected
deployment.

## Reporting a vulnerability

Do not disclose a suspected vulnerability in a public issue.

Use GitHub's
[private vulnerability reporting](https://github.com/williamboglietti/Proxmox-Datacenter-Manager/security/advisories/new)
and include:

- the affected image tag or digest;
- Docker and host versions;
- reproduction steps and expected impact;
- relevant logs with credentials and personal data removed.

Container-specific reports will be investigated in this repository. Vulnerabilities
in the upstream PDM packages should also be reported through the official Proxmox
security process.

## Deployment notes

- Restrict the PDM HTTPS port to trusted administration networks.
- Replace or terminate the initial self-signed certificate as appropriate.
- Store `PDM_ROOT_PASSWORD` outside source control with restrictive permissions.
- Back up both persistent volumes before upgrades.
- Use an exact image tag and digest when deployment immutability is required.
