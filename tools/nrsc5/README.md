# nrsc5 with HDT logging, for `bbgad@hdradio`

`src/bbg/bbgad_hdradio.py` runs the [nrsc5](https://github.com/theori-io/nrsc5) HD Radio decoder on each channelized
station and parses two lines the stock decoder does not print: `HDT BLK <block-count> <abs-sample> <slope>` for every
L1 block it synchronizes, and `HDT PIDS ...` with the station's SIS fields (facility id, name, leap fields). The patch
that adds them is `nrsc5-hdt-logging.patch`, a `git diff` against upstream commit **c88a859** ("Replace magic number");
7 files, 18 insertions, 4 deletions. It changes nothing in the decoding; it only prints.

The arm folds the patch's identity into every observation's `core_version` (the mark's convention), so a producer
must run exactly this patch:

```sh
git clone https://github.com/theori-io/nrsc5 && cd nrsc5 && git checkout c88a859
git apply /path/to/nrsc5-hdt-logging.patch
git diff | sha256sum | cut -c1-8          # must print 6d00ed3b, the arm's NRSC5_PATCH_SHA default
mkdir build && cd build && cmake .. && make -j
```

Build dependencies are upstream's (cmake, libao, fftw3 single precision, libusb). On aarch64 (a Pi 5) upstream's
defaults apply; the x86 `-DUSE_SSE` switch is irrelevant there.

The arm finds the binary through the environment: `NRSC5` (default `/home/bob/src/nrsc5/build/src/nrsc5`, the
workstation build) and `NRSC5_PATCH_SHA` (default `6d00ed3b`). It does not verify the binary against the hash; the
`git diff | sha256sum` line above is the only check, so run it where you build.
