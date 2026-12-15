# Security Policy

## Deployment model

GardenOps currently has **no authentication** and assumes a trusted home network. The MQTT broker
config allows anonymous connections for the same reason. If you expose either to the internet,
put them behind a VPN or an authenticating reverse proxy, and enable a password file on Mosquitto.

## Reporting a vulnerability

Please **don't** open a public issue for security problems. Use GitHub's
[private vulnerability reporting](../../security/advisories/new) instead. Include steps to
reproduce and the version or commit you tested.

You can expect an acknowledgement within a week. Fixes are released as soon as practical, and
reporters are credited unless they prefer otherwise.

## Supported versions

Only the latest release on `main` receives security fixes while the project is pre-1.0.
