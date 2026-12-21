# Outillage Réseau & Sécurité 0$ — Supela‑K3‑Ω

Catalogue opérationnel et CLI **100% open‑source / natifs OS (`0$`)** pour couvrir l'ensemble des besoins réseau, TLS, segmentation Purdue, IDS/DPI, PKI, SIEM et supply chain du projet Supela, conformément à [`VALIDATEURS.md`](../VALIDATEURS.md) et la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

## Matrice de la stack réseau 0$

Source de vérité : [`net_stack_zero_cost.toml`](net_stack_zero_cost.toml).

| ID | Domaine | Remplace (commercial) | Outils 0$ recommandés | Licence |
| --- | --- | --- | --- | --- |
| `NET-FW-01` | Pare-feu & Zones/Conduits Purdue | Palo Alto / Fortinet | `OPNsense`, `nftables`, `ufw`, `Windows Firewall (netsh)` | BSD / GPL / OS |
| `NET-DPI-02` | IDS/IPS & DPI OT (Modbus/Profinet/OPC UA) | Nozomi / Claroty / Dragos | `Suricata`, `Zeek`, `Wireshark / tshark` | GPL / BSD |
| `NET-VPN-03` | Mesh Zero-Trust & Tunnels | SD-WAN / VPN payants | `WireGuard`, `Headscale`, `Nebula` | GPL / BSD / MIT |
| `NET-DIODE-04` | Relais unidirectionnel logique (repli logiciel) | Data Diodes logicielles | `socat` + `nftables` + signature + `supela_cert.gates` | GPL / MIT |
| `NET-PKI-05` | PKI interne X.509 & mTLS | PKI d'entreprise | `step-ca`, `OpenSSL`, `Let's Encrypt` | Apache-2.0 |
| `NET-PROXY-06` | Reverse Proxy TLS 1.3 & DNS filtrant | WAF / DNS Appliances | `Caddy`, `NGINX`, `HAProxy`, `Unbound`, `CoreDNS`, `Pi-hole` | Apache / BSD / GPL |
| `NET-SIEM-07` | SIEM, collecte & logs append-only | Splunk / QRadar | `Wazuh`, `Vector`, `Prometheus`, `Grafana Loki`, `chattr +a`, MinIO | GPL / MPL / Apache |
| `NET-SUPPLY-08` | Supply Chain, SBOM, CVE & Secrets | Suites SAST/SCA payantes | `uv`, `Syft`, `Grype`, `Trivy`, `Gitleaks`, `Cosign`, `supela_cert` | Apache-2.0 / MIT |
| `NET-DIAG-09` | Diagnostic réseau, SSH & TLS | Sondes payantes | `curl`, `OpenSSH`, `nmap`, `tcpdump`, `supela_diag.ps1` | Open Source / OS |

## Commandes d'utilisation

### 1. Inventaire local des outils 0$ (hors-ligne, zéro secret)

```powershell
python -m supela_config.net_zero_cost --mode inventory
python -m supela_config.net_zero_cost --mode validate
python -m supela_config.net_zero_cost --mode probe
```

### 2. Générer un modèle de configuration 0$ prêt à adapter

```powershell
python -m supela_config.net_zero_cost --mode template --template nftables
python -m supela_config.net_zero_cost --mode template --template wireguard
python -m supela_config.net_zero_cost --mode template --template suricata
python -m supela_config.net_zero_cost --mode template --template caddy
python -m supela_config.net_zero_cost --mode template --template windows-firewall
```

Via le point d'entrée `uv` :

```powershell
uv run supela-net --mode inventory
```

## Notes Linux/WSL & Proxy d'entreprise

- Dans WSL/Linux, installer `uv`/`uvx` sans coût via `curl -LsSf https://astral.sh/uv/install.sh | sh`, puis les outils système (`sudo apt-get install -y nftables suricata wireguard openssl caddy vector nmap tcpdump`).
- Les variables `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` contenant des identifiants en clair (`user:password@`) sont **rejetées en mode fail-closed** par `inventory_local_net_tools` et `supela_diag.ps1`.

## Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Statut** : `DRAFT` | **Contexte temporel** : `2026-12-05T00:00:00Z` | **Mode d'archivage** : `local-git-sha256-k3`.
- **Observé** : validation du catalogue `cost_usd = 0`, présence réelle des binaires locaux dans `$PATH`, état de la boucle `127.0.0.1` et présence booléenne des variables proxy/TLS.
- **Inféré** : les modèles `nftables`, `WireGuard`, `Suricata`, `Caddy` et `Windows Firewall` couvrent les contrôles logiciels de base sans coût de licence.
- **Non démontré** : un outillage logiciel 0$ ne remplace ni une Data Diode physique par fibre optique, ni un HSM qualifié ANSSI, ni une certification tierce partie (`IEC 62443`, `Common Criteria`, `ISO 19011:2026`).
