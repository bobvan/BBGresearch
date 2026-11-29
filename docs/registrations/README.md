# Registrations, amendments, deviations and scorers behind the registered measurements

Copied byte for byte from the measurement archive, so each file's sha256 is the one quoted on its measurement page and in
the messages that fixed it before the data existed. **Do not edit these files**: a correction is a new, dated file beside
the old one. Outputs of the scorers and the raw captures are not here (available from the author).

| set | measurement page | what was registered |
|---|---|---|
| `2026-11-22-x310-direct-feed/` | `../measurements/2026-11-22-watermark-against-x310-hardware-timestamps-direct-feed.md` | watermark against the X310's hardware timestamps, fed directly (P1 to P6) |
| `2026-11-19-wwv/` | `../measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`, `../measurements/2026-11-20-wwv-second-day-with-a-dongle-beside-the-rspduo.md` | WWV's identity by its tones, its carrier series, the midday prediction, the second day's three predictions |
| `2026-11-25-tie-test/` | `../measurements/2026-11-26-hf-tie-against-x310-hardware-timestamps.md` | the HF-retune tie against hardware timestamps, its amendments, extension and scorers (the extension's conditions file is added when the extension ends) |

**Not yet here, and not an omission:** the tie test's `NOTE_extension_conditions.md` (the running record of bench
conditions during its extension) follows when the extension ends on 2026-11-30. The tie test's X310 series was reduced by
Survey's `fs_reduce.py` (sha256 1185c3b0ab44ec11...), which with her field-sync registration belongs to the survey's
registrations and is to be placed beside these by her; until then it is available from the author.

## sha256 of every file

