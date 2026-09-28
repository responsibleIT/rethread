# Preparing the server

A copy-paste runbook for a fresh **Amazon Linux 2023** EC2 instance, from first login to the
app running. Run each block on the instance, as `ec2-user`, in order. For the reasoning behind
each choice (instance type, security group, backups, updates, the checklist for the day) see
[DEPLOY.md](DEPLOY.md).

Before you start, the instance needs:

- an **Elastic IP** attached;
- a **security group** allowing port **22** from your IP only, and ports **80** and **443**
  from anywhere. Nothing else;
- at least **4 GB of memory** (`t3.medium`), for building the image.

---

## 1. Software

git, Docker, cron, and the Docker Compose and buildx plugins.

```bash
sudo dnf update -y
sudo dnf install -y git docker cronie
sudo systemctl enable --now docker crond
sudo usermod -aG docker ec2-user

ARCH=$(uname -m); BX_ARCH=$([ "$ARCH" = "x86_64" ] && echo amd64 || echo arm64)
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -sSL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$ARCH" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
BX=$(curl -s https://api.github.com/repos/docker/buildx/releases/latest | grep -m1 tag_name | cut -d'"' -f4)
sudo curl -sSL "https://github.com/docker/buildx/releases/download/$BX/buildx-$BX.linux-$BX_ARCH" \
  -o /usr/local/lib/docker/cli-plugins/docker-buildx
sudo chmod +x /usr/local/lib/docker/cli-plugins/*
exit
```

Log in again (the `docker` group only applies to a new login), then check. You should see
three version lines:

```bash
docker version --format 'docker {{.Server.Version}}'; docker compose version; docker buildx version
```

## 2. The code

A read-only deploy key, so the server can read the private repository and nothing more.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/rethread_deploy -N ""
cat ~/.ssh/rethread_deploy.pub
```

On GitHub: **responsibleIT/rethread → Settings → Deploy keys → Add deploy key**. Paste the
line, and leave **Allow write access unticked**. Then:

```bash
printf 'Host github.com\n  IdentityFile ~/.ssh/rethread_deploy\n' >> ~/.ssh/config
git clone git@github.com:responsibleIT/rethread.git
cd ~/rethread
```

Answer `yes` when asked whether to trust GitHub's host key.

## 3. Settings

```bash
deploy/init-env.sh
```

It creates `.env`, readable by you only, with a generated database password and staff token.
**Keep the staff token it prints**: it is how you sign in to the console. Then:

```bash
nano .env
```

Fill in `RETHREAD_PROXY_KEY` (the HvA proxy key). Then choose one of the two:

- **Testing by IP address, no domain yet:** uncomment `NGINX_TEMPLATES=http-only` (remove the
  `# `). `DOMAIN` and `CERTBOT_EMAIL` can stay empty.
- **With a domain and HTTPS:** fill in `DOMAIN` and `CERTBOT_EMAIL`, and leave
  `NGINX_TEMPLATES` commented out.

Everything else has a default. Check the experimental-phase block at the end: storage of
messages and the debug console are **on** in the template. Turn all three off for real
workshop sessions.

## 4. First start

```bash
deploy/deploy.sh main
```

The first build takes a few minutes. The script refuses to run if a required setting is still
empty, and says which. At the end it prints the running prompt version, the storage mode and
whether the debug console is on.

**Testing by IP:** open `http://<elastic-ip>/console` and sign in with the staff token.

> Plain HTTP is not encrypted: the staff token and every message cross the internet in the
> clear. Use it for testing only, never with real participants.

**With a domain:** continue with step 5.

## 5. HTTPS (once there is a domain)

Point the domain's **A record** at the Elastic IP and wait until it resolves (`dig +short
YOUR.DOMAIN` shows the IP). In `.env`, comment out `NGINX_TEMPLATES` if it was on, and fill in
`DOMAIN` and `CERTBOT_EMAIL`. Then:

```bash
deploy/deploy.sh main
deploy/first-certificate.sh
```

Open `https://YOUR.DOMAIN/console`. HTTP now redirects to HTTPS.

## 6. Scheduled jobs

```bash
crontab -e
```

Add the backup line in every case, and the renewal line once HTTPS is set up:

```
0 3 * * * cd /home/ec2-user/rethread && deploy/backup.sh >> backups/backup.log 2>&1
17 3,15 * * * cd /home/ec2-user/rethread && deploy/renew-certificate.sh >> certbot/renew.log 2>&1
```

The backup keeps the last 14 dumps in `backups/`, readable by you only. They contain
participants' messages while storage is on.

## 7. Check the model from the server

The HvA proxy is on a different network from the laptop, so measure it once from here:

```bash
docker compose exec app python -m app.classifier.probe --runs 20
```

Read the slowest line. It should stay well under the `LATENCY_BUDGET_S` in `.env`.

---

## Afterwards

| To | Run |
|---|---|
| Deploy a new version | `cd ~/rethread && deploy/deploy.sh main` (refuses while a round is live) |
| Deploy an exact version | `deploy/deploy.sh v2026.10-pilot` (a git tag) |
| Back up now | `deploy/backup.sh` |
| See the app's logs | `docker compose logs -f app` |
| Look inside the database | [DEPLOY.md](DEPLOY.md), section 7 (Bytebase through an SSH tunnel) |

## If you used the older Amazon Linux 2 recipe

That recipe was right for Amazon Linux 2 and a project using `docker-compose`. Here it differs
in three places:

- `amazon-linux-extras` does not exist on 2023; Docker is a normal package (`dnf install
  docker`).
- This project's scripts call `docker compose` (the plugin), not `docker-compose` (the
  standalone binary), so Compose is installed into `/usr/local/lib/docker/cli-plugins/`.
- Compose needs the **buildx** plugin to build images; without it the first deploy stops at
  the build step.

Also new: `cronie`, because Amazon Linux 2023 has no cron by default.
