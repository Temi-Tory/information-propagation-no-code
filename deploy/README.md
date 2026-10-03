# Hosting the workbench

How the public instance at <https://information-propagation-framework.dev> is set up. It's one
Ubuntu 24.04 VM: Caddy serves the built UI and forwards `/api/*` to the Julia server on
loopback.

```
browser ──https──► Caddy ─┬─ /        → frontend/dist/apps/info-prop-ui/browser
                          └─ /api/*   → 127.0.0.1:8080  (julia start_server.jl, INFOPROP_PUBLIC=1)
```

`INFOPROP_PUBLIC=1` switches the server into public mode:
- every request path must stay inside `server/temp_uploads/`
- error responses carry no stack traces or server paths
- sessions marked `protected` can't be changed or deleted

Locally (variable unset) nothing changes. The UI picks `/api` automatically whenever it isn't
served from `localhost`.

## Files

| File | Purpose |
|---|---|
| `setup.sh` | Installs Caddy, Node 22 and Julia 1.12 (juliaup, user `infoprop`), builds the UI, instantiates the server environment, opens ports 22/80/443 and enables the services. Re-runnable. |
| `Caddyfile` | HTTPS for the domain, `www` redirect, a plain-http fallback on the raw IP, 20 MB upload cap, 15 min proxy timeout. |
| `infoprop.service` | Runs the Julia server with `Restart=always` and `MemoryMax=6G`, so an intractable upload only restarts the server and doesn't take down the VM. |
| `infoprop-cleanup.{service,timer}` + `cleanup.py` | Run hourly; delete visitor uploads older than 24 h, but never protected examples. |
| `build_preload.py` | Stages the example networks from a `thesis-data` checkout. Only inputs are copied, and RTS-24 and the flow A/B benchmark are put into uploadable form. Writes `manifest.json` with groups and descriptions. |
| `preload.py` | Uploads the staged networks, marks them as protected, grouped examples and runs every analysis each one supports (warm-up and tractability check), writing a timing CSV. |

## From scratch

1. Create the VM (Ubuntu 24.04, 8 GB RAM) with your SSH key. Point A/AAAA records for the domain
   and `www` at it, with the proxy **off** ("DNS only"), because Cloudflare's proxy cuts requests
   at 100 s.
2. Copy this repo to `/opt/infoprop/app` and run `bash /opt/infoprop/app/deploy/setup.sh` as
   root.
3. Stage and preload the examples:
   ```bash
   python3 deploy/build_preload.py <thesis-data checkout> /opt/infoprop/preload   # can run anywhere, then copy
   sudo -u infoprop python3 /opt/infoprop/app/deploy/preload.py --api http://127.0.0.1:8080 \
       --staging /opt/infoprop/preload --uploads-dir /opt/infoprop/app/server/temp_uploads \
       --csv /opt/infoprop/preload_timings.csv
   ```
   Drop any network whose analyses fail or are too slow: delete its folder under
   `temp_uploads/`.
4. After every server restart, warm up the JIT. This re-runs the analyses on the existing examples
   without uploading anything:
   ```bash
   sudo -u infoprop python3 /opt/infoprop/app/deploy/preload.py --api http://127.0.0.1:8080 \
       --staging /opt/infoprop/preload --no-upload --csv /tmp/warm.csv
   ```

## Day to day

- Logs: `journalctl -u infoprop -f`, `journalctl -u caddy -f`
- Restart: `systemctl restart infoprop` (about 1–2 min to come up, then warm up as above)
- Back up the examples: `tar -czf examples.tgz -C /opt/infoprop/app/server temp_uploads`
- The package version is locked by `server/Manifest.toml` on the VM. It's created on the first
  `Pkg.instantiate()` and is gitignored, so it only changes if someone runs `Pkg.update()` there.