```
ef394b6375616814371b80ab3be0e515b7eef79b27374a9a7b2ccace27f76c81  2026-11-22-x310-direct-feed/AMENDMENT_1_x310_wm_vs_hw_20261122.md
f3683a07485382d34b482696a4524139ffb4a5434ea4e3f4c15a12f1cfcc4ffd  2026-11-22-x310-direct-feed/CONDITIONS_20261122.md
f80722c5cdf3b56f0d6c5a5dfe6bc70356b4ae08f53ec31a012c34528658839c  2026-11-22-x310-direct-feed/FUTURE_WORK_tie_test.md
bc7ef64ab9ae05aa13db1461947ca513e539dffdb5bc9ba863f20336f803a1b7  2026-11-22-x310-direct-feed/PREREGISTERED_x310_wm_vs_hw_20261122.md
5f45172885b09920d1c4290f5ff0f47a0861bd76ba0d0dfd4a6d9285ec31ee3e  2026-11-22-x310-direct-feed/score_R1.py
1a2bcb92c7750da945786d8d90d485df751864b35b16f1f997cf0f0df96541fc  2026-11-19-wwv/AMENDMENT_1_friday_20261120.md
4638289e48023be90c0ffcc7977b4bbad8fbaf704fd94c504de9e67580ddd128  2026-11-19-wwv/AMENDMENT_1_wwv_5MHz_night_series.md
b85bbc0a3acc986cbb92fff3228d9e5dbd8847dc62f01151c09fe11026406cde  2026-11-19-wwv/AMENDMENT_2_friday_20261120.md
82bab7f907194d0ba2a5f9891dd5860f6dbac1bbcd07782f2a0d3e6d2d6d7465  2026-11-19-wwv/AMENDMENT_3_friday_20261120.md
470c468bab4b2bc87237616b0021632dce2254d725a615483bf0326fc9bf5155  2026-11-19-wwv/CONDITIONS_friday_20261120.md
c913beb3c73cb20100629900108fe89ad8ebb0ff4aa89459ebf9966a698a73f1  2026-11-19-wwv/CONDITIONS_wwv_20261119.md
1fd6ed0a7926a9a93b7e1889193023fb162020f15b265e0b65aeeec8ab75aaf9  2026-11-19-wwv/DEVIATION_1_friday_20261120_afternoon.md
a481c8964681eb5aa7f08b485de20f8cafb95b678035fd0e9b7e144b68e29434  2026-11-19-wwv/FUTURE_WORK.md
adab1eddf76ca833a1004e5fc127216792d4753ba3a8afc6475af43fb92b623f  2026-11-19-wwv/PREDICTION_midday_series.md
4ba1e183d249ac42c07fc662c923e11af90557e73c58d514fe75c1fac6149224  2026-11-19-wwv/PREREGISTERED_friday_20261120.md
3ab3138e23edfcd1a529907ea530a1c20ac3aa153e2478bf3e9cd0e076b79002  2026-11-19-wwv/PREREGISTERED_wwv_5MHz_night_series.md
317e7cad1ed679da303e566ae835bdee7baf445afb029d5da1f2c82683d923e9  2026-11-19-wwv/PREREGISTERED_wwv_5_and_15MHz.md
3c71a8bcdf7da134d112b2fa77dd36339808039293acd54b9ebbb5ab9105dcb5  2026-11-19-wwv/PREREGISTERED_wwv_carrier_series.md
ba847c73bd56b73935d875624cf0ba30ad84c1047d48efb9b33211df6e7cbb72  2026-11-19-wwv/PREREGISTERED_wwv_identity_0031Z.md
c35c2b6b1802339214252d0f5551494d9b920e01741e6c5e177fac3d1e717bf8  2026-11-19-wwv/PREREGISTERED_wwv_identity_0035Z.md
898a00fe6bca8014d2c9c290b8c35753fbe71c01f14c44a6ed8f929fcaca15cc  2026-11-19-wwv/PREREGISTERED_wwv_identity_0239Z.md
50a7c03f95395090c22c1cbcf0bda85bef6cf5500d7223573e65e764897bf919  2026-11-19-wwv/PREREGISTERED_wwv_identity_v2.md
3e1699bb1ea52c0f54a92e85fe9e9235048928a9e4ff1328ba711af9063716fb  2026-11-19-wwv/RESULT.md
19883e59a562b2cd60fabcc2064b6be4d844ebbce454ddfe5fcccf1f3d741689  2026-11-19-wwv/SCORE_wwv_identity_0239Z.md
a0fdd65df40c845b160e78c356c6315b556b1a2b32082f465d086cc6e545482c  2026-11-19-wwv/halfgrid.py
1b9f6a4d2ce1dfa64c99f59cd8d0832a9d8295398e926a69374d1cbd27513a38  2026-11-19-wwv/line10d.py
41c3f17d59e96347557e37d264d0a9145cd1ebe1ae634d695ab4dc401caf78d8  2026-11-19-wwv/lineN.py
30baa796c9cac4608576e801acb21eed95e08b6df610a5214f7755dd25c55bc3  2026-11-19-wwv/pair_two_receivers.py
e0d065015c53337a7635198a38db1c555a450bfcb90665c352c9bc73f8859085  2026-11-19-wwv/score_wwv_identity.py
1100685c9cc95f5e7badab4c86dec9dc45066cdc31fbe90c74e36889579b27c5  2026-11-19-wwv/score_wwv_identity_v2.py
d96e4be3603e9949567d3ce80e32eb746443a248f810bf534fc19b12483812c5  2026-11-19-wwv/score_wwv_identity_v2p.py
802b338bd8e001782600d263020221ed62dab91629b64c91c05cc8feaa15e710  2026-11-19-wwv/series_wwv_carrier.py
76f7fb6fc53daf395704951791d1392635f84dc100a61d6f2a64402cf30de599  2026-11-19-wwv/series_wwv_carrier_p.py
59c46585965f8c221987a3df8ab6f56d23dcfcd084c71fc280d687ba60c53c05  2026-11-19-wwv/series_wwv_carrier_rx.py
25a6cd50f118ebe9ef0e3b917e1ac5403a1f26bb68a78583cfc05b13c2cd61c3  2026-11-19-wwv/series_wwv_carrier_rx2.py
847fa15afd3ff469ea7734712acd3d9b530aa2f59f20b93c5d4ccc279d92f9f5  2026-11-25-tie-test/AMENDMENT_1_tie_test_20261125.md
73bcbb490a4b5789c62a6a8640c0855ea7561e02eeadaeec6c6ca0057b481939  2026-11-25-tie-test/AMENDMENT_2_tie_test_20261125.md
608599da26d679c2c89ee8600316f47d63aa10ab5c9326ebeff10345941354d9  2026-11-25-tie-test/AMENDMENT_3_tie_test_20261125.md
658e64a8ee941d9b813cb7bed2c1692612f707461ca8483140a1f1d9cb56ae00  2026-11-25-tie-test/DEVIATION_1_tie_test_20261126.md
3ebf9a7a413e4e25f5e817e1c265e0f76ca16d6b54ae716e065457321d74cda2  2026-11-25-tie-test/EXTENSION_1_ADDENDUM_blocks_20261126.md
0f0e2add0c2a8674a937a67aa7598d3079feaf2606b4dbf261eeb22f7d13c52a  2026-11-25-tie-test/EXTENSION_1_more_nights_20261126.md
3208ed0f13ba2c8a0083737136b947f550551e486c2489d75695e239787eb643  2026-11-25-tie-test/NOTE_arm_B_coverage_20261126.md
443c44edb71a0b86f5b3d7bc120fb7800a32907cad9ed469c0802247d5e02784  2026-11-25-tie-test/NOTE_arm_C_coverage_20261125.md
d6134ea2cab4144e02a37492bb03914193f09b5ebaa9fc292c1f48eb8aee7600  2026-11-25-tie-test/PREREGISTERED_tie_test_20261125.md
7f921b96a71c07a6f99c561ccb2a47d68952247dfe96beeaf34972d9a543563c  2026-11-25-tie-test/day1/DEVIATION_2_day1_20261127.md
cdf63fc68cf3a74944cf5b497363ae1f0e5fbb506bfd9e570b9e393e8c74e83d  2026-11-25-tie-test/day1/NOTE_before_scoring_day1.md
e21e0708340ec8e35bab2731ad9d35a2d1bd5ad49bf637057f18fef3a1f761e7  2026-11-25-tie-test/roll_blocks.sh
2b628bafe2792f292d4f842cb7dd0b3ab6813ade3f6408738ba0e4c90f6f761b  2026-11-25-tie-test/score_tie.py
0b1b4277c85c3e44e8a799cdd9736450d40ddc4953ac7c639e9735192516c0e0  2026-11-25-tie-test/score_tie_v2.py
ac1230d4eef4f68b2ca6bcdb5a0c09076bce21b875d7f43c4d03fd79d9e84516  2026-11-25-tie-test/score_tie_v3.py
d3a4f132174f4c4cdb464624db6f3ca4da85e9abc36e24b5869b74d0ba42a7e0  2026-11-25-tie-test/score_tie_v4.py
```
