# Security policy

## Reporting a vulnerability

Please do **not** open a public issue. Report it privately through GitHub:

1. Go to the [Security tab](https://github.com/rxberto/twinlock/security) of this repository.
2. Click **Report a vulnerability** and describe the problem, how to reproduce it and what an attacker could do.

You will get an answer within 7 days. Once a fix is ready we publish a security advisory and credit you, unless you prefer otherwise.

## Supported versions

Twinlock is in early development. Only the latest release receives fixes.

## What counts as a security problem here

Besides the usual (code execution, path traversal, dependency issues), these are treated as vulnerabilities because of what Twinlock does:

- A connection reported as `pq` (post-quantum) when the server's answer was never seen, or when it was classical.
- Packet contents, key material or capture data written to disk, logs or the network when they should not be.
- Text that comes from the network (server names, certificate fields) reaching a terminal, web page or AI model without being escaped.
- An active probe touching a host that is not on the user's list.

## Out of scope

Twinlock analyses networks you own or have written permission to analyse. Reports that require using it against third parties are out of scope.
