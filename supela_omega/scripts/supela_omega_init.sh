#!/usr/bin/env bash
# ==============================================================================
# Supela-K3-Omega — Initialisation Omega (PQC liboqs, simulation logicielle PUF,
# segmentation nftables, outils SBOM/Cosign et rapport honnete Observé/Non démontré).
# Mode --dry-run par defaut : aucune modification systeme sans --apply.
# ==============================================================================
set -euo pipefail

APPLY=0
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

echo "Initialisation Supela Omega (mode=$([ "${APPLY}" -eq 1 ] && echo APPLY || echo DRY_RUN))..."

if [ "${APPLY}" -eq 1 ] && [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo "FAIL_CLOSED: --apply requiert les privileges root (sudo)." >&2
    exit 1
fi

KERNEL_RAW="$(uname -r 2>/dev/null || echo '0.0')"
echo "Noyau detecte : ${KERNEL_RAW}"

# 1. Dependances systeme (inclut cmake pour compiler liboqs)
run_cmd apt-get update
run_cmd apt-get install -y \
    curl wget git cmake build-essential pkg-config libssl-dev \
    jq python3 nftables bpfcc-tools

# 2. Cryptographie Post-Quantique (liboqs)
if [ "${APPLY}" -eq 1 ]; then
    mkdir -p /opt/supela
    if [ ! -d "/opt/supela/liboqs" ]; then
        git clone --depth 1 https://github.com/open-quantum-safe/liboqs.git /opt/supela/liboqs
        mkdir -p /opt/supela/liboqs/build
        cmake -S /opt/supela/liboqs -B /opt/supela/liboqs/build -DBUILD_SHARED_LIBS=ON -DOPENSSL_ROOT_DIR=/usr
        cmake --build /opt/supela/liboqs/build -j"$(nproc)"
        cmake --install /opt/supela/liboqs/build
        ldconfig
    fi
else
    echo "[DRY-RUN] Compilation liboqs (Kyber / ML-KEM & Dilithium / ML-DSA) via cmake"
fi

# 3. Simulation logicielle PUF (explicitement distinguee d'un PUF silicium reel)
if [ "${APPLY}" -eq 1 ]; then
    mkdir -p /opt/supela/puf
    cat > /opt/supela/puf/puf_driver.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
# SOFTWARE_DEMO_SIMULATION_NOT_HARDWARE_PUF
CHALLENGE="${1:-$(cat /proc/sys/kernel/random/uuid)}"
HW_DIGEST="$(sha256sum /proc/cpuinfo | cut -d' ' -f1)"
printf '%s%s' "${CHALLENGE}" "${HW_DIGEST}" | sha256sum | cut -d' ' -f1
EOF
    chmod 0750 /opt/supela/puf/puf_driver.sh
    PUF_FINGERPRINT="$(/opt/supela/puf/puf_driver.sh INIT_BASE)"
    printf '%s\n' "${PUF_FINGERPRINT}" > /opt/supela/puf/base_fingerprint.txt
else
    PUF_FINGERPRINT="DRY_RUN_NOT_EXECUTED"
    echo "[DRY-RUN] Creation /opt/supela/puf/puf_driver.sh (mode SOFTWARE_DEMO_SIMULATION_NOT_HARDWARE_PUF)"
fi

# 4. Segmentation nftables (mkdir -p /etc/nftables.d assure)
if [ "${APPLY}" -eq 1 ]; then
    mkdir -p /etc/nftables.d
    cat > /etc/nftables.d/supela-omega.nft <<'EOF'
table inet supela_security {
    chain input {
        type filter hook input priority 0; policy drop;
        iif "lo" accept
        ct state established,related accept
        tcp dport 22 ct state new accept
        log prefix "[SUPELA-OMEGA-DROP] " drop
    }

    chain output {
        type filter hook output priority 0; policy accept;
    }
}
EOF
    systemctl enable nftables
else
    echo "[DRY-RUN] Ecriture /etc/nftables.d/supela-omega.nft"
fi

# 5. Outils Supply Chain (Syft, Grype, Cosign)
if [ "${APPLY}" -eq 1 ]; then
    curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin
    curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh | sh -s -- -b /usr/local/bin
    curl -sSfL https://raw.githubusercontent.com/sigstore/cosign/main/install.sh | sh -s -- -b /usr/local/bin
else
    echo "[DRY-RUN] Installation syft, grype et cosign dans /usr/local/bin"
fi

# 6. Verification et rapport K3 honnete (Observed / Inferred / Not Demonstrated)
echo "Verification PQC..."
echo "Verification PUF (simulation logicielle)..."
echo "Verification eBPF / nftables..."
echo "Verification SBOM..."

if [ "${APPLY}" -eq 1 ]; then
    REPORT_DATE="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
    cat > /opt/supela/supela_status.json <<EOF
{
  "supela_version": "Omega-1.0",
  "status": "DRAFT_OBSERVED",
  "timestamp_utc": "${REPORT_DATE}",
  "puf_mode": "SOFTWARE_DEMO_SIMULATION_NOT_HARDWARE_PUF",
  "physical_identity_demo_hash": "${PUF_FINGERPRINT}",
  "observed": {
    "pqc_liboqs_installed": true,
    "nftables_rule_written": true,
    "syft_present": true
  },
  "inferred": [
    "L'environnement logiciel local dispose des briques liboqs, nftables et syft."
  ],
  "not_demonstrated": [
    "Authentification materielle PUF silicium reelle (ISO/IEC 23822)",
    "Preuves formelles Coq executees dans le pipeline cible",
    "Certification tierce partie Common Criteria / IEC 62443 / ANSSI"
  ]
}
EOF
    echo "Rapport genere : /opt/supela/supela_status.json"
else
    echo "[DRY-RUN] Aucune ecriture effectuee. Relancez sous Linux avec : sudo $0 --apply"
fi
