## `cloud-merge-rs` in Rust

![cloud-merge-rs report card](card.svg)

| | |
| --- | --- |
| Unit | `autumn_genlogin/cloud_merge.py` (Python) |
| Recorded cases matched | 582 / 582 |
| Speedup, call included | 1.8x slower (geometric mean) |
| Fallback to the original | 0.0% (0 of 582 cases) |
| Switched on | off |
| End state | bindings: the bindings stay as public API: version and document them |

| Function | Cases | Original per call | Rust per call | Speedup |
| --- | ---: | ---: | ---: | ---: |
| `merge_cloud_documents` | 316 | 354.0 µs | 690.4 µs | 2.0x slower |
| `prepare_cloud_profile_pull` | 266 | 623.6 µs | 1.0 ms | 1.6x slower |

Measured with `rust-anything report` on AMD EPYC 9V74 80-Core Processor, 4 cores, Linux: `diff` replays every recorded case, `bench` times them on both sides as callers call them. Reproduce: `rust-anything diff` and `rust-anything bench` in the crate folder.
