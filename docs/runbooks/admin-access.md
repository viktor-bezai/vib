# Admin access

The Django admin (`/admin/`) sits behind Cloudflare Access. A visitor first signs in on Cloudflare's
page with a one-time code sent by email. Only after that does the Django login open. It is set up
like EnvolPrep's admin (EnvolPrep's `docs/runbooks/admin-access.md`), in the same Zero Trust account.

## What is set up

In the Cloudflare dashboard, Zero Trust (Free plan):

- **Application** `VIB admin` (Access controls > Applications): self-hosted, `viktorbezai.com/admin`,
  session 24 hours.
- **Policy** `Admin - Viktor only` (Access controls > Policies), shared with EnvolPrep's admin:
  Allow, Include > Emails > Viktor's personal Gmail.
- **Login method**: One-time PIN (built in).

The rest of the site and the API are not affected. Only `viktorbezai.com` serves pages (`www` and
`viktorbezai.online` redirect there).

## Why the rule cannot be skipped

Access works only for requests that pass through Cloudflare. So nginx answers only Cloudflare's
ranges and this host, and closes the connection on anyone else (the `geo` block in
`server-configs/nginx/viktorbezai.com` and `snippets/vib-origin-guard.conf`). The deploy installs the
snippets.

Cloudflare's ranges live in `snippets/vib-cloudflare-geo.conf`. When Cloudflare adds a range, run
`./scripts/update-cloudflare-ips.sh` and open a PR with the diff. EnvolPrep keeps the same list, so
update both together.

## Add or remove a person

Edit the policy's Include list (Emails). No deploy needed. The policy is shared, so the person gets
EnvolPrep's admin too. For VIB only, give `VIB admin` its own policy.

## Check it

```bash
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" https://viktorbezai.com/admin/login/
```

Expect a `302` to `...cloudflareaccess.com/cdn-cgi/access/login/...`. A `200` means the admin is open
to everyone again.

The origin guard: a request straight to the droplet must get no answer (`000`):

```bash
curl -sk -o /dev/null -w "%{http_code}\n" --max-time 5 --resolve viktorbezai.com:443:174.138.113.224 https://viktorbezai.com/admin/login/
```

## What it does not cover

The prod Django shell over SSH does not go through the admin, so this rule does not affect it.
