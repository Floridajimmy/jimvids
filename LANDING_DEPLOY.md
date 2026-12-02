# jimvids.com — Landing Page Deployment Guide

The `landing/` folder is a **100% self-contained static site** (one `index.html` + `assets/` with your logo, mascot, hero artwork, and real demo videos). It needs **zero build steps** and deploys to **Vercel** or **Cloudflare Pages** in under two minutes, with your domain `jimvids.com` pointing at it.

---

## What you need before starting

| Item | Status |
|---|---|
| Landing folder ready | `jimvids/landing/` (19 MB, fully tested) |
| Domain registered | `jimvids.com` (currently parked, ready to repoint) |
| Vercel account | logged in at vercel.com |
| Domain registrar access | GoDaddy / Namecheap / Google Domains / Cloudflare — wherever you bought `jimvids.com` |

---

## Path 1 — Deploy via the Vercel Dashboard (recommended, no CLI needed)

**Step 1 — Create the project**
1. Open [vercel.com](https://vercel.com) and click **Add New… → Project**
2. If the JimVids repo is pushed to GitHub, choose **Import Git Repository** and select the repo
3. If not, click **Deploy a third-party Git repository** or use the CLI path below
4. Configure the project:
   - **Project Name:** `jimvids`
   - **Framework Preset:** **Other** (important — do not pick a framework)
   - **Root Directory:** click Edit and choose **`landing`** (if you imported the full repo)
   - **Build & Output Settings:** leave everything empty / off
5. Click **Deploy**. In ~15 seconds you get a live `jimvids-xxx.vercel.app` URL — open it to verify the page loads with the mascot, demo videos, and all images.

**Step 2 — Attach your domain `jimvids.com`**
1. Go to project **Settings → Domains**
2. Type `jimvids.com` and click **Add**
3. Choose the redirect option: **Redirect `www.jimvids.com` to `jimvids.com`** (best practice)
4. Vercel now shows you the exact DNS records it needs. It will look like this:

| Type | Name | Value | TTL |
|---|---|---|---|
| **A** | `@` (or leave blank) | `76.76.21.21` | Auto / 60 |
| **CNAME** | `www` | `cname.vercel-dns.com` | Auto |

*(Vercel may also ask for a one-time TXT verification record such as `_vercel.jimvids.com` — copy whatever is shown.)*

**Step 3 — Add those records at your registrar**
1. Log into the registrar where you bought `jimvids.com` (GoDaddy, Namecheap, Google Domains, etc.)
2. Find **DNS Management / DNS Settings / Manage DNS**
3. **Delete** any existing A record for `@` (the current parking IP is `15.197.148.33`)
4. **Add** the A record and CNAME record from the table above
5. Save. DNS propagation usually takes **5–60 minutes** (rarely up to 24 hours).

**Step 4 — Verify it's live**
Check from a terminal anytime:
```bash
dig +short jimvids.com          # should show 76.76.21.21
curl -sI https://jimvids.com    # should return HTTP 200
```
Then open https://jimvids.com in your browser.

---

## Path 2 — Deploy with the Vercel CLI (fastest if you like the terminal)

**1. Install the CLI:**
```bash
npm i -g vercel
```

**2. Log in and deploy the landing folder in one shot:**
```bash
cd jimvids/landing
vercel login          # opens browser to authenticate
vercel --prod
```
During the prompt:
- *Set up and deploy?* → **y**
- *Which scope?* → choose your team **JimFluencer**
- *Link to existing project?* → **n**
- *What's your project's name?* → **jimvids**
- *In which directory is your code located?* → **.**
- *Want to modify settings?* → **n**

**3. Attach the domain via CLI:**
```bash
vercel domains add jimvids.com
vercel domains add www.jimvids.com
```
Then follow **Step 3 (DNS)** above.

> **Token note:** If you prefer automated deployments, create a fresh deploy token in your Vercel dashboard at **Account Settings → Tokens**, then use `vercel --token YOUR_TOKEN --prod`. (The token stored from earlier sessions has expired.)

---

## Path 3 — Deploy with Cloudflare Pages (free forever, simplest DNS)

If your domain already uses Cloudflare DNS (or you want to switch it):

1. [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages → Create application → Pages**
2. Click **Upload assets** and drag the entire `jimvids/landing/` folder in
3. Click **Deploy site** — you get a live `xxx.pages.dev` URL instantly
4. Go to project **Custom domains** → **Set up a custom domain** → `jimvids.com`
5. Cloudflare handles DNS, SSL, and DDoS protection automatically

---

## Connecting the "Launch Studio" buttons to your private app

Once your private JimVids instance is reachable (see the Cloudflare Tunnel section below):

1. Open `jimvids/landing/index.html`
2. Find every `href="/"` on the CTA buttons (there are three: top nav, hero, and footer)
3. Change them to `href="https://app.jimvids.com"` (or whatever subdomain you pick)
4. Re-deploy the landing page (`vercel --prod` inside `landing/` — takes 10 seconds)

The Sign-In button on the landing page can also point to `https://app.jimvids.com` so the whole flow is wired.

---

## Remote access — `app.jimvids.com` routing to your RTX 3090

Your rendering GPU stays at home; your dashboard is reachable from anywhere:

**1. Install `cloudflared` on the machine running JimVids:**
```powershell
# Windows
winget install Cloudflare.cloudflared
# Linux
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared jammy main" | sudo tee /etc/apt/sources.list.d/cloudflared.list
sudo apt update && sudo apt install cloudflared
```

**2. Log in and create the tunnel:**
```bash
cloudflared tunnel login
cloudflared tunnel create jimvids
```

**3. Configure `config.yml`:**
```yaml
tunnel: <tunnel-id-from-step-2>
credentials-file: /path/to/<tunnel-id>.json
ingress:
  - hostname: app.jimvids.com
    service: http://localhost:8000
  - service: http_status:404
```

**4. Route DNS:**
```bash
cloudflared tunnel route dns jimvids app.jimvids.com
```

**5. Run it:**
```bash
cloudflared tunnel run jimvids
```
*(On Windows: run `cloudflared service install` once so it starts on boot.)*

Keep `auth_required: true` (the default) in JimVids so everything but read-only pages requires sign-in. For an extra layer of security, wrap `app.jimvids.com` with **Cloudflare Access** (one-time pin to your email) — that's free for up to 50 users and takes two clicks.

---

## Preview locally before deploying

The landing page is already served live by your running JimVids app at:

- **http://127.0.0.1:8000/landing/**

---

## File checklist

| File | Purpose |
|---|---|
| `landing/index.html` | The landing page (self-contained, Tailwind CDN) |
| `landing/assets/logo_jimmy.png` | App logo badge |
| `landing/assets/mascot_athletic.png` | Cartoon mascot |
| `landing/assets/hero_illustration.png` | Studio artwork |
| `landing/assets/thumbnail.png` | YouTube-style thumbnail |
| `landing/assets/long.mp4` | Real demo long video |
| `landing/assets/short_01.mp4` | Real demo Short |
| `landing/assets/favicon.png` | Tab icon |
