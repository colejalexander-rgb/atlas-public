# Show your real apps in Atlas

*Last edited 30 December 2026.*

Atlas's Services list can follow your real apps. `linux/service_reporter.py` asks each app's web address once a minute whether it answers and tells Atlas. Atlas itself never calls an app.

**What was checked.** On 29 December 2026 it was run in the cloud against pretend apps and a real Atlas with an empty database. Later that day it ran on its timer on a simulated Linux computer, where it showed one app running and one stopped. It has never run at home or against one of your apps.

**Linux only for now.** The commands below schedule it with systemd, after step 13 of [SETUP.md](SETUP.md). On the Windows desktop nothing schedules it yet, so the Services list there shows only what you add by hand and the samples. The program itself is plain Python, and running it from the Windows Task Scheduler is untested.

## What it can tell

- **Running:** the app's page answered, or asked for a sign-in.
- **Unhealthy:** it answered with an error, broke off, or gave no answer in five seconds.
- **Stopped:** the machine is there, but nothing answers at that address.
- **Unknown:** the machine or its name could not be reached. The fault may be the network.

Anything but a good answer is asked for again ten seconds later before it counts. An answer shows that the page is up, not that everything behind it works. Memory and storage stay unknown, because it does not measure them. Opens and errors stay unknown until the app counts them, as described below.

## Set it up

1. In Atlas, open **Services** and use **Add or change a service** for each app. Note the ID you give it.
2. From the `atlas` folder, make the reporter its own Atlas identity, which can only report:

        set -a; . ./.env; set +a
        sudo install -d -m 700 /etc/atlas-services
        curl -sSf -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' -d '{"name":"host-services-1","request_id":"issue-host-services-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-services/token'
        unset ATLAS_OWNER_TOKEN

3. List the addresses. Use the IDs from step 1. An address with a sign-in in it is refused:

        sudo install -m 600 /dev/null /etc/atlas-services/services.json
        sudo nano /etc/atlas-services/services.json

   For example:

        {"finance": "http://127.0.0.1:8001/", "job-search": "http://127.0.0.1:8002/"}

4. See what each app answers. This sends nothing:

        for f in reporter dns_reporter service_reporter; do sudo install -D -m 644 linux/$f.py /usr/local/lib/atlas/$f.py; done
        sudo python3 /usr/local/lib/atlas/service_reporter.py --print

5. Allow real readings, unless you did so in step 13 of SETUP.md: add `ATLAS_LIVE_STATUS=on` to `.env` and run `sudo docker compose up -d --wait`, which restarts Atlas with it. Atlas refuses readings marked as samples for services you added yourself, so `--live` is needed here.
6. Schedule it:

        sudo python3 /usr/local/lib/atlas/service_reporter.py --live --units /etc/systemd/system
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-services.timer

   `systemctl status atlas-services.service` then says **inactive (dead)** between runs. That is normal. Look for `status=0/SUCCESS`.

## Count how often you use an app

This is optional, for one app at a time. It needs a change to the app itself, so try it on a copy first.

For a Python web app that runs as **one process**:

1. Copy `linux/usage.py` into the app's folder, next to its main file. For Django, put it next to `manage.py`.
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

An app in another language can do the same by adding two headers, `Atlas-Opens` and `Atlas-Errors`, to its answer when the request's User-Agent is `atlas-service-reporter`. Each is a whole number that only grows until the app restarts.

An open is one page opened in a browser, and a refresh is another. An app that changes screens without loading a new page counts once. A frame inside a page can count as well when the app is on plain http. Counting starts at zero when the app starts, and Atlas adds the parts up. Atlas's first reading of an app only sets the starting point. Uses in the last minute before the app stops can be lost, and so can some if it restarts and is opened again within a minute. An app that only starts when you need it will therefore count too low. Nothing about who opened it or which page is kept.

Do not use it for an app that runs as several processes, such as uvicorn or gunicorn with more than one worker. Each process would have its own total, and Atlas would add them up wrongly.

## If something is wrong

- `sudo journalctl -u atlas-services -n 20` shows the reason for each reading that was refused. The others still go through.
- **404** means the ID is not in Atlas's list. **409** means the service is retired or is a sample. **403** means live readings are off, or another reporter owns the service. **401** means the token is wrong.
- **Its certificate is not trusted** means an https address with a certificate the app made itself. Use the app's http address if it has one. Otherwise it stays unhealthy.
- After you change `services.json`, the next minute uses it.
- **To stop it:** `sudo systemctl disable --now atlas-services.timer`. After five minutes Atlas shows the services as unknown and says once that they went silent. Retire a service in Atlas to end that.

**Prioritize what needs to stay available.** For each service ask what becomes unavailable when the desktop sleeps, how to reach it from the phone and how to restore it on another machine. Check the local fallback before adding an always-on dependency. Use [HOME](../HOME.md) for the actual sequence.
