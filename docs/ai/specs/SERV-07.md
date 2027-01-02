# Light sleep for the server's processor

*Last edited 2 January 2027.*

*State: off. Waits for the owner's yes.*

## SERV-07 v1

2 January 2027. Large: a new service as root. A deeply sleeping processor wakes too late to empty the network card. In slow tests 2 to 4% of incoming data was lost, and one large job board timed out. Light sleep lost nothing, for about 2 watts more.

**Affected files.** linux/atlas-light-sleep.service, its test and SERVER.md.

**Exclusions.** Nothing installs or starts it by itself. Atlas is unchanged.

1. LIGHT-1. It asks the kernel to wake within 2 microseconds and holds that while it runs.
2. LIGHT-2. Stopped or disabled, the request is gone at once. Enabled, it is back after a restart of the server and after its program ends in any other way.
3. LIGHT-3. Of the hardware devices it reaches that one only.

**Rollback target.** Disable the service.
