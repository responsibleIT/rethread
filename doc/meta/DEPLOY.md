# Deploying Rethread on EC2

One EC2 instance runs everything: the app and Postgres in Docker, nginx in front for HTTPS.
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
sudo apt update && sudo apt install -y git nginx certbot python3-certbot-nginx ca-certificates curl
# Docker, from Docker's own repository (includes the compose plugin):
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
cp deploy/env.production.example .env && chmod 600 .env
nano .env        # POSTGRES_PASSWORD, STAFF_TOKEN (openssl rand -hex 24), RETHREAD_PROXY_KEY
```

`.env` must keep `COMPOSE_FILE=compose.yaml`: that is what keeps the development extras (an
open database port, a known staff token) off the server. `deploy.sh` refuses to run without it.

The template turns storage and the debug console **on**, for the experimental phase. Set
`STORE_PARTICIPANTS`, `STORE_MESSAGES` and `DEBUG_CONSOLE` to `false` before real workshop
sessions; the consent screen follows the storage setting automatically.

## 4. First start

```sh
deploy/deploy.sh main
```

It builds the image on the server, starts Postgres and the app, runs the database migrations
and prints what is running. The app now answers on `127.0.0.1:8000`, on the instance only.

## 5. nginx and HTTPS (once)

```sh
sudo cp deploy/nginx-rethread.conf /etc/nginx/sites-available/rethread
sudo sed -i 's/rethread.example.org/YOUR.DOMAIN/g' /etc/nginx/sites-available/rethread
sudo ln -s /etc/nginx/sites-available/rethread /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d YOUR.DOMAIN      # adds the certificate; renewal is automatic
```

Then open `https://YOUR.DOMAIN/console`. The config passes WebSockets through and keeps idle
connections open for an hour; without that, phones in the lobby lose their connection after a
minute.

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
