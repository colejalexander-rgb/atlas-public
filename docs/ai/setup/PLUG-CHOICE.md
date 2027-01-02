# Smart plug for the gaming desktop (roadmap B3)

*Last edited 2 January 2027.*

Checked on the makers' own pages on 28 December 2026. Nothing was bought or tested. Recheck prices and pages before buying.

| | Tapo P110M (US) | Shelly Plug US Gen4 |
|---|---|---|
| Maximum load | 15 A general and resistive; 8 A incandescent; 1/6 HP motor. No watt figure | 15 A, 1800 W resistive only |
| Energy monitoring | Yes | Yes |
| Matter | Yes | Not checked on the maker's page |
| Local control | Not stated on the datasheet | Page lists MQTT, UDP, webhooks and scripting |
| State after a power cut | Not checked | Not stated on the page |
| Physical button | Yes | Not checked |

Sources:
- https://static.tp-link.com/upload/product-overview/2026/202603/20260324/Tapo%20P110M(US)1.0_Datasheet.pdf
- https://us.shelly.com/blogs/documentation/shelly-plug-us-gen4

Still open before choosing, and it needs the desktop: the power supply's rating and startup current (a computer supply is not a purely resistive load, so neither maximum alone settles it), and whether the plug's state after an outage can be set. Whichever is bought, B3 asks you to prove the integration before relying on it in Atlas. Atlas's power actions are simulated and talk to no plug today.
