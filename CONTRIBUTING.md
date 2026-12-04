# Contributing

Contributions to the container packaging and documentation are welcome in English or French. For a change to upstream PDM itself, see the [Proxmox contribution guide](https://proxmox.com/en/about/open-source/developers).

Open a pull request with the problem, the change and the verification steps. Update both README languages when changing installation or support information.

```sh
python3 .github/scripts/test_classify_changes.py
bash -n entrypoint.sh
for script in scripts/*.sh; do bash -n "$script"; done
docker compose config --quiet
```

For changes to the image or startup scripts, build and smoke-test the Linux amd64 image locally or use the pull request CI. See the [maintenance guide](docs/maintenance.md). Report security issues privately using [SECURITY.md](SECURITY.md).
