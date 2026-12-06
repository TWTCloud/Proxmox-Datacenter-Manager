# Proxmox Datacenter Manager - image conteneur (sans systemd).
# Installe les paquets .deb officiels Proxmox depuis le dépôt PDM.
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

LABEL org.opencontainers.image.title="Proxmox Datacenter Manager"
LABEL org.opencontainers.image.description="Unofficial Linux amd64 container for Proxmox Datacenter Manager, intended for homelabs and testing."
LABEL org.opencontainers.image.source="https://github.com/TWTCloud/Proxmox-Datacenter-Manager"
LABEL org.opencontainers.image.documentation="https://github.com/TWTCloud/Proxmox-Datacenter-Manager#readme"
LABEL org.opencontainers.image.url="https://hub.docker.com/r/williamboglietti/proxmox-datacenter-manager"
LABEL org.opencontainers.image.vendor="TWT Cloud"

ENV DEBIAN_FRONTEND=noninteractive \
    DEBCONF_NOWARNINGS=yes

# SHA256 attendu du keyring officiel Proxmox (vérifié au build).
ARG PROXMOX_KEYRING_SHA256=136673be77aba35dcce385b28737689ad64fd785a797e57897589aed08db6e45

# 1. Dépendances système minimales + patch sécurité de l'image de base.
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        wget \
        ca-certificates \
        procps \
        iproute2 \
        tini && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# 2. Keyring GPG Proxmox + vérification SHA256 (le build échoue en cas de mismatch).
RUN wget -qO /usr/share/keyrings/proxmox-archive-keyring.gpg \
        https://enterprise.proxmox.com/debian/proxmox-archive-keyring-trixie.gpg && \
    echo "${PROXMOX_KEYRING_SHA256}  /usr/share/keyrings/proxmox-archive-keyring.gpg" | sha256sum -c -

# 3. Source commune à la détection, au build et à la promotion à blanc.
COPY scripts/pdm.sources /etc/apt/sources.list.d/proxmox.sources

# Version PDM à embarquer. Vide = dernière disponible (méta-paquet). Sinon, build
# reproductible d'une version historique (ex. 1.0.7) : on pinne le paquet principal
# et on choisit la -ui/-docs compatible (voir étape 4).
ARG PDM_VERSION=
# Tous deux fournis par le plan. Le chemin historique reste disponible sans eux.
ARG PDM_APT_INRELEASE_SHA256=
ARG PDM_APT_PACKAGE_SHA256=

