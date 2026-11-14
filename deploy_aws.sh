#!/usr/bin/env bash
# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# deploy_aws.sh – Levanta Parqués Distribuido en una instancia AWS EC2 con un solo comando.
#
# Uso (dentro de la instancia, en la carpeta del proyecto):
#     ./deploy_aws.sh            # instala Docker si falta, construye y levanta todo
#     ./deploy_aws.sh logs       # sigue los logs
#     ./deploy_aws.sh down       # detiene los servicios (conserva las estadísticas)
#
# Requisitos de la instancia:
#   * Amazon Linux 2023 o Ubuntu 22.04/24.04 (x86_64 o arm64).
#   * Security Group con entrada TCP 8000 abierta (0.0.0.0/0 o tu IP). Por ejemplo:
#       aws ec2 authorize-security-group-ingress --group-id <sg-id> \
#           --protocol tcp --port 8000 --cidr 0.0.0.0/0
#   * Salida UDP 123 permitida (NTP a time.aws.com; viene abierta por defecto).
#   El puerto TCP 65432 del servidor de juego NO se publica: solo lo usa el gateway.
set -euo pipefail
cd "$(dirname "$0")"

SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO="sudo"

case "${1:-up}" in
  logs) exec $SUDO docker compose logs -f ;;
  down) exec $SUDO docker compose down ;;
  up) ;;
  *) echo "Uso: $0 [up|logs|down]"; exit 1 ;;
esac

install_docker() {
  echo ">> Instalando Docker…"
  if command -v dnf >/dev/null 2>&1; then          # Amazon Linux 2023
    $SUDO dnf install -y docker
    ARCH="$(uname -m)"
    $SUDO mkdir -p /usr/local/lib/docker/cli-plugins
    $SUDO curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-compose \
      "https://github.com/docker/compose/releases/download/v2.29.7/docker-compose-linux-${ARCH}"
    $SUDO chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  elif command -v apt-get >/dev/null 2>&1; then    # Ubuntu / Debian
    $SUDO apt-get update -y
    $SUDO apt-get install -y docker.io docker-compose-v2 || \
      $SUDO apt-get install -y docker.io docker-compose-plugin
  else
    echo "Gestor de paquetes no soportado; instala Docker manualmente." >&2
    exit 1
  fi
  $SUDO systemctl enable --now docker
  [ -n "$SUDO" ] && $SUDO usermod -aG docker "$USER" || true
}

command -v docker >/dev/null 2>&1 || install_docker
$SUDO systemctl is-active --quiet docker || $SUDO systemctl start docker
if ! $SUDO docker compose version >/dev/null 2>&1; then
  install_docker
fi

echo ">> Construyendo y levantando servicios (tcp-server + web-gateway)…"
$SUDO docker compose up -d --build

echo ">> Esperando health check…"
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fsS http://127.0.0.1:8000/health && echo

# IP pública vía IMDSv2 (metadatos de la instancia EC2)
TOKEN="$(curl -fsS -m 2 -X PUT http://169.254.169.254/latest/api/token \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' 2>/dev/null || true)"
PUBLIC_IP="$(curl -fsS -m 2 -H "X-aws-ec2-metadata-token: ${TOKEN}" \
  http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || echo '<IP-publica>')"
echo ""
echo "============================================================"
echo "  Parqués Distribuido listo:  http://${PUBLIC_IP}:8000"
echo "  Abre una pestaña por jugador (2 a 4)."
echo "============================================================"
