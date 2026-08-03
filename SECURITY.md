# Security policy

## Supported versions

The supported release line is 1.x. Earlier portfolio milestones are not expected
to receive security fixes.

## Deployment model

A/B Test Lab is a local analytics application. It has no authentication,
authorization, tenant isolation, or multi-user concurrency guarantee. Do not
deploy it on a public network without a separately reviewed reverse proxy,
authentication, TLS, access controls, and operational security layer.

## Reporting a vulnerability

Do not publish exploit details, CSV data, DuckDB files, secrets, home-directory
paths, environment contents, or personal data in a public issue. A public
security email or repository contact has not been configured, so no address is
invented here. Once the repository is published, use private communication
through the repository owner/contact channel and allow reasonable time for
investigation before disclosure.

Include the affected version, impact, minimal reproduction without sensitive
data, and suggested mitigation when available. Responsible disclosure should
avoid accessing data that is not yours or disrupting other systems.

## Dependency vulnerabilities

Python, OS, and container dependencies may have vulnerabilities after release.
Review dependency advisories, rebuild artifacts with patched compatible versions,
and rerun pytest, package smoke, and Docker smoke before distribution. This
repository does not claim automated vulnerability remediation.

## Data and path safety

Uploads and generated artifacts are local user data. Keep them outside Git and
avoid exposing them in screenshots or bug reports. The application normalizes
upload names, constrains paths, parameterizes SQL, and escapes HTML, but those
controls do not replace host filesystem permissions and access control.

## Docker limitations

The container runs as UID 1000 and does not use the Docker socket or require
secrets. The image is not a hardened sandbox. Bind mounts expose host-selected
data to the process, and a public container still needs network, identity,
monitoring, and patch-management controls.
