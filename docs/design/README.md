# Map design

Before writing the interface, two directions for the map were drawn from the example bank (`twinlock twin bench`): 504 connections, 23 services, 198 machines.

| A. Constellation | B. Layered plan (chosen) |
|---|---|
| ![Every machine as a dot, pulled together by its connections](map-a.jpg) | ![Groups of clients on the left, services with their lock on the right, joined by bands](map-b.jpg) |

**A. Constellation.** Every machine is a dot and every connection a line, laid out by a force simulation. It looks like a network, but with 500 connections it becomes a tangle: you cannot tell which services are the problem, the layout changes every time, and lines cross labels. It is also expensive to move with 500 nodes and hard to use with a keyboard.

**B. Layered plan.** Who connects on the left, grouped by the kind of link they use (LAN, fibre, 4G, satellite, internet) and the kind of machine; what they connect to on the right, one row per service with its lock. A band joins each group to each service it uses, as wide as the number of connections. Services are ordered by what needs a new lock first. It answers the headline question at a glance ("the cash machines on satellite use a service with an open lock"), it is the same every time, it reads top to bottom with a screen reader, and it stays light with 500 services because clients are drawn as groups, not one by one.

**Chosen: B.** On a phone the list of services comes first and the plan below it, as the phase asks.

Locks are told apart by shape as well as colour: closed (post-quantum), open (classical) and with a question mark (unknown).
