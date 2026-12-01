# Contributing

Changes belong to the artifact that owns their behavior. Describe the observable
change and include focused regression evidence. Preserve user configuration,
external dependencies and credentials.

## Validation

On macOS, provision the pinned test Host and run
`scripts/test-package-with-host.sh OUTPUT_DIRECTORY`. This is the command CI
uses to test and build the release archive and exercise it through the Host.
On other supported systems, run `scripts/test-package.sh OUTPUT_DIRECTORY`,
the portable suite CI runs on Linux with Python 3.11. Both commands need Git
and a C compiler for their fixtures. GUI checks use disposable, explicitly
authorized targets.

Deterministic source admission checks use the explicit host/plugin revisions and
external output directory described in [Host integration](docs/Reference/HostIntegration.md).
Keep their evidence outside this repository. Native GUI acceptance is separate;
a fixture success does not establish vendor permissions or mode compatibility.

## Documentation

The [documentation index](docs/README.md) links current architecture
and reference material. Agent work routes live in AGENTS.md; public usage lives
in the root README. GitHub collaboration files belong in .github/ and contributor
policy belongs in root governance files.

Contributions are licensed under this repository's [LICENSE](LICENSE),
FSL-1.1-ALv2.
