# Host integration

## Declarations and authority

The package requests Screen and Desktop control for owner review. The host owns
activation, executable bindings, exposure, permission grants and execution mode.
Each call requires caller Plugin use and the resolved effects from both caller
and provider. Reading the passive skill requires Skills and Plugin use.

Native downstream names and effects have not been verified for a supported
vendor/caller combination. The manifest therefore has neither a default nor a
per-tool requirement map. The host's undeclared-tool rule requires the provider's
held sensitive permissions at their effective levels and targets, except Machine
information and Skills. It does not infer a smaller set from read-only hints.
Host minimum effects remain additive. A native effect absent from the reviewed
map cannot be proved by synthetic test names.

Sandbox settings are omitted: the draft uses the host's minimum sandbox, network
none and no configuration read exceptions. This is a declaration, not a native
compatibility result. Discovery must run projectless, writing only the provider
container and private scratch, even if an invocation later uses Full access.
Provider HOME/cache/state persist in the host-owned container. Container contents
are not permission grants. An owner must confirm the shipped mode after real
vendor state, login, configuration, network and external-write facts are known.

## Standard package suite

On macOS, set `COMPUTER_MCP_TEST_HOST` to the provisioned fixture directory
for the revision in `.github/computer-mcp-host.sha`, then run
`scripts/test-package-with-host.sh OUTPUT_DIRECTORY`. This command runs the
portable tests, builds the archive, and passes that same ZIP and the scenario
in `tests/fixtures/package-smoke.json` to the common Host verifier. The
verifier installs the archive, binds a compiled synthetic peer to
`computer-use-client`, and calls `fixture_observe` on the `native` stdio
contribution through the Host gateway. Its expected fields cover the full
gateway response and the nested peer result.

`scripts/test-package.sh OUTPUT_DIRECTORY` runs the portable suite and
builds the archive. The tests inspect the ZIP and use its stdio declaration
to launch the same synthetic vendor peer in a disposable environment.
Driver tests exercise source selection, receipt validation and cleanup
with disposable Git repositories and a Swift process double.

## Exact-pair interop gate

The Swift companion registers the shipped source unchanged with the pinned Host.
It checks that registration starts disabled, authorizes the declarations, and
uses the real Host gateway to drive discovery and one stdio call. It verifies
that projectless discovery uses the provider container and scratch, and that
disabling the package prevents further dispatch and joins its processes.

An isolated caller missing Desktop control is refused before dispatch despite
the peer's read-only hint. A derived worktree requires Project read from the
provider. The Host refuses to approve that request because the package lacks a
Project read declaration. The fixture joins its processes and removes its
disposable worktree.

The Host's own fixtures exercise synthetic requirement overrides and defaults,
permission retry and deny, reexport, revocation and worktree lifecycle. The
plugin's peer tools are synthetic and use no vendor executable, account,
desktop API or privacy authorization.

On macOS with the host's required Swift toolchain and dependencies, run the source
consumer against two explicit clean committed source checkouts:

```sh
python3 -B scripts/validate_host_source.py \
  --host-source "$HOST_SOURCE" --host-sha "$HOST_SHA" \
  --plugin-source "$PLUGIN_SOURCE" --plugin-sha "$PLUGIN_SHA" \
  --output "$EVIDENCE_DIRECTORY/source-consumer" --timeout 900
```

Both SHA inputs must be full lowercase 40-character commits matching checkout
HEAD. The output must be new and outside both checkouts and their ancestors.
The driver checks cleanliness, exports both exact commits, copies the companion
into the exported host test target and invokes only that suite. It never edits
input source checkouts or uses an installed-App control socket. SwiftPM may need
its normal package dependencies; no vendor software is installed. Execution has
a deadline and log bound. The receipt requires fresh run-specific evidence with
nonzero executed tests and the complete case set, rather than exit status alone.

The driver removes its exported sources and build tree, retaining logs, case
results and a receipt outside the repositories. A failed or interrupted fixture
without joined-process evidence is reported as runtime cleanup unverified;
inspect any printed fixture root and host ownership records before its next run.
A passing receipt covers deterministic host integration only.

## CI and coordinated candidates

CI runs this gate for pull request changes to the manifest, skills, build and test
sources, Git archive attributes, workflows or Host pin. Every `master` push runs
it because the release workflow uses the exact successful push run as provenance.
Manual CI runs also require it. The aggregate validation allows a skip only when
the change-scope job succeeds and confirms the pull request is outside those paths.

The gate checks out the pinned Host revision in `.github/computer-mcp-host.sha`
and a separate plugin checkout. The driver uses the actual plugin checkout HEAD.

The job uploads the driver receipt, case results and logs when available. The
pinned Host commit must be reachable from the public repository for CI to check
it out. For an unpublished commit, run the driver against the local Host source.
After the coordinated Host freeze or a squash merge changes its commit, update
the pin to the accepted Host SHA and rerun the consumer before integrating the
plugin. Release pins belong to the coordinated release point.

## Signed-App native acceptance

The owner performs these checks using the compatible signed App and a disposable,
explicitly authorized target:

1. Record host/plugin revisions, vendor executable identity/version and the
   actual signed caller/helper identities. Register the candidate source, bind
   the executable and explicitly review declarations, mode and exposure.
2. Verify sandboxed native discovery. Capture supported native catalog/help or
   protocol evidence before choosing exact per-tool requirements. Record each
   tool's observed effect and the vendor/caller combination; do not copy a
   machine's paths or catalog into portable guidance.
3. Check caller and provider Screen/Desktop refusal independently. Host grants
   do not supply system privacy authorization. Answer requests through the host
   and explicitly retry matching calls; approval never dispatches a call.
4. Follow vendor/system Screen Recording and Accessibility authorization flows
   as the user. Record the responsible identity and any supported user-performed
   restart. Do not modify TCC databases or impersonate another caller.
5. Observe the target, perform one harmless authorized action, then observe and
   verify its result. If an action's outcome is uncertain, observe or stop;
   never automatically replay it through AX.
6. Record vendor state, configuration reads, network, login and external writes
   without copying credentials into evidence. Confirm the minimum sandbox if
   sufficient; otherwise the owner chooses supported container login or a
   declared Full access request from those facts. Full access does not grant
   host Screen/Desktop permission, Full Disk Access or inherited App privacy
   responsibility. Discovery still has to meet its sandbox boundary.
7. Verify revocation at the final candidate. Review the shipped package's
   Project permission boundary before any project-scoped native run. For an
   approved scoped declaration, verify Host worktree invocation and removal
   with the matched group, including joined sandboxed executions.

Deterministic fixtures do not replace this evidence or the owner's mode choice.
