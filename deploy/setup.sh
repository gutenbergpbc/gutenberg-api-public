#!/bin/bash
# EC2 bootstrap script for Gutenberg API
# Run on a fresh Ubuntu 22.04 instance

set -euo pipefail

echo "=== Installing system dependencies ==="
sudo apt update
sudo apt install -y python3.11 python3.11-venv nginx certbot python3-certbot-nginx git

echo "=== Cloning repo ==="
if [ ! -d ~/gutenberg-api ]; then
    git clone git@github.com:gutenbergpbc/gutenberg-api.git ~/gutenberg-api
fi
cd ~/gutenberg-api

echo "=== Setting up Python environment ==="
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .

echo "=== Installing systemd service ==="
sudo cp deploy/gutenberg-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable gutenberg-api

echo "=== Installing nginx config ==="
sudo cp deploy/nginx.conf /etc/nginx/sites-available/gutenberg-api
sudo ln -sf /etc/nginx/sites-available/gutenberg-api /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Create .env file:  cp .env.example .env && nano .env"
echo "  2. Start the service: sudo systemctl start gutenberg-api"
echo "  3. Set up SSL:        sudo certbot --nginx -d api.gutenberg.ai"
echo "  4. Bootstrap admin:   source .venv/bin/activate && python -m gutenberg.admin create-customer --email you@example.com"
