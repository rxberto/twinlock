# Satellites, hour by hour

`twinlock satellite` and the interface's "Satellites" page answer one question: **on a satellite link, at what times of day does a connection still get through after the change?**

They work for every network of the alias file that says where it is and which satellites it uses:

```toml
[[network]]
cidr = "203.0.113.80/28"
name = "remote cash machines on narrowband satellite"
profile = "iot_satellite"
kind = "atm"
latitude = 40.4168
longitude = -3.7038
timezone = "Europe/Madrid"
orbits = "orbcomm"   # a stored low-orbit constellation
timeout_s = 60       # how long these machines wait (optional; else by kind)

[[network]]
cidr = "203.0.113.64/28"
profile = "satellite"
latitude = 40.4168
longitude = -3.7038
geo_longitude = -30.0  # a geostationary satellite at 30 degrees west
```

Everything runs offline, from stored data. Nothing is downloaded.

## Geostationary

The distance from the site, on the WGS84 ellipsoid, to a satellite fixed over the equator 42,164.17 km from the centre of the Earth. The round trip through the satellite and down to a gateway as far away, and back, is four times that distance at the speed of light. From Madrid to 30° W this gives 38,088 km, 36° above the horizon and 508 ms. A test checks this against a hand calculation written out step by step in `tests/unit/test_orbits.py`. It is a physical minimum: measured medians (R11) are about 680 ms.

## Low orbit

- **Where the satellites are.** Public orbital elements (two-line element sets from CelesTrak), propagated with SGP4. This uses the `sgp4` package, Vallado's reference implementation. A test runs the official verification vectors (`SGP4-VER.TLE`, `tcppver.out`) to within a metre.
- **When one is in view.** More than 10° above the horizon, checked every 20 seconds.
- **Round trip.** Distance to the satellite in view, up and down twice, plus 500 ms of processing in the network (assumed).
- **Speed and losses.** From the constellation's link profile. ORBCOMM has 2,400 bit/s up and 4,800 bit/s down (R17).
- **When a connection gets through.** Every 20 seconds of the day, the handshake time is modelled today and after the change. A connection started then gets through if it finishes before the machine gives up (less the model's 15% margin) and before the satellite sets.
- **Results per local hour:**
  - *works*: after the change, almost every moment that works today still does (90% or more);
  - *partial*: fewer than that;
  - *breaks*: never, though it does today, or already never today;
  - *no satellite*: no satellite in view during the hour.

### Remedies

On top of the change, cheapest first. The order is an assumption:

1. a short certificate chain (a server setting);
2. session resumption (TLS 1.3 tickets: no certificates or signatures again; RFC 8446);
3. certificate compression (RFC 8879). It shrinks names and extensions but not post-quantum keys or signatures, which look random;
4. keeping the connection open (a change to the application).

The recommended remedy is the cheapest one that works in every hour with a satellite. Without one, it is the one that helps in the most hours.

### Stored elements and their age

Twinlock ships ORBCOMM's elements, downloaded once from CelesTrak on 8 December 2026. CelesTrak updates them every two hours and asks not to be polled more often. SGP4 drifts by about a kilometre a day, so the date is always shown. More than 14 days away from the day you look at, the interface and the command warn that they are old. Use your own with `--elements FILE`.

## What the example shows, and what it does not

With ORBCOMM over Madrid, what changes from hour to hour is mostly **whether a satellite is in view**. Passes last up to about 11 minutes, so a handshake of half a minute nearly always fits. A change too large for the machine's wait breaks every hour with a satellite. Then the page recommends the cheapest fix that brings it back (in the example, session resumption).

It does not model:

- weather or signal fading at low elevation;
- the store-and-forward messaging that narrowband constellations often use instead of TCP;
- handover from one satellite to the next in the middle of a connection.
