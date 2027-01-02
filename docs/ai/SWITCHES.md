# Switches and settings

*Last edited 2 January 2027.*

<!-- Built by tools/docs.py from the Compose files. Run: python tools/docs.py --write -->

Atlas reads these from a file named .env beside the Compose file, or from the environment. [HOST.md](HOST.md) says how to switch each one on. Changing one needs the owner's yes.

| Name | What it does | Without it |
|---|---|---|
| ATLAS_ADZUNA_ID | With the key below, lets that fetch ask Adzuna for the employers on Workday | empty in atlas/compose.yaml |
| ATLAS_ADZUNA_KEY | A key of the owner's own, never shown again. Left empty | empty in atlas/compose.yaml |
| ATLAS_BURBLE_WEATHER | "on" lets Burble ask two weather services | off in atlas/compose.yaml |
| ATLAS_CHAT | "on" lets the owner's chat reach ChatGPT | off in atlas/compose.yaml |
| ATLAS_JELLYFIN_BIND | The address Jellyfin listens at | 127.0.0.1 in home/home-assistant/compose.yaml |
| ATLAS_JOB_FETCH | "on" lets Atlas ask job boards for new postings | off in atlas/compose.yaml |
| ATLAS_LIVE_STATUS | "on" lets Atlas take real readings | off in atlas/compose.yaml<br>off in atlas/compose.installed.yaml |
| ATLAS_MEDIA_DIR | The folder with films and music | /srv/media in home/home-assistant/compose.yaml |
| ATLAS_MODEL_KEY | The key that model server asks for | empty in atlas/compose.yaml |
| ATLAS_MODEL_URL | The model on the desktop, a Tailscale address such as http://100.x.y.z:8878 | empty in atlas/compose.yaml |
| ATLAS_OTHER_TOKEN | The owner's key of a second Atlas, to try a rebuild | must be set in atlas/compose.rebuild.yaml |
| ATLAS_OWNER_TOKEN | The owner's key. Without it nothing can be changed | empty in atlas/compose.yaml<br>must be set in atlas/compose.desktop.yaml |
| ATLAS_PASSKEYS | "on" allows Face ID and Windows Hello at the private address | off in atlas/compose.yaml |
| ATLAS_PRACTICE | "off" leaves the practice screens and buttons out of the page | empty in atlas/compose.yaml<br>off in atlas/compose.installed.yaml |
| ATLAS_TS_HOST | The private Tailscale address Atlas answers at | empty in atlas/compose.yaml |
| ATLAS_TZ | The time zone of the home programs | Etc/UTC in home/home-assistant/compose.yaml |
| PIHOLE_LAN_IP | This computer's address at home | must be set in home/network/compose.yaml |
| PIHOLE_TZ | The time zone of Pi-hole | Etc/UTC in home/network/compose.yaml |
| PIHOLE_WEB_PASSWORD | The password of Pi-hole's settings | must be set in home/network/compose.yaml |
