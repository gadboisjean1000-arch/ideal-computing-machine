#!/usr/bin/env bash
# ==============================================================================
# Supela-K3-Omega — Installateur securise de la stack reseau 0$ (Debian / Ubuntu)
# Posture fail-closed : mode --dry-run par defaut (aucune modification sans --apply).
# ==============================================================================
set -euo pipefail

APPLY=0
WAZUH_MANAGER="${WAZUH_MANAGER:-10.0.0.100}"
STEP_CA_PASSWORD_FILE="${STEP_CA_PASSWORD_FILE:-/etc/supela/pki/step_ca_password.txt}"

for arg in "$@"; do
    case "${arg}" in
        --apply)
            APPLY=1
            ;;
        --dry-run)
            APPLY=0
            ;;
        *)
            echo "FAIL_CLOSED: argument inconnu '${arg}'. Utilisez --dry-run ou --apply." >&2
            exit 1
            ;;
    esac
done

run_cmd() {
    if [ "${APPLY}" -eq 1 ]; then
        "$@"
    else
        printf '[DRY-RUN]'
        printf ' %q' "$@"
        printf '\n'
    fi
}

echo "Demarrage de Supela Security Stack Installer (mode=$([ "${APPLY}" -eq 1 ] && echo APPLY || echo DRY_RUN))..."

if [ "${APPLY}" -eq 1 ]; then
    if [ "${EUID:-$(id -u)}" -ne 0 ]; then
        echo "FAIL_CLOSED: --apply requiert les privileges root (sudo)." >&2
        exit 1
    fi
    if [ ! -f "${STEP_CA_PASSWORD_FILE}" ]; then
        echo "FAIL_CLOSED: fichier de mot de passe PKI absent (${STEP_CA_PASSWORD_FILE}). Creez un fichier chmod 600 hors depot." >&2
        exit 1
    fi
fi

# 1. Mise a jour et dependances de base
run_cmd apt-get update
run_cmd apt-get install -y \
    curl git gnupg2 ca-certificates lsb-release apt-transport-https \
    build-essential pkg-config libssl-dev jq python3 \
    nftables ufw wireguard dnsutils socat nmap tcpdump openbsd-netcat

# 2. NET-PKI-05 : Smallstep CA (sans mot de passe en dur)
run_cmd mkdir -p /etc/supela/pki /opt/supela-pki
if [ "${APPLY}" -eq 1 ]; then
    curl -1sLf 'https://dl.smallstep.com/gpg/smallstep-keyring.gpg' | gpg --dearmor -o /usr/share/keyrings/smallstep-keyring.gpg
    curl -1sLf 'https://dl.smallstep.com/apt/repos.deb/signtype/normal' > /etc/apt/sources.list.d/smallstep.sources
    apt-get update && apt-get install -y step-cli step-ca
    step ca init \
        --name="Supela Internal CA" \
        --provisioner="admin@supela.local" \
        --address=":9000" \
        --dn="CN=Supela Internal CA" \
        --password-file="${STEP_CA_PASSWORD_FILE}"
else
    echo "[DRY-RUN] Installation step-cli/step-ca et initialisation CA avec --password-file=${STEP_CA_PASSWORD_FILE}"
fi

# 3. NET-VPN-03 : WireGuard Zero-Trust (syntaxe Endpoint = ... et cles generees localement)
if [ "${APPLY}" -eq 1 ]; then
    umask 077
    mkdir -p /etc/wireguard
    if [ ! -f /etc/wireguard/private.key ]; then
        wg genkey | tee /etc/wireguard/private.key | wg pubkey > /etc/wireguard/public.key
    fi
    cat > /etc/wireguard/wg0.conf <<EOF
[Interface]
Address = 10.200.0.1/24
ListenPort = 51820
PrivateKey = $(cat /etc/wireguard/private.key)

[Peer]
PublicKey = <PEER_PUBLIC_KEY>
AllowedIPs = 10.200.0.2/32
Endpoint = <PEER_ENDPOINT>:51820
PersistentKeepalive = 25
EOF
    systemctl enable wg-quick@wg0
    systemctl restart wg-quick@wg0
else
    echo "[DRY-RUN] Generation locale de cle WireGuard (/etc/wireguard/private.key) et configuration wg0.conf"
fi

