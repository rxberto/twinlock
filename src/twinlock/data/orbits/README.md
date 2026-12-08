# Stored orbital elements

`orbcomm.tle`: the ORBCOMM constellation, two-line element sets downloaded once
from CelesTrak on 2026-12-08 at 11:31 UTC
(`https://celestrak.org/NORAD/elements/gp.php?GROUP=orbcomm&FORMAT=tle`).
CelesTrak updates these every two hours and asks not to be polled more often.

Elements age: SGP4 drifts by about a kilometre a day. Twinlock shows their
date and warns when they are more than 14 days older or newer than the day it
looks at. Replace them with `twinlock satellite --elements FILE`.
