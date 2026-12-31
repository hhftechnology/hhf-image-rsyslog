# Native portability regression

Initial source-only main 5e49ec51284cbfa67adf7366029a261f121532af, [native run 52963306220](https://github.com/hhftechnology/hhf-image-rsyslog/actions/runs/52963306220), failed both AMD64 and ARM64 builds before smoke or security scan: rsyslog config validation EACCES and capng_apply=-4 on hosted builders. The earlier Kiri-only runtime pass does not establish hosted portability.

This candidate makes the config directory and config mode explicit (0755, 0644), preserves exact license contents and file accessibility, and executes the actual build-time validator as final UID:GID 1000:1000. No capability or security gate relaxed. The revised native workflow accepts only manual dispatch on the exact owner repository main or fix/native-portability ref, binds exact checkout SHA, denies forks and arbitrary refs, uses read-only permissions and pinned actions/scanners. The native receipt always remains nonpublishable.

Local real AMD64 test on revised config sha256:818a8fb927aa7daa2a293ae9e4110a1223c1d97466afebc35be5ae2bb40c14cf passed build-time config validation without warnings, actual private rootless UDP/TCP, JSONL-safe malformed/oversize, fixed path, HUP reopen and restart. Seven native guard tests pass. Revised hosted dual-native smoke/strict scanner result remains pending. No TLS/auth/public listener, redistribution, image release or publication clearance.

## Revised hosted finding and canonical path

The first portability revision 6d5d6b1c756fe01a013dbbd55b3a83e3fc0782f7, [run 52964386875](https://github.com/hhftechnology/hhf-image-rsyslog/actions/runs/52964386875), still failed both hosted builders: shell readability test passed, but the daemon's config fopen returned EACCES. This disproves a simple copied-file mode explanation. A host security profile restricting nonstandard config paths is a plausible explanation, not independently attested to this point. Use the package's canonical /etc/rsyslog.conf with explicit 0644 and final UID1000 build-time validation. No profile disabled, no unconfined flag, no additional capabilities.

Actual local revised image config sha256:07d32190adfb4935d7202d620be8e42e8aeb3057c994b874ef10d908559f3caf passed full isolated rootless TCP/UDP, malformed/oversize safe JSONL, HUP descriptor barrier 5.18 seconds and restart. Hosted exact revised check remains required, and security/source/distribution gates remain HOLD.