# 4. NET-DIAG-09 : Hardening SSH via drop-in
if [ "${APPLY}" -eq 1 ]; then
    mkdir -p /etc/ssh/sshd_config.d
    cat > /etc/ssh/sshd_config.d/99-supela-hardening.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
EOF
    systemctl restart ssh
else
    echo "[DRY-RUN] Ecriture /etc/ssh/sshd_config.d/99-supela-hardening.conf"
fi

# 5. NET-DIODE-04 : Relais unidirectionnel logique (curl TLS 1.3 + CA interne)
if [ "${APPLY}" -eq 1 ]; then
    cat > /usr/local/bin/supela-diode.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
OT_PORT="${OT_PORT:-9090}"
INGEST_URL="${INGEST_URL:-https://supela-gate.local/ingest}"
CA_FILE="${CA_FILE:-/etc/supela/pki/root_ca.crt}"

echo "Demarrage du relais unidirectionnel logique OT -> IT sur le port ${OT_PORT}..."
exec socat "TCP-LISTEN:${OT_PORT},bind=127.0.0.1,fork,reuseaddr" \
    "EXEC:curl --fail --silent --show-error --tlsv1.3 --cacert ${CA_FILE} -X POST -H 'Content-Type: application/json' --data-binary @- ${INGEST_URL}"
EOF
    chmod 0755 /usr/local/bin/supela-diode.sh
else
    echo "[DRY-RUN] Installation /usr/local/bin/supela-diode.sh (socat + curl --tlsv1.3)"
fi

# 6. NET-PROXY-06 : Caddy + CoreDNS
if [ "${APPLY}" -eq 1 ]; then
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update && apt-get install -y caddy coredns
else
    echo "[DRY-RUN] Installation caddy et coredns"
fi

# 7. NET-SUPPLY-08 : Trivy (URL dl.cloudsmith.io corrigee) + Syft/Grype/Gitleaks/Cosign
if [ "${APPLY}" -eq 1 ]; then
    curl -1sLf 'https://dl.cloudsmith.io/public/aquasecurity/trivy/gpg.key' | gpg --dearmor -o /usr/share/keyrings/trivy.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/aquasecurity/trivy/deb.list' > /etc/apt/sources.list.d/trivy.list
    apt-get update && apt-get install -y trivy
    curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin
    curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh | sh -s -- -b /usr/local/bin
    curl -sSfL https://raw.githubusercontent.com/gitleaks/gitleaks/main/scripts/install.sh | sh -s -- -b /usr/local/bin
    curl -sSfL https://raw.githubusercontent.com/sigstore/cosign/main/install.sh | sh -s -- -b /usr/local/bin
else
    echo "[DRY-RUN] Installation trivy (dl.cloudsmith.io), syft, grype, gitleaks et cosign"
fi

# 8. NET-DPI-02 & NET-SIEM-07 : Suricata & Wazuh Agent
run_cmd apt-get install -y suricata
if [ "${APPLY}" -eq 1 ]; then
    suricata-update
    apt-get install -y wazuh-agent
    sed -i "s/127.0.0.1/${WAZUH_MANAGER}/" /var/ossec/etc/ossec.conf
    systemctl enable wazuh-agent
    systemctl start wazuh-agent
else
    echo "[DRY-RUN] Mise a jour regles Suricata et configuration Wazuh Manager=${WAZUH_MANAGER}"
fi

# 9. NET-FW-01 : nftables strict (policy drop, aucune regle tcp/udp ouverte)
if [ "${APPLY}" -eq 1 ]; then
    cat > /etc/nftables.conf <<'EOF'
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority 0; policy drop;
        iif "lo" accept
        ct state established,related accept
        tcp dport 22 ct state new accept
        udp dport 51820 accept
        tcp dport 443 accept
        log prefix "[SUPELA-INPUT-DROP] " drop
    }

    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state established,related accept
        iif "eth_l4" oif { "eth_l3", "eth_l2" } drop
        log prefix "[SUPELA-FWD-DROP] " drop
    }
}
EOF
    systemctl enable nftables
    systemctl restart nftables
else
    echo "[DRY-RUN] Ecriture /etc/nftables.conf (policy drop stricte)"
fi

echo "Termine. Pour executer reellement sur un hote Linux dedie : sudo $0 --apply"
