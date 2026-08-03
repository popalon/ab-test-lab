# v1.0.0 release checklist

## Local quality and artifacts

- [ ] Clean working tree before release
- [x] Package version is 1.0.0
- [x] Full pytest suite passes
- [x] Ruff passes
- [x] Strict mypy passes
- [x] UI tests pass
- [x] Wheel builds
- [x] Source distribution builds
- [x] Twine check passes
- [x] Wheel smoke passes without editable installation
- [x] Package resources verified
- [x] Release checker passes
- [x] Docker image builds
- [x] Docker image runs as non-root UID 1000
- [x] Docker health and root endpoints return HTTP 200
- [x] Docker Compose configuration validates

## Documentation and presentation

- [x] README local links validated
- [x] README links all release screenshots
- [x] Architecture includes component and sequence diagrams
- [x] Demo walkthrough written
- [x] Portfolio case study written
- [x] Deployment documentation written
- [x] Release screenshots captured and reviewed
- [x] Clean-provenance demo run captured for screenshots
- [ ] Changelog 1.0.0 release date set

## Publication

- [ ] Git remote configured and reviewed
- [ ] Repository pushed to GitHub
- [ ] GitHub Actions green on the public repository
- [ ] Annotated `v1.0.0` tag created
- [ ] GitHub release notes published

Unchecked publication steps require external repository state and must not be
inferred from local checks.
