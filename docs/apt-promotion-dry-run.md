# Qualification à blanc des versions PDM

## Capturer et détecter

La source commune à la détection, au build et à la promotion est `scripts/pdm.sources`. Depuis la racine HTTPS déclarée, récupérer `dists/trixie/InRelease` et `dists/trixie/pdm-no-subscription/binary-amd64/Packages.gz`. Enregistrer les deux fichiers directement dans chaque répertoire de capture, sous les noms `InRelease` et `Packages.gz`. Indiquer le chemin de la première capture dans `detection` et celui de la seconde dans `promotion`.

Conserver la date de récupération séparément et reprendre une capture juste avant de décider des alias. Utiliser le trousseau Trixie officiel vérifié par le SHA-256 déjà épinglé, puis lancer localement le planificateur avec `gpgv` et `dpkg` disponibles.

```bash
python3 scripts/pdm-apt-plan.py --keyring "$keyring" "$detection" detect > "$plan"
```

Le plan fixe la version Debian complète, la signature, les SHA-256 du Release et de l’index, le chemin du paquet et son empreinte. Pour un choix historique, passer `detect --version "$version_debian"`. Ne pas déduire une version APT d'un tag Git ou OCI.

## Construire localement

Sur un banc Linux amd64 autorisé, transmettre les trois valeurs de `build_args` au Dockerfile local via les arguments `PDM_VERSION`, `PDM_APT_INRELEASE_SHA256` et `PDM_APT_PACKAGE_SHA256`. Utiliser une image chargée uniquement dans le moteur isolé, sans publication, cache distant ou réutilisation d’une couche APT plus ancienne. Le Dockerfile vérifie l'InRelease effectivement utilisé par APT, demande la version Debian exacte du cœur, vérifie le .deb obtenu et compare la version réellement installée avant de terminer le build. Les paquets UI/docs et le reste du graphe continuent de suivre la sélection existante du Dockerfile. Cette qualification ne fixe pas le méta-paquet conteneur.

Obtenir la version brute `dpkg-query -W -f='${Version}' proxmox-datacenter-manager` et le digest du manifeste OCI du candidat amd64 à partir du même artefact. Conserver ensemble ces preuves, le plan initial et l'identité de la base. Le script ne collecte lui-même ni le digest ni l’état des registres.

## Calculer une décision de tags

L’inventaire JSON local comporte les clés `ghcr-personnel`, `ghcr-twtcloud` et `dockerhub`. Dans chaque registre et pour chaque tag envisagé, `null` signifie une absence vérifiée. Un tag existant est décrit par `{"digest":"sha256:…","version":"version Debian complète vérifiée"}`. Un tag absent de l’inventaire a un état inconnu. Renseigner les trois constats au même jalon. Une erreur de lecture du registre ne vaut pas absence.

```bash
python3 scripts/pdm-apt-plan.py --keyring "$keyring" "$detection" promote \
  --plan "$plan" --installed "$installed" --digest "$manifest" \
  --inventory "$inventory" --snapshot "$promotion"
```

La commande vérifie de nouveau le plan initial. Elle imprime une décision par tag et sa raison, sans effectuer de mutation. Une version canonique comme `1.2.1` conserve le tag exact usuel. Les versions avec epoch, révision ou suffixe prennent un tag exact `deb-` suivi de l'encodage hexadécimal réversible, évitant la collision de versions raccourcies. `latest` et l’alias mineur sont calculés séparément par ordre Debian. Une capture indisponible ou invalide bloque les alias, un paquet disparu ou modifié bloque tous les tags et une collision du tag exact bloque la promotion. Un alias existant vérifié plus récent est conservé. Une capture différente est signalée et l’alias peut rester admissible si la capture plus récente valide le même paquet et le confirme en tête pour cette série.

Avant toute adoption côté GitHub, qualifier ce chemin sur Linux amd64 et définir la preuve qui lie le plan de build au manifeste exact, la collecte expurgée des tags, la sérialisation des promoteurs et une nouvelle lecture des collisions au moment de publier. Les workflows de publication existants ne consomment pas ce plan.
