# WOW Relay Control

## Platform
web; Russian-language administration UI.

## Users and purpose
The owner operates HAProxy relay hosts and upstream VPN nodes. They need to add servers,
change upstream domains, understand traffic by node, and choose aggregate bandwidth limits.

## Confirmed constraints
- Prepare and review this version locally; do not deploy or mutate production.
- Keep TCP, add generic UDP and transparent forwarding of existing WS/WSS services.
- No conversion of TCP into WebSocket.
- Graphs must distinguish upstream nodes rather than merging all traffic.
- Keep documentation inside the application.
- Monitor relay-host CPU, memory/swap, disks/inodes, network, load, uptime and services; preserve resource history and distinguish stale data.
- Local preview uses clearly labelled demo data and cannot execute SSH operations.

## Vocabulary
A relay/server is the machine running the proxy (for example Relay A).
A node/direction is an upstream destination (for example Germany Node B).
Saving a direction changes a draft. Applying changes updates the relevant relay.

## Stack
Existing Python standard-library HTTP application and SQLite; HTML/CSS/JavaScript UI.
No new third-party runtime dependencies are needed for this local iteration.

## Evidence
The previous production inspection is a snapshot, not a promise of current live state.
