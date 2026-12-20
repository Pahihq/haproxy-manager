# Security review — local work in progress

Scope: the custom Relay Control application, its remote management agent and deployment
configuration. Earlier production reads were made before the local-only instruction;
this iteration makes no production changes. This is not a complete penetration test.

## Confirmed observations from the previous deployed version

1. **High impact architectural risk:** the panel SSH key was authorized without a forced
   command on a relay account with passwordless sudo. Compromise of the panel account/key
   would permit arbitrary relay administration. Restrict it to a root-owned agent and
   approved source IP during a separately reviewed deployment; do not silently rotate
   credentials or change remote access while working locally.
2. **Availability:** the HTTP implementation had no per-connection read timeout and used
   unbounded request threads; slow requests could exhaust resources. Add bounded concurrency,
   request deadlines and body validation locally; validate these without production load.
3. **Local privilege hygiene:** source files extracted from archives had an unmapped numeric
   owner and group-write permissions. A future deploy must enforce root ownership and 0644
   files/0755 directories, with state and private keys isolated to the service account.
4. **Secret lifetime:** the initial password remained in a plaintext bootstrap file after
   password changes. Remove that bootstrap copy after a successful password change. Do not
   print passwords or private keys in logs/reports.

## Controls observed
API access requires authentication; state-changing operations require an unpredictable
CSRF token; SQL uses parameters; endpoint inputs are validated before configuration generation;
UI strings are escaped before HTML interpolation; cookies are HttpOnly/SameSite and Secure
under HTTPS; the service listens on loopback and has a dedicated Unix account.

## Limits of this review
No production brute force, flooding, session interruption, broad network scans or exploitation.
Distribution security patch status is not inferred from an upstream version string alone.
Any remaining deployment-sensitive findings will be listed at handoff.

## Prepared mitigations in this local version

- The application no longer sends Python source over SSH. Its only SSH command invokes
  `/usr/local/lib/wow-relay/agent.py`; the installer authorizes that exact forced command,
  pins the source network, disables forwarding/PTY, and preserves other keys.
- The root agent regenerates HAProxy configuration from strictly normalized route data
  and rejects mismatched raw configurations and remote code-update fields. UDP code is
  preinstalled by an administrator, root-owned, and not group/world writable.
- HTTP request concurrency is bounded to 32, scrypt concurrency to 4, login caches are
  bounded, JSON bodies are limited to 64 KiB and must be objects, and an absolute
  12-second read deadline covers request headers/body (not long authenticated SSH actions).
- Password changes use atomic replacement and delete the plaintext bootstrap copy.
- Local demo operations bypass SSH before command construction; a regression test verifies it.

These are local changes. Root-owned agent installation, source-IP verification, restrictive
keys and a review of the production Caddy configuration are still required before deployment.

Additional local hardening: SSH requires its dedicated private-key file with private
permissions, sets IdentitiesOnly and disables ssh-agent/user config fallback. A missing
panel key now stops the operation before any network command. The installer updates
user authorized_keys through directory file descriptors, refuses symlinks/hardlinks,
and atomically replaces files so it cannot follow a user-created link into a root file.
