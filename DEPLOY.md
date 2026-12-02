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

And give `HOST_KEY` a real value. The app logs a warning while it's still `change-me`.
This prints a good one:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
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

The quick version: open the guest list and hit **Download CSV**.

For the whole database: RSVPs live in a Docker named volume (`rsvp_data`), and SQLite
runs in WAL mode, so take a proper snapshot rather than copying the file mid-write:

```bash
docker compose -f docker-compose.prod.yml exec invite python -c "import sqlite3; sqlite3.connect('/srv/data/rsvps.sqlite3').backup(sqlite3.connect('/srv/data/backup.sqlite3'))"
```

```bash
docker compose -f docker-compose.prod.yml cp invite:/srv/data/backup.sqlite3 ./rsvps-backup.sqlite3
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
| Static files | never cached (`DEV=1`) | cached a year; URLs change when files do |
| Session cookie | plain | `Secure` (HTTPS only) |

## Costs

Roughly $12 a month while it's up, plus the domain:

| | |
| --- | --- |
| t3.micro instance | ~$7.50/month |
| 8 GB disk | ~$0.65/month |
| Public IPv4 address (Elastic IP) | ~$3.60/month, attached or not |
| Route 53 hosted zone | $0.50/month |
| Domain | ~$12-15/year, paid up front |

## Tearing it down after the party

Stopping the instance isn't enough: the disk, the IP and the DNS zone keep billing.
Back up the guest list first, then:

1. **EC2 → Instances:** select it, *Instance state → Terminate*. The root disk is
   deleted with it by default; check *EC2 → Volumes* is empty afterwards.
2. **EC2 → Elastic IPs:** select the address, *Actions → Release Elastic IP address*.
3. **Route 53 → Hosted zones:** delete every record except `NS` and `SOA`, then
   *Delete zone*.
4. **Route 53 → Registered domains:** turn **Auto-renew** off. The year you already
   paid isn't refunded; the domain just lapses when it expires.
5. **Billing → Bills** the next month should show $0.00.
