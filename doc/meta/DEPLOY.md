# Deploying Rethread on EC2

One EC2 instance runs everything in Docker: the app, Postgres, and nginx in front for HTTPS,
with certificates from Let's Encrypt through a certbot container.
One process on one machine is what the design needs (OVERVIEW section 7): a second replica
would split the rooms, and a restart ends any running round.

The commands assume Ubuntu 24.04. Replace `rethread.example.org` with your domain.

---

## 1. The instance (once)

- **Region:** an EU region, e.g. `eu-central-1` (Frankfurt). Record it in the deployment notes.
- **Type:** `t3.small` or `t4g.small` (2 GB). Building the frontend needs the memory; on a
  1 GB instance add a swap file first. The model runs on the HvA side, not here.
- **Disk:** 20 GB gp3.
- **Elastic IP:** attach one, so the address survives a stop and start.
- **Security group, inbound:**

  | Port | Source | For |
  |---|---|---|
  | 22 | your IP only (`x.x.x.x/32`) | SSH, and the tunnel to Bytebase |
  | 80 | anywhere | the certificate challenge, and the redirect to HTTPS |
  | 443 | anywhere | the app |

  Nothing else. The database and Bytebase are never opened in the security group: they are
  bound to the instance itself and reached through SSH.

- **Domain:** point an A record (e.g. `rethread.example.org`) at the Elastic IP.

## 2. Software (once)

```sh
ssh ubuntu@<elastic-ip>
sudo apt update && sudo apt install -y git ca-certificates curl openssl
# Docker, from Docker's own repository (includes the compose plugin). nginx and certbot run
# in containers, so they are not installed on the server itself.
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit     # log in again for the group to apply
```

## 3. The code and settings (once)

The repository is private. Give the server a read-only **deploy key**:

```sh
ssh-keygen -t ed25519 -f ~/.ssh/rethread_deploy -N ""
cat ~/.ssh/rethread_deploy.pub
# GitHub: repository → Settings → Deploy keys → Add, read-only, paste the key.
printf 'Host github.com\n  IdentityFile ~/.ssh/rethread_deploy\n' >> ~/.ssh/config
git clone git@github.com:responsibleIT/rethread.git && cd rethread
```

Settings, never in git:

```sh
deploy/init-env.sh      # creates .env from the template, generates the database password
                        # and staff token, prints the token and what is left to fill in
nano .env               # DOMAIN, CERTBOT_EMAIL, RETHREAD_PROXY_KEY
```

Every other setting has a default in the template. `deploy.sh` refuses to run while any
required value is empty, and without `COMPOSE_FILE=compose.yaml`, which keeps the development
extras (an open database port, a known staff token) off the server. `COMPOSE_PROFILES=proxy`
makes compose start nginx too.

The template turns storage and the debug console **on**, for the experimental phase. Set
`STORE_PARTICIPANTS`, `STORE_MESSAGES` and `DEBUG_CONSOLE` to `false` before real workshop
sessions; the consent screen follows the storage setting automatically.

## 4. First start

```sh
deploy/deploy.sh main
```

It builds the image on the server, starts Postgres and the app, runs the database migrations
and prints what is running. The app now answers on `127.0.0.1:8000`, on the instance only.
nginx does not start yet: it needs a certificate first.

## 5. HTTPS (once, then automatic)

With the domain's A record pointing at the instance:

```sh
deploy/first-certificate.sh
```

It starts a temporary HTTP-only nginx to answer Let's Encrypt's challenge, gets the
certificate into `certbot/`, then starts the real nginx (`deploy/nginx/templates/`, filled in
with `DOMAIN`). Open `https://YOUR.DOMAIN/console`. The config redirects HTTP to HTTPS, passes
WebSockets through and keeps idle connections open for an hour; without that, phones in the
lobby lose their connection after a minute.

Certificates last 90 days. Renew automatically; certbot only acts when one is close to expiry:

```sh
crontab -e
# twice a day:
17 3,15 * * * cd /home/ubuntu/rethread && deploy/renew-certificate.sh >> certbot/renew.log 2>&1
```

Check the model proxy's speed from here once, since it is a different network from the
laptop:

```sh
docker compose exec app python -m app.classifier.probe --runs 20
```

## 6. Backups

`deploy.sh` backs up before every deploy. Also nightly:

```sh
crontab -e
# 03:00 every night:
0 3 * * * cd /home/ubuntu/rethread && deploy/backup.sh >> backups/backup.log 2>&1
```

Dumps go to `backups/` (the last 14 are kept, readable only by you). To keep a copy off the
instance, give the instance an IAM role that can write to one S3 bucket and set
`BACKUP_S3_URI=s3://your-bucket/rethread` in `.env`. The dumps hold participants' messages
while storage is on: keep the bucket private.

Restore, if ever needed:

```sh
gunzip -c backups/rethread-YYYYMMDD-HHMMSS.sql.gz | docker compose exec -T db psql -U rethread rethread
```

## 7. Bytebase, when you need to look inside

```sh
docker compose --profile tools up -d bytebase          # on the server
ssh -L 8080:localhost:8080 ubuntu@<elastic-ip>          # on your laptop
```

Open `http://localhost:8080` on the laptop; the tunnel encrypts everything. On first use add
the instance: PostgreSQL, host `db`, port `5432`, the user, password and database from `.env`.
Stop it before a real session: `docker compose stop bytebase`.

## 8. Updating

```sh
cd ~/rethread && deploy/deploy.sh main              # or a tag
```

It refuses while a round is live, backs up, fetches the version, rebuilds and checks. **Never
deploy during a session.** For a workshop day, deploy a tag the day before and leave it:

```sh
git tag v2026.10-pilot && git push --tags           # on the laptop
deploy/deploy.sh v2026.10-pilot                     # on the server
```

To go back, deploy the previous tag. If a migration changed the database, restore the backup
taken just before.

---

## Checklist for the day

Before people arrive:

- [ ] The version you meant is running: `deploy/deploy.sh` printed it, or check the console's
      About panel (prompt and writer versions).
- [ ] The console's frozen configuration shows the thresholds, budget and storage mode you
      decided. Storage off and debug off for a real workshop.
- [ ] Bytebase is stopped.
- [ ] A backup from today exists in `backups/`.
- [ ] A test phone joins over the QR code on the venue's wifi, sends a message and sees a card.

During:

- [ ] No deploys, no restarts. A restart ends every running round.
