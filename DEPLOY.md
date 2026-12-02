# Deploying to AWS

The whole site is one container plus Caddy for HTTPS. A `t3.micro` EC2 instance is
more than enough for a party invite.

## 1. A domain, pointed at the server

Caddy gets a free certificate automatically, but only for a real domain — it can't
issue one for a bare IP. Buy one anywhere (Route 53, Namecheap, ~$12/yr), then add
an **A record** pointing at your instance's public IP. Wait for it to resolve
(`nslookup yourdomain.com`) before starting the stack, or the certificate request
fails and Caddy will back off for a while.

## 2. Launch the instance

- **AMI:** Ubuntu 24.04 LTS, **type:** t3.micro
- **Security group inbound:** 22 (your IP only), 80 (anywhere), 443 (anywhere)
- Allocate an **Elastic IP** and associate it, so a reboot doesn't change the address
  your DNS record points at

## 3. Install Docker

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
```

```bash
sudo usermod -aG docker ubuntu && newgrp docker
```

## 4. Get the code and the settings

```bash
git clone https://github.com/aaronparsons108/birthday-invite.git && cd birthday-invite
```

`.env` is deliberately **not** in git — it holds your host key and contact details.
Copy it up from your laptop:

```bash
scp -i your-key.pem .env ubuntu@YOUR_ELASTIC_IP:~/birthday-invite/.env
```

Then set the two production values in it on the server:

```
SITE_DOMAIN=yourdomain.com
ADMIN_EMAIL=you@example.com
```

## 5. Start it

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

First start takes a minute while Caddy gets the certificate. Watch it:

```bash
docker compose -f docker-compose.prod.yml logs -f caddy
```

Then open `https://yourdomain.com` and send the link to people.

## 6. Backups

RSVPs live in a Docker named volume (`rsvp_data`). Copy the database to your home
directory any time:

```bash
docker compose -f docker-compose.prod.yml cp invite:/srv/data/rsvps.sqlite3 ./rsvps-backup.sqlite3
```

Pull it down to your laptop with `scp` in the other direction. Worth doing the day
before the party.

## Updating the site after a change

```bash
git pull && docker compose -f docker-compose.prod.yml up -d --build
```

If you only changed `.env` on the server, `--force-recreate` instead of `--build`.

## What's different from local

| | local (`docker-compose.yml`) | production (`docker-compose.prod.yml`) |
| --- | --- | --- |
| Code | bind-mounted from `./app` | baked into the image |
| Templates | re-read per request (`DEV=1`) | cached in memory |
| Workers | `--reload` | no reload |
| Port 8000 | published to your machine | internal only, Caddy proxies |
| RSVP storage | `./data` on your disk | `rsvp_data` named volume |
| HTTPS | none | Caddy + Let's Encrypt, auto-renewed |

## Costs

t3.micro on-demand runs about $7.50/month, plus ~$0.50 for the 8 GB disk and $12/yr
for the domain. Stop the instance after the party and you stop paying for compute —
but release the Elastic IP too, since AWS charges for one that isn't attached to a
running instance.