# 4. Installe le cœur PDM (daemons) + l'interface web + la doc locale.
# debian:*-slim exclut /usr/share/doc/* via dpkg ; on réinclut la doc HTML de PDM
# (avant l'install) pour que le bouton « Documentation » (route /docs) soit servi.
#
# Deux chemins :
#  - PDM_VERSION vide -> méta-paquet container-meta (tire daemons+ui+docs+systemd).
#  - PDM_VERSION fixé -> on pinne `proxmox-datacenter-manager=$PDM_VERSION` et on
#    choisit la plus haute -ui/-docs <= cette version. Le versionning de -ui/-docs
#    a des trous (ex. pas de -ui 1.1.4, pas de -docs 1.0.3) ; pinner naïvement
#    `=$PDM_VERSION` casserait. container-meta (1.1.0 uniquement, deps non
#    versionnées) est inadapté ici : on installe `systemd` explicitement pour que
#    journald (onglet « Journal système ») reste disponible.
RUN apt-get update && \
    echo 'path-include /usr/share/doc/proxmox-datacenter-manager/html/*' \
        > /etc/dpkg/dpkg.cfg.d/pdm-docs && \
    if [ -n "$PDM_APT_INRELEASE_SHA256$PDM_APT_PACKAGE_SHA256" ]; then \
        test -n "$PDM_VERSION" && test -n "$PDM_APT_INRELEASE_SHA256" && \
        test -n "$PDM_APT_PACKAGE_SHA256" && test "$(dpkg --print-architecture)" = amd64 && \
        printf '%s  %s\n' "$PDM_APT_INRELEASE_SHA256" \
            /var/lib/apt/lists/download.proxmox.com_debian_pdm_dists_trixie_InRelease \
            | sha256sum -c - || exit 1; \
    fi && \
    if [ -z "$PDM_VERSION" ]; then \
        apt-get install -y --no-install-recommends \
            proxmox-datacenter-manager-container-meta \
            proxmox-datacenter-manager-ui \
            proxmox-datacenter-manager-docs ; \
    else \
        pick() { best=""; for c in $(apt-cache madison "$1" | awk '{print $3}'); do \
            if dpkg --compare-versions "$c" le "$PDM_VERSION" && \
               { [ -z "$best" ] || dpkg --compare-versions "$c" gt "$best"; }; then best="$c"; fi; \
          done; echo "$best"; }; \
        UI_VER="$(pick proxmox-datacenter-manager-ui)"; \
        DOCS_VER="$(pick proxmox-datacenter-manager-docs)"; \
        echo "Building PDM=$PDM_VERSION (ui=$UI_VER docs=$DOCS_VER)"; \
        [ -n "$UI_VER" ] || { echo "no -ui <= $PDM_VERSION" >&2; exit 1; }; \
        CORE="proxmox-datacenter-manager=$PDM_VERSION"; \
        if [ -n "$PDM_APT_PACKAGE_SHA256" ]; then \
            DOWNLOAD_DIR="$(mktemp -d)" || exit 1; \
            chmod 755 "$DOWNLOAD_DIR" && (cd "$DOWNLOAD_DIR" && apt-get download "$CORE") || exit 1; \
            set -- "$DOWNLOAD_DIR"/*.deb; \
            test "$#" -eq 1 && test -f "$1" && \
                printf '%s  %s\n' "$PDM_APT_PACKAGE_SHA256" "$1" | sha256sum -c - || exit 1; \
            CORE="$1"; \
        fi; \
        apt-get install -y --no-install-recommends \
            systemd "$CORE" \
            "proxmox-datacenter-manager-ui=$UI_VER" \
            ${DOCS_VER:+"proxmox-datacenter-manager-docs=$DOCS_VER"} && \
        test "$(dpkg-query -W -f='${Version}' proxmox-datacenter-manager)" = "$PDM_VERSION" ; \
    fi && \
    # Supprime wget (utilisé uniquement pour le keyring, inutile au runtime).
    apt-get purge -y --auto-remove wget && \
    # container-meta ajoute le dépôt enterprise : inutile sur une image
    # no-subscription (401 sur apt update) et trompeur — on le retire.
    # debian.sources : inutile au runtime (aucune MAJ par apt).
    rm -f /etc/apt/sources.list.d/pdm-enterprise.sources \
          /etc/apt/sources.list.d/debian.sources && \
    apt-get clean && rm -rf /var/lib/apt/lists/* /var/log/apt/* /var/log/dpkg.log /tmp/*

# 5. Dossiers runtime et de persistance.
RUN mkdir -p \
        /run/proxmox-datacenter-manager \
        /etc/proxmox-datacenter-manager \
        /var/lib/proxmox-datacenter-manager \
        /var/log/proxmox-datacenter-manager && \
    chown -R www-data:www-data \
        /var/lib/proxmox-datacenter-manager \
        /var/log/proxmox-datacenter-manager

COPY LICENSE NOTICE /usr/share/doc/proxmox-datacenter-manager-docker/
COPY disable-subscription-nag.html /usr/local/share/pdm/disable-subscription-nag.html
COPY disable-updates-tab.html /usr/local/share/pdm/disable-updates-tab.html
COPY disable-power-buttons.html /usr/local/share/pdm/disable-power-buttons.html
COPY disable-subscription-panel.html /usr/local/share/pdm/disable-subscription-panel.html
COPY disable-network-edit.html /usr/local/share/pdm/disable-network-edit.html
COPY disable-repositories.html /usr/local/share/pdm/disable-repositories.html
# Config journald (volatile, sans audit) ; le paquet systemd est déjà tiré par PDM.
COPY journald.conf /etc/systemd/journald.conf
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 8443

# Santé : l'API répond "pong" sur /api2/json/ping (port = PDM_PORT, défaut 8443).
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS --insecure "https://localhost:${PDM_PORT:-8443}/api2/json/ping" || exit 1

VOLUME ["/etc/proxmox-datacenter-manager", "/var/lib/proxmox-datacenter-manager"]

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
