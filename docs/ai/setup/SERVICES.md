# Show your real apps in Atlas

*Last edited 31 December 2026.*

`linux/service_reporter.py` asks each app's web address once a minute whether it answers and tells Atlas's Services list. Atlas itself never calls an app.

**Linux only for now,** and never tried against a real app. Its schedule needs systemd, after step 13 of [SETUP.md](SETUP.md). On the Windows desktop nothing schedules it.

| State | What it means |
|---|---|
| Running | The page answered, or asked for a sign-in |
| Unhealthy | It answered with an error, broke off, or gave no answer in five seconds |
| Stopped | The machine is there, but nothing answers at that address |
| Unknown | The machine or its name could not be reached. The fault may be the network |

Anything but a good answer is asked for again ten seconds later. An answer shows that the page is up, not that everything behind it works. Memory and storage stay unknown.

## Set it up

1. In Atlas open **Services** and use **Add or change a service** for each app. Note its ID.
2. From the `atlas` folder, make the reporter its own sign-in, which can only report:

        set -a; . ./.env; set +a
        sudo install -d -m 700 /etc/atlas-services
        curl -sSf -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' -d '{"name":"host-services-1","request_id":"issue-host-services-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-services/token'
        unset ATLAS_OWNER_TOKEN

3. List the addresses, with the IDs from step 1. An address with a sign-in in it is refused:

        sudo install -m 600 /dev/null /etc/atlas-services/services.json
        sudo nano /etc/atlas-services/services.json

   For example:

        {"finance": "http://127.0.0.1:8001/", "job-search": "http://127.0.0.1:8002/"}

4. See what each app answers. This sends nothing:

        for f in reporter dns_reporter service_reporter; do sudo install -D -m 644 linux/$f.py /usr/local/lib/atlas/$f.py; done
        sudo python3 /usr/local/lib/atlas/service_reporter.py --print

5. Allow real readings, unless you did so in step 13 of SETUP.md: add `ATLAS_LIVE_STATUS=on` to `.env` and run `sudo docker compose up -d --wait`. Without it Atlas refuses them.
6. Schedule it:

        sudo python3 /usr/local/lib/atlas/service_reporter.py --live --units /etc/systemd/system
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-services.timer

   `systemctl status atlas-services.service` says **inactive (dead)** between runs, which is normal. Look for `status=0/SUCCESS`.

## Count how often you use an app

Optional, for one app at a time. It changes the app itself, so try it on a copy first. **Only for an app that runs as one process.** With several, such as uvicorn or gunicorn with more than one worker, Atlas would add up wrong totals.

1. Copy `linux/usage.py` next to the main file of a Python web app. For Django that is `manage.py`.
2. Add two lines. For FastAPI or Starlette, right after the line that makes the app, such as `app = FastAPI()`:

        from usage import Asgi
        app.add_middleware(Asgi)

   For Flask, right after `app = Flask(__name__)`:

        from usage import Wsgi
        app.wsgi_app = Wsgi(app.wsgi_app)

   For Django, at the end of `wsgi.py`:

        from usage import Wsgi
        application = Wsgi(application)

3. Restart the app. `service_reporter.py --print` now shows "Opens so far" for it.

An app in another language can add two headers, `Atlas-Opens` and `Atlas-Errors`, to its answer when the request's User-Agent is `atlas-service-reporter`. Each is a whole number that only grows until the app restarts.

An open is one page loaded in a browser, also a refresh. An app that changes screens without loading a page counts once. The first reading only sets the starting point. Uses in the last minute before the app stops can be lost, so an app that starts only when needed counts too low. Nothing about who opened it or which page is kept.

## If something is wrong

`sudo journalctl -u atlas-services -n 20` shows why a reading was refused. The others still go through.

| It says | Meaning |
|---|---|
| 401 | The token is wrong |
| 403 | Live readings are off, or another reporter owns the service |
| 404 | The ID is not in Atlas's list |
| 409 | The service is retired or is a sample |
| Its certificate is not trusted | The app made its own certificate. Use its http address if it has one |

A change to `services.json` counts from the next minute.

**To stop it:** `sudo systemctl disable --now atlas-services.timer`. After five minutes Atlas shows the services as unknown and says once that they went silent. Retire a service in Atlas to end that.

Before you rely on a service, ask what becomes unavailable when the desktop sleeps and how to restore it on another machine. [HOME](../../human/HOME.md) has the order of work.
