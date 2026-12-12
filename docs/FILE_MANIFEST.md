# File manifest

[Home](../README.md) · [Documentation](README.md) · [Machine-readable inventory](FILE_MANIFEST.json)

This inventory records the paths, byte sizes, and SHA-256 hashes of the files in this repository revision. The two manifest files are excluded to avoid self-reference. Hashes are computed from the committed bytes (after the line-ending normalisation in `.gitattributes`), so they match a clean checkout on any platform.

| Inventory | Value |
|---|---:|
| Indexed files | 323 |
| Total indexed size | 5,063,681 bytes |

Use the [JSON inventory](FILE_MANIFEST.json) for automated comparisons. A matching hash establishes file identity; it does not establish the validity of a scientific result. Regenerate with `python -B code/dev_checks/build_file_manifest.py --write` and verify a clean clone with `--check`.

## Directory summary

| Directory | Files | Bytes |
|---|---:|---:|
| `(root)` | 10 | 23,478 |
| `code` | 22 | 358,245 |
| `data` | 11 | 38,584 |
| `docs` | 23 | 253,435 |
| `figures` | 16 | 2,946,696 |
| `manuscript_verification` | 20 | 413,449 |
| `references` | 8 | 96,026 |
| `rerun` | 2 | 25,095 |
| `results` | 13 | 34,145 |
| `results_archived` | 31 | 129,380 |
| `results_posthoc_r2` | 6 | 11,669 |
| `simulator_source` | 161 | 733,479 |

## File identities

Expand a directory to inspect its complete inventory. Hashes describe the current revision, not every historical release.

<details>
<summary>(root) — 10 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `.gitattributes` | 151 | `3bce680ab62573be67ce8839b2a7f0cf43892e9fb253bb694e1562ff316781f0` |
| `.gitignore` | 269 | `b8c3963a491a7603ff63d8a8b3525ccb1f1ad8e15b7aa76f04aa06e48f66088a` |
| `CITATION.cff` | 1,741 | `726f3700dcb67754fa749bf5f5cbb9c43e43f387c4d1951b8cb09d61a1c5e10b` |
| `LICENSE` | 1,097 | `5ddb8abfab962105d25a7883a62f36d21e92d0698c97721b2d2cc90f3e332ce5` |
| `README.md` | 9,544 | `917bc150ec60a6fc0a9e4a0034682c1940ff3918ea0724b285f25bf1e2c3304a` |
| `REPRODUCIBILITY.md` | 4,604 | `7f6bd0c1f6641aaa9644398e99152590c3d0cd37c89bf7eb47e5c4e2e130250a` |
| `THIRD_PARTY_NOTICES.md` | 3,615 | `c2add69d450f51be03d2752f1d7bd9beeb76c0d72f76caf30f4917aded529791` |
| `environment.yml` | 306 | `d1a892cb2be58918f49e9e5cc58c5d6dfb460d69e1148ba6b0713cf22e0e82b3` |
| `pyproject.toml` | 883 | `d36f056c1a3e976d2c43842666d9e523a7cf7fe33dce6dc41bd8527054dba176` |
| `requirements-lock.txt` | 1,268 | `baa3e9212fa981fafecfc4fb30d28bd6a1e6b598a55e044a2cc35ae611c1d157` |

</details>

<details>
<summary>code — 22 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `code/README.md` | 7,298 | `f9b50339ba102c814bab8156e95cc2deaefd09bf2824c45c6eced0828c37b84a` |
| `code/_common.py` | 43,890 | `13c2444e696d1eb5d7f3a20311c61e11792b15b6332408dacd9aa9b0764a1aa2` |
| `code/dev_checks/build_file_manifest.py` | 5,637 | `e753ceea89f5ad5653e9218e5bf84201771281d74d0194b209214f8247d49172` |
| `code/dev_checks/repro_defects_a_to_f.py` | 3,640 | `21dd14867daca932b0465e12d89eacc7601c184251916eb1e3e09f7b8cedeb72` |
| `code/dev_checks/repro_review3_inputs.py` | 4,108 | `5fcfc8a7fe77858a6948c4c1c09a279d60e34b965444876289189dc8284c01d4` |
| `code/dev_checks/repro_review3_interval.py` | 4,512 | `79db68589cd47f605d09c287d5e00aa3d3787ef920c6089d8960193fada33765` |
| `code/dev_checks/repro_review3_protection.py` | 3,637 | `0c3213076adb3cb82a3b9a3f5b2401e5e71f799d81b0af95b80f2187b7691c46` |
| `code/dev_checks/repro_review4_sensor.py` | 4,216 | `d38175684a37256b95c76dd8c31fdadf95debfaedc477d968b6b1e5d70214ca3` |
| `code/dev_checks/repro_review4_tie.py` | 4,135 | `2d205118b5e42febecd61b95bb37e44e8e2142ea015f03a9551f639112d61d7f` |
| `code/dev_checks/repro_review_findings.py` | 6,371 | `bf024550aa0e5ff4e39b7377e9101841e5dcef909f87f67ec9051f898a148ae0` |
| `code/followup_analysis.py` | 25,492 | `ac746a1c483b8bbe518fdbc4d8bbd71bdb6233d5f0a839b231f8e2292cb0f7af` |
| `code/make_figures_r2.py` | 31,817 | `95117e576210eb7f5e28ab553f88607b7120ae108adceae88e9c91ebabb84ee0` |
| `code/posthoc_alarm_policies.py` | 12,319 | `8d3ddb5739dd73d4ebd16899747d6e7a726cbd8ed595c250f076793f9ede4d04` |
| `code/reproduce_analysis.py` | 32,434 | `31e769dbd44282cf0dddd51d14c59299c75a0393872bb57bd2284b6ece333037` |
| `code/rerun_runner.py` | 25,689 | `e77eb35724f9f04c9ba0100df5ae9ed853296bae36faacc8af468e0fa59f3ded` |
| `code/rerun_study.py` | 28,305 | `782a6fefb5c11a81caa5b568d0d0d23e52dfd5f6cbfe4fb970cca5148c374c0c` |
| `code/test_analysis.py` | 34,178 | `2c3063f12b570664e7a3b9695c5b14a520e50f4a3768bcad4b005e7b2f7ec7d0` |
| `code/test_followup_analysis.py` | 24,733 | `e8ecb059ea6003d3b529c9996fcd9b880743bc12b4b83d896bb305f74192dbd6` |
| `code/test_posthoc_policies.py` | 4,719 | `39684868567cce5d6973d6ab269a465d4c142fcf272263a313e9705c554eea8c` |
| `code/test_rerun_plan.py` | 14,262 | `d924e63a8ea59021079e6431909671b14bf88008e6dddf9dac8c022bb258cd9a` |
| `code/test_rerun_runner.py` | 11,067 | `eb61a9d3bb107a3ff289c9b0335d68b5559d32c792f6d4f94d8ef22da5eefb18` |
| `code/verify_features.py` | 25,786 | `adfe97fc1c32337b6ac752145c8700c246e551fbf1bfb1bf604d937e75c8cb74` |

</details>

<details>
<summary>data — 11 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `data/README.md` | 3,551 | `e500dd3dc000c0745b763075ab22c54d473cf8729622bed3ac459740d19095ab` |
| `data/block_design.json` | 6,293 | `1fa8c3a481f037dda81baeccd32990527333bcfcb4addffa635acc2fcd9aaa74` |
| `data/episode_metadata.csv` | 4,118 | `b9f83a3ddb325bea8bbb0caaa96a7b6f5385684eab046f24462d35335e45267e` |
| `data/original_configs/README.md` | 1,530 | `7833d9b665eb258df0c9a096b9a0f8f9d6698043f4569092c5cb9b49b0fe1c38` |
| `data/original_configs/ab4_marine_aux.yaml` | 4,503 | `2c6c330289008b27a3fc6cc3434900cb5642ee661241d4ff70a360ef1c6491df` |
| `data/reconstructed_inputs/README.md` | 2,076 | `093b72e0ed4e1898c8287990b8e71ec7abe11349895eafa5ad86753da673dc4b` |
| `data/reconstructed_inputs/block_design_table3_reconstructed.json` | 3,575 | `7a2ece172025984136ba8eae015ab37595abdb9b71cf0e406f06cdf73992796c` |
| `data/reconstructed_inputs/episode_event_timings_table7_reconstructed.json` | 5,152 | `505c7d85b868ba62d1a67f4ffe8a57c7e275ea5f32cab5834ffad5e69f7a9bb5` |
| `data/reconstructed_inputs/ewls_fit_table4_reconstructed.json` | 2,192 | `2e34a2c532e6eee69e1abf5c69906af3add0f2f6fc8ce230d790d6ece46c308c` |
| `data/reconstructed_inputs/plant_parameters_table1_table2_from_source.json` | 1,871 | `f1635b78ffc094e57f6ad9adcd679751a24281ce5076a4a2cbe8a39132d407f6` |
| `data/reconstructed_inputs/threshold_candidates_table5_reconstructed.json` | 3,723 | `29ad01c048dd80db1b6f44edd21ab093348df2d9e1378406afcf82fcc1093e20` |

</details>

<details>
<summary>docs — 23 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `docs/.nojekyll` | 1 | `01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `docs/AI_USAGE_AUDIT.md` | 5,533 | `73b86f3a85b8ff6323f1417d91e6d81de532980e846bb4e09bcda6af6ca0cf27` |
| `docs/DATA_PROVENANCE.md` | 5,030 | `475bee7dfe2787f60c671b14eee06268801ed6ae4a3c5ea5586f8363fbfc9e85` |
| `docs/KNOWN_LIMITATIONS.md` | 8,748 | `bb091229c6a6beec7134fe0f7c6b2214d628b806e81fa372c705b26b9f5635fd` |
| `docs/README.md` | 4,639 | `7bdbd2259dc6913f48204bb2cc7b8373b60e49aa138025e51c93e18f7f80386b` |
| `docs/REPRODUCTION_GUIDE.md` | 11,148 | `6cd830fbdcd5e7beb913b6b748de77324c36191b2a93cf262de10aaa782b2486` |
| `docs/SOURCE_PROVENANCE.md` | 5,753 | `54e17206e70a63d2005b4db421dca09fceed48da10fd10dddccc84b263bddd70` |
| `docs/assets/boiler-system.svg` | 6,141 | `bc3a69ae884bfde6346b1a65eb40b9ed47a063307e6fe77fe2cf3239de21b815` |
| `docs/assets/boilerlens-banner.svg` | 4,333 | `87f6d4bf1b7ba44afbca84a385dc0153dc298e3ac3ebebab581b2cca9b23dba4` |
| `docs/assets/boilerlens-mark.svg` | 502 | `8a0047059a52973adf83e115334133605e52c0107076ee33a45c3144805a1bda` |
| `docs/assets/site.js` | 4,347 | `b55bc69a4b07cdb1f1635945f7272d2662cdc1cf7940770dbcca2502002ce94d` |
| `docs/assets/style.css` | 43,177 | `dafa8022b23d122eda9740f6c985bf2debc3fa1e22ba015480fef537943cff1b` |
| `docs/execution_logs/fresh_clone_reproduction_log.json` | 41,357 | `9107a9cfe900ac6d2017e44b6105224fd0e21d162c1bc3d19733939aa0363523` |
| `docs/execution_logs/pytest_ab4_core_log.txt` | 7,903 | `d3fe3044b6992a24139749a9e95b1394c39a95ed341e3f16db03d5b19330d940` |
| `docs/execution_logs/pytest_ab4_integration_log.txt` | 19,492 | `405dbe089fe67fff0bee041ccd11745c6bbaa291db114eccd10a2f5bfa0bc788` |
| `docs/execution_logs/verify_citations_and_manuscript_log.json` | 980 | `028c089ba9dd233e871a4be628758ce0b4419f4cb6e9f5b51b6e0b2deced3f71` |
| `docs/execution_logs/verify_tables_from_archived_results_log.json` | 2,363 | `d5c8e43566fb037995d6c26d1825ec21518f398747841be2a5fd144ef63a0f52` |
| `docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md` | 46,780 | `4a73394816386b9c7da821c7dfd629942863972020c24e5edda7f6dbd1df3e65` |
| `docs/fix_candidate/repro_baseline_dfa7332.json` | 471 | `16079ee78a61a1f6e9c44102954bfdb13ca708d8f2ea6b9f5a2a9d9d114fd60b` |
| `docs/fix_candidate/repro_fix_candidate.json` | 493 | `da2e2f18514e8c79fa9a98ad298e16d06b6b92b33dce938911303a6b34d2ad4a` |
| `docs/fix_candidate/repro_review_60c7b15.json` | 3,253 | `79da70094a145092362f2ba27094eb4af90b8f9b057aab0cadb9b7d075c7cec4` |
| `docs/fix_candidate/repro_review_head.json` | 3,462 | `e67d19e27ec6739bce283482d8b122fd607652480cb2b9894df5afc8815a48f1` |
| `docs/index.html` | 27,529 | `a960030f3985f0a0ba4937e981f1653bba6cc05c1fd3c204dcea6fd625d2e623` |

</details>

<details>
<summary>figures — 16 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `figures/FIGURE_MAP.md` | 5,245 | `9dbee97be699fc937b982348805b36b17a4087673f1c18afa9a339aace18e141` |
| `figures/fig1_normal_overview.png` | 1,034,473 | `7ecb3a6c9027701f0ea668e9ac918a738e9521fdb8498f2cd5a4ed3ef51b9bd0` |
| `figures/fig2_e1_leak_trajectory.png` | 224,850 | `30656bf2f24c002ddeae4ec5ebcd05572867ce1be3f886af8021509af3fbed22` |
| `figures/fig3_e1_feature_responses.jpeg` | 184,992 | `23239e769ede357c872b112c6115ecdb5e07eee5986c52d22f41af61f3f7edbb` |
| `figures/fig4_method_summary_delay_lead.png` | 81,624 | `5436148c5eaa4e4398a0b2cbf20b0d72209222bc483cfe5a1c3b6287eec12810` |
| `figures/fig5_e1_score_traces.png` | 123,429 | `a91411013f985a81f13ce5515a5701cde35ac98baf2bcde288ff7e6f3ca39b5f` |
| `figures/fig6_all_eval_leak_panels.jpeg` | 87,031 | `d0f0bff48a54178b8d490310a4827ea05aa2cddc7a90e08512bbadabb1ea8ba2` |
| `figures/fig7_normal_score_traces.jpeg` | 95,728 | `5d1d6063025506c5d3b8aec06df36006ce939e1fbdb8e5616014b40bd6e6a760` |
| `figures/raw_source_assets/page1_img1_1103.jpeg` | 87,031 | `d0f0bff48a54178b8d490310a4827ea05aa2cddc7a90e08512bbadabb1ea8ba2` |
| `figures/raw_source_assets/page1_img2_1217.jpeg` | 95,728 | `5d1d6063025506c5d3b8aec06df36006ce939e1fbdb8e5616014b40bd6e6a760` |
| `figures/raw_source_assets/page1_img3_1261.jpeg` | 156,544 | `d7291393e24c7e81467f986b68394b8476f1875921e6909b36c0b88fc2617790` |
| `figures/raw_source_assets/page1_img4_1265.jpeg` | 149,715 | `22d8c5953200f879696386da07469e444d38a9b9a77b89dc3d5f42530c5ec347` |
| `figures/raw_source_assets/page1_img5_475.jpeg` | 184,992 | `23239e769ede357c872b112c6115ecdb5e07eee5986c52d22f41af61f3f7edbb` |
| `figures/raw_source_assets/rId27.png` | 230,261 | `cba137c211344bad556be3b54ae62028b43fb9b9cc18709a2dcfa49f7882d62f` |
| `figures/raw_source_assets/rId31.png` | 81,624 | `5436148c5eaa4e4398a0b2cbf20b0d72209222bc483cfe5a1c3b6287eec12810` |
| `figures/raw_source_assets/rId34.png` | 123,429 | `a91411013f985a81f13ce5515a5701cde35ac98baf2bcde288ff7e6f3ca39b5f` |

</details>

<details>
<summary>manuscript_verification — 20 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `manuscript_verification/CITATION_EDITING_TEST_REPORT.md` | 3,691 | `080eb5206704a17d0dba1ac00d17f0ef2df81b5c2297e18501ff423f873866c7` |
| `manuscript_verification/LATEST_MANUSCRIPT_VERIFICATION_REPORT.md` | 3,884 | `323e53ee1b2ebe5e25d25a96b4ec6756852ef7b4f8243cce23affb426ab99fea` |
| `manuscript_verification/MANUSCRIPT_ARTIFACT_MAP.md` | 5,793 | `c9771bd88e8b719d3150e90270972c6d1403850aa0851309cde899c318712677` |
| `manuscript_verification/build_bibliography_and_mapping.py` | 36,496 | `89b6f9452b9120de1f38cc1b305afec2b35a8e4ab13d1b8965cdf5131a809939` |
| `manuscript_verification/build_full_paper.py` | 123,682 | `2785ee5dcd323aef187a557be8a3a116740c9642bfdbe62bcbdbb346fe9d9b13` |
| `manuscript_verification/check_cutoff_leads.py` | 3,026 | `6b07d53ec3e1a050b1edd2ef56c2d73c45f74af515e46356719ed840e9e328cc` |
| `manuscript_verification/check_delay_window.py` | 1,492 | `09d75de38c12f7c5ce636e9aea964c7bc4821cd057bbc50eb7597c5b5a9876b4` |
| `manuscript_verification/check_tables_and_scope.py` | 4,786 | `8d32f989583b0b3981b0b24b2e8b276696e446d630816829e68fd8724dd639de` |
| `manuscript_verification/citation_dynamic_update_test_log.json` | 28,029 | `5b6fa446777210ab81b0abe468a633e616a1538d8d3eb2afa98c412fb79ee0b3` |
| `manuscript_verification/citation_editing_and_reordering_test_log.json` | 28,029 | `5b6fa446777210ab81b0abe468a633e616a1538d8d3eb2afa98c412fb79ee0b3` |
| `manuscript_verification/combine_normal_figs.py` | 475 | `d13a495d7a449e54f84c22b8c3f812c87f9e77100a07e6537091500f0449e9f1` |
| `manuscript_verification/create_automated_citation_docx.py` | 27,099 | `14c8a15b137d5cba857ae5f47f936ad8832a7e3f8e3ffd0a5c094beb322ae159` |
| `manuscript_verification/independent_numeric_review.py` | 6,993 | `649e40f8e4e51604737a13c0bcea302d21de8bddfe1fd3b3e61f5db7b72836e3` |
| `manuscript_verification/r2_text_archive/PUB053_Manuscript_R2.txt` | 23,908 | `2dff531921560c615bc37be6b7ee3914727452434238778d00b60f6c4a12c60a` |
| `manuscript_verification/r2_text_archive/PUB053_Supplement_R2.txt` | 32,998 | `53dddac42a2cc268e670f7d5e67b8039851a34c50e37708a1cc185354d260532` |
| `manuscript_verification/sync_citations_and_references.py` | 14,892 | `f85e3c949d7fad8ffb006bb24db32c4f26294e460bacde8664b895abdab8a111` |
| `manuscript_verification/verify_citations_and_manuscript.py` | 11,231 | `57e3a1fb55badb1da95b5e423728b4f0f4d46c421adcc1e5b5a136379462cd14` |
| `manuscript_verification/verify_revised_manuscript.py` | 15,264 | `0b6d3f1a72377d6fe9d667a2103aab377c5ec3d5cf67cbd6aba0f2b358292710` |
| `manuscript_verification/verify_tables_from_archived_results.py` | 12,054 | `6015b94d637207217aee6da3ec40cac628593596562b5149fb8fa932404cacc4` |
| `manuscript_verification/word_update_export_and_test.py` | 29,627 | `9adc834cf4bcb8adf0bcb9adf45dba6246bd525d20f60521b35011e82db9cb6f` |

</details>

<details>
<summary>references — 8 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `references/CITATION_MAPPING_TABLE.md` | 15,009 | `4d8433cc799e4cd2fbb9c851ca162a8a2c69f30e43efa0d22d7f3524353f7926` |
| `references/KO_MANUSCRIPT_LITERATURE_TABLE.md` | 11,114 | `e7a25d49e4b5336e5fb4320cadc5d868f76da45321bb9a0cd119032acf7dfacf` |
| `references/citation_mapping_table.csv` | 3,624 | `3c6dbacefa25eb1784335c9baf8679d1ff22d581f95d989a15b9504057a907e6` |
| `references/ko_manuscript_candidates.bib` | 1,901 | `116c86e088aa02e07f9c6a7da27cf9135596207a0886e5695dd17e6d8c89df76` |
| `references/pub053_references.bib` | 9,719 | `fb9d9576a96020ca49276fece26d2e2e4e2ea2ffb729a84577b35b1725e3a8b0` |
| `references/pub053_references.json` | 18,739 | `9395a3450304513f47d105e936ccdb82dc5e6e69c84d0c4f158892700bbb85c9` |
| `references/pub053_references.ris` | 8,597 | `492c27e62cfab8f899c48150677eb793682814ff551f83bcacb0961624987260` |
| `references/word_sources.xml` | 27,323 | `5f6dbd1fe41a05fd71b53eb62808d2bd72b667a0029c3b4a6b44e024a44614fd` |

</details>

<details>
<summary>rerun — 2 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `rerun/RERUN_GUIDE_KO.md` | 15,943 | `0afe3961a64fbc990c53ee9fc48e8a2c4e3fed14319ea89c77af68a18d85976b` |
| `rerun/rerun_plan.json` | 9,152 | `86e71d69cc681a3b29d6b4ddd2af526b53e19d1bfdfd7b68e9fcd3750fc57c7d` |

</details>

<details>
<summary>results — 13 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `results/README.md` | 1,973 | `8e70a16c3047fb7a5fac1a2998eaa36482947bd69b008e53c5cb443c37043ecb` |
| `results/component_crossing_timing.csv` | 790 | `61782d6a368964b695c230f78911f00578de3d4151f2ad76b0ef8a99a506f384` |
| `results/cutoff_leads_by_block.csv` | 4,192 | `6a172523e8ab49e8e1eaa0f2f7dbefb850439f87f41205bde523f8f34aa461d0` |
| `results/cutoff_leads_summary.csv` | 513 | `e50bd5299dc6030af66196c366d73297661741640917f9318cceac7839561561` |
| `results/delay_window_check.csv` | 1,958 | `51cc133f0f8c83addaa4d7b5dc1f4ec4ae38cf037b6813bd1cabe217a5c3fdfa` |
| `results/episode_results.csv` | 8,345 | `b9d1715bec1eb5f20a071ba5103a2070dc46eb57047e7264bd7d7524922432b0` |
| `results/normal_persistence.csv` | 2,119 | `387b49d35dde08c0c9a02620208e9122077b0a52f1b0c4b4cb5a8f59ce8e3801` |
| `results/quantile_claim_check.json` | 421 | `3987d8f41f0840c596cc33184b4251e2f530947df034b292dd995843b95b3aff` |
| `results/r2_replay_summary.json` | 3,894 | `dbfce502822fe585da7572dd6136ce58bb5a563993878a14974ba2de3cb089b9` |
| `results/recomputed_vs_archived.csv` | 2,680 | `4ec87ed0d2ed9048ea236aae409507b0f3951cae053e7101c5331fe5b363b400` |
| `results/summary.csv` | 636 | `0784bfb12dbbffb4f024be2820d905122a97810f570bc6c46aa355aa5648eb3a` |
| `results/tables_3_4_5_7_crosscheck.csv` | 6,275 | `0879ee35609855f0aeb68fde17e9008a5c14b496aa7a0032420acc7fae09eee2` |
| `results/tables_and_rounding_summary.json` | 349 | `f6e40318018949cab3fedae6d841252ff7894609ca39dff6280e69ffc442d489` |

</details>

<details>
<summary>results_archived — 31 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `results_archived/README.md` | 1,755 | `7ff793d972e778e832dd0cfa5a3c907ddec54af973bb3d0102bf3a7e6f1b3c78` |
| `results_archived/component_crossing_timing.csv` | 790 | `61782d6a368964b695c230f78911f00578de3d4151f2ad76b0ef8a99a506f384` |
| `results_archived/current_manuscript_verification/README.md` | 1,848 | `c8a0ef0e997d893f0464ec9abc238f4107d463aa1251dc45a8e544b8ffa56c2d` |
| `results_archived/current_manuscript_verification/citation_editing_and_reordering_test_log.json` | 28,029 | `5b6fa446777210ab81b0abe468a633e616a1538d8d3eb2afa98c412fb79ee0b3` |
| `results_archived/current_manuscript_verification/current_citations_and_manuscript_report.json` | 980 | `028c089ba9dd233e871a4be628758ce0b4419f4cb6e9f5b51b6e0b2deced3f71` |
| `results_archived/current_manuscript_verification/current_docx_verification_report.json` | 1,683 | `2ef7c4a6a4fac5875344f26861484953a3cbc9769a919c63c152e6a1c3ed1c1b` |
| `results_archived/current_manuscript_verification/current_manuscript_table_checks.csv` | 5,209 | `4f66a973501c5287f2d2a50cca87a0691a5bd22f1e6d30320b220058d74a0844` |
| `results_archived/cutoff_leads_by_block.csv` | 4,192 | `6a172523e8ab49e8e1eaa0f2f7dbefb850439f87f41205bde523f8f34aa461d0` |
| `results_archived/cutoff_leads_summary.csv` | 513 | `e50bd5299dc6030af66196c366d73297661741640917f9318cceac7839561561` |
| `results_archived/delay_window_check.csv` | 1,958 | `51cc133f0f8c83addaa4d7b5dc1f4ec4ae38cf037b6813bd1cabe217a5c3fdfa` |
| `results_archived/episode_results.csv` | 8,345 | `b9d1715bec1eb5f20a071ba5103a2070dc46eb57047e7264bd7d7524922432b0` |
| `results_archived/normal_persistence.csv` | 2,119 | `387b49d35dde08c0c9a02620208e9122077b0a52f1b0c4b4cb5a8f59ce8e3801` |
| `results_archived/prior_draft_review_ce0e9a0e/QA_FINDINGS.csv` | 8,668 | `b2fa36bc660eeaa19d2668bbd35334f4bd052669b1448086562c353812115512` |
| `results_archived/prior_draft_review_ce0e9a0e/QA_FINDINGS.json` | 11,539 | `f18d3cc839c47a121430c8ae5d5d40960a9a6389bac7b3ece45773b14e09b5fb` |
| `results_archived/prior_draft_review_ce0e9a0e/README.md` | 832 | `6fe0f8eb18b082efdcd0af485b231e4a374e1f28c20f7a77467a7b2febc03889` |
| `results_archived/prior_draft_review_ce0e9a0e/REFERENCE_AUDIT.csv` | 9,787 | `427d77e094283bbf74d7429d02a2e19e24e6dd436b83906bad3a739509915153` |
| `results_archived/prior_draft_review_ce0e9a0e/manuscript_table_checks.csv` | 904 | `524db0b15ac720423bcc1a6170713ae77d1cbcb421da71505411a4f28d594098` |
| `results_archived/prior_draft_review_ce0e9a0e/review_execution_summary.json` | 3,830 | `d65ef243104021db2f68e8382fa3ceabea3b5ce2852d0303a0af81dcfb211651` |
| `results_archived/prior_draft_review_ce0e9a0e/review_manifest.json` | 4,370 | `15e889ef31d5be5243e85f93f91dce8195980e4d8bc9b28a0bd4da31512461d4` |
| `results_archived/quantile_claim_check.json` | 421 | `3987d8f41f0840c596cc33184b4251e2f530947df034b292dd995843b95b3aff` |
| `results_archived/r2_replay_summary.json` | 3,894 | `dbfce502822fe585da7572dd6136ce58bb5a563993878a14974ba2de3cb089b9` |
| `results_archived/recomputed_vs_archived.csv` | 2,680 | `4ec87ed0d2ed9048ea236aae409507b0f3951cae053e7101c5331fe5b363b400` |
| `results_archived/reconstructed_inputs/README.md` | 1,261 | `acde11fb0071a45137d927a208ad3f938fa99fedc527bc305ddf410e727d4f32` |
| `results_archived/reconstructed_inputs/block_design_table3_reconstructed.json` | 3,575 | `7a2ece172025984136ba8eae015ab37595abdb9b71cf0e406f06cdf73992796c` |
| `results_archived/reconstructed_inputs/episode_event_timings_table7_reconstructed.json` | 5,152 | `505c7d85b868ba62d1a67f4ffe8a57c7e275ea5f32cab5834ffad5e69f7a9bb5` |
| `results_archived/reconstructed_inputs/ewls_fit_table4_reconstructed.json` | 2,192 | `2e34a2c532e6eee69e1abf5c69906af3add0f2f6fc8ce230d790d6ece46c308c` |
| `results_archived/reconstructed_inputs/plant_parameters_table1_table2_from_source.json` | 1,871 | `f1635b78ffc094e57f6ad9adcd679751a24281ce5076a4a2cbe8a39132d407f6` |
| `results_archived/reconstructed_inputs/threshold_candidates_table5_reconstructed.json` | 3,723 | `29ad01c048dd80db1b6f44edd21ab093348df2d9e1378406afcf82fcc1093e20` |
| `results_archived/summary.csv` | 636 | `0784bfb12dbbffb4f024be2820d905122a97810f570bc6c46aa355aa5648eb3a` |
| `results_archived/tables_3_4_5_7_crosscheck.csv` | 6,275 | `0879ee35609855f0aeb68fde17e9008a5c14b496aa7a0032420acc7fae09eee2` |
| `results_archived/tables_and_rounding_summary.json` | 349 | `f6e40318018949cab3fedae6d841252ff7894609ca39dff6280e69ffc442d489` |

</details>

<details>
<summary>results_posthoc_r2 — 6 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `results_posthoc_r2/README.md` | 2,769 | `e1c6f6f25659fccb04c30f42ec7594cb07c02ec6e4565b3b53c59d4d4b8a6812` |
| `results_posthoc_r2/base_command_group_stats.csv` | 1,726 | `a888f4eaf6852925a1409f34ef1d97d88632b5240c822ae221db7c1bf2f438f6` |
| `results_posthoc_r2/definitions_and_units.json` | 1,239 | `dac75e11a0db1732bddc2304c8b15aa3197b995bcaece357d89b210341bca334` |
| `results_posthoc_r2/normal_alarm_counts_by_split.csv` | 1,590 | `d5c4d6c571ef1853f0f78a97e8e3d1254170b382ee88fb7edc56dc9f0e139101` |
| `results_posthoc_r2/policy_first_alarms_by_block.csv` | 3,690 | `a73692c58f45b5a4e39e781e6782d8c6b0ff9603c5a209dc43f0bbacea472023` |
| `results_posthoc_r2/policy_summary.csv` | 655 | `4a93fd2215ac08ccc6342697f4ce5b7e29a1991eed9c9c47d933868d3a8a287b` |

</details>

<details>
<summary>simulator_source — 161 files</summary>

| Path | Bytes | SHA-256 |
|---|---:|---|
| `simulator_source/LICENSE` | 1,097 | `5ddb8abfab962105d25a7883a62f36d21e92d0698c97721b2d2cc90f3e332ce5` |
| `simulator_source/README.md` | 14,525 | `cabe7255ddd71fd887f0b73d730b9d509929ee135176156b169c4084cdfad74e` |
| `simulator_source/configs/ab4_marine_aux.yaml` | 4,503 | `2c6c330289008b27a3fc6cc3434900cb5642ee661241d4ff70a360ef1c6491df` |
| `simulator_source/configs/base.yaml` | 5,376 | `3b0fc3c4d539bcf4e076ced8978a232b5759ff051f4a2ea7b73732584771fd08` |
| `simulator_source/configs/base_fmpy.yaml` | 3,720 | `1687b919e165770c5f5e929029b36c16c9ef14b7cb7cc9818cf96e1009f8a445` |
| `simulator_source/configs/base_fmpy_model_exchange.yaml` | 3,215 | `c1a8436c4681f878acd0986fd747fb91c686a0cf08f8329c7e7d5f0eb44a7ddc` |
| `simulator_source/configs/base_fmpy_template.yaml` | 5,398 | `919ec90e7a33f1b7d660a40794de24b10f45215de85516f668df30726ef06128` |
| `simulator_source/configs/dummy_fmpy.yaml` | 3,199 | `7b8e4cafacc68b2c37e78d3f8adb2e2749aa9acc614bced3e8aa84a29fb8bdc8` |
| `simulator_source/configs/faults/burner_deg.yaml` | 171 | `4b129180f924dd89d9b384aba9e3f05c519266fd2fa735c39fc7bab76ffb1296` |
| `simulator_source/configs/faults/fouling.yaml` | 164 | `cb38748c39f03394f4151cd780bd6e16d4dd579ae87fdfd4143397fcd8ad62bc` |
| `simulator_source/configs/faults/pump_wear.yaml` | 145 | `d2382fe2c9039697868ccdf55602c7815e8b2ab471fce31652d897492d1e5bfa` |
| `simulator_source/configs/faults/sensor_drift.yaml` | 180 | `8aab14ad644f4b584d6d8c79b34ba2f3e01c8fd345eef2b06099f3ee3c8a07d9` |
| `simulator_source/configs/faults/tube_leak.yaml` | 162 | `2c495a191d9ce82d3b66a64d1e441918291abe50021645d6114320ca55aaaf05` |
| `simulator_source/configs/faults/valve_stiction.yaml` | 175 | `5668ca6c4e930435302315534169c766cf1d88e903c047dc04488c1f293c73b3` |
| `simulator_source/configs/governance_policy.yaml` | 644 | `96883484dd1c3aa4054f8629263662f98e56977fbd59914a90cb74d0426df62f` |
| `simulator_source/configs/local_pipeline.yaml` | 3,475 | `5f7be0a93170cafd74736411026db2ca15399b3a52766bf902a72fb32be722a5` |
| `simulator_source/configs/local_pipeline_step_tests.yaml` | 3,050 | `9f07a2ea63cfdd27ec835d7475f984ad1461bf2522a1b01c5386d80e800b223d` |
| `simulator_source/configs/scenarios/load_follow.yaml` | 113 | `b0d50fbcd2c933111290febf0f76cbec9f0b156f6d9cc10d4bb44175a980c5c5` |
| `simulator_source/configs/scenarios/step_tests.yaml` | 237 | `ed6f6c1c59621af93a674564bac18bc39edcb57d29a7e99770722c75e9352120` |
| `simulator_source/docs/phase_a_design.md` | 35,975 | `a1e7efbdc5c33972a29f06573bbb10a1c4cf1fd542cd22483166ff682c091c8c` |
| `simulator_source/docs/spec_boiler_pdm_sim.md` | 17,852 | `a65857c997a236194baed1121367cf8ab9d220cddfe0db2e57f59de6c129447f` |
| `simulator_source/pyproject.toml` | 1,222 | `b19b181bb65a7cab2731c38af926fc1ae1287bf8db383eabe312a790d4659313` |
| `simulator_source/src/boiler_pdm_sim/__init__.py` | 207 | `2e8f68fe8730c6dd30963a97e07bbb86759cdd53c55601f23588c7e402d56ca4` |
| `simulator_source/src/boiler_pdm_sim/calibration/__init__.py` | 486 | `c6f8ecb88bdeaa77ed405ac4485eb29a6de981ce98eaf3319ce44a91001ffdd2` |
| `simulator_source/src/boiler_pdm_sim/calibration/baseline.py` | 210 | `01df609f6ebb5810654df38ddf9473f0d63b425349a773381496fb68146991a4` |
| `simulator_source/src/boiler_pdm_sim/calibration/identify.py` | 226 | `489b9d298f57d789d469a224ac7099ba42c077d698b2387a97b2c5b18eff7dc5` |
| `simulator_source/src/boiler_pdm_sim/calibration/sensitivity.py` | 246 | `f8dde5f477ae290d65e3b866dbcfea589d653f7d6ae633af79ca62990f3f0ea8` |
| `simulator_source/src/boiler_pdm_sim/cli/main.py` | 986 | `0b3fbbf7b0d554495d25f7e3d543ac31ed06f02d7ff1aa5ab775c6f3a4b9ea36` |
| `simulator_source/src/boiler_pdm_sim/control/__init__.py` | 304 | `646a816fc6d7f91d115f9089d0403b06ebcb513db13502c02d026d0dda899d6d` |
| `simulator_source/src/boiler_pdm_sim/control/loops.py` | 3,136 | `87fca53b0099024a19d880e187668d4029e1c2a06483b1aa943b315c0905aa14` |
| `simulator_source/src/boiler_pdm_sim/control/pid.py` | 5,780 | `ba9b8e7b378008b2e96fb29d8cd7abf42de880c88411d1b48df4173588183ca1` |
| `simulator_source/src/boiler_pdm_sim/control/three_element.py` | 21,392 | `2820d2cd7b6f596dda12766601fcadf34cc720f27c23c51ceb704121daf2d4d5` |
| `simulator_source/src/boiler_pdm_sim/core/__init__.py` | 172 | `8f2a0845fdead47a050dd144fccf41783de199d746fa34111ef48c55926a6fde` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/__init__.py` | 413 | `857d7e6bccb494e04378a8c87e957df8e60a50d95b3fa336f0125b4e8f2c7382` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/backend.py` | 15,749 | `a3c5138aa271560cb2bbf842989fc38a6aa51542ba00f1a7e0d9e5d259b71ccd` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/drum_model.py` | 9,372 | `9bad1fb0764dcd9f82d6aea817281b7d0b4e7e3ee598b55ce011b44bf8f86bd0` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/feedwater.py` | 3,482 | `81c1134f168c75c776728a10183437f0988eb53bde5106f8ac196e8459d594d7` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/furnace.py` | 8,929 | `78436839e24e768188fd7ceffe48c185109c84ff48d576c5581102881e40cef1` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/geometry.py` | 3,037 | `a0d0bf53d2451ffc18a4a20868ee7c522f5ba69e247ee071de2facc0e92b3640` |
| `simulator_source/src/boiler_pdm_sim/core/ab4/steam_line.py` | 3,337 | `49d8f6001c191f2130d38205eaa67e2db913976e8493d7ca99016b0a4f0d1e3b` |
| `simulator_source/src/boiler_pdm_sim/core/backend_factory.py` | 1,008 | `ddbd0edbe7f3360e3fc9ee79959078bc7d51cb89c503082926430c0c83079f3a` |
| `simulator_source/src/boiler_pdm_sim/core/backend_protocol.py` | 11,746 | `23eff114b0f3cc8a6ba5fd0235a19775ab0832c673dd143d010e3b5ff766000c` |
| `simulator_source/src/boiler_pdm_sim/core/boiler_system.py` | 32,641 | `269f58779c8135567409fe01020b10bdc3e606f11529022be326a895ee6cab97` |
| `simulator_source/src/boiler_pdm_sim/core/components/__init__.py` | 71 | `f5363c62b36ac457b9c7356e51f0095ba0d91bd77db48e026b4bb876cf2b9313` |
| `simulator_source/src/boiler_pdm_sim/core/components/combustion.py` | 214 | `c83b95b29655f109f28d7298d6b25c7321a15c15a3ebb05908a9ad0f4da6a07e` |
| `simulator_source/src/boiler_pdm_sim/core/components/drum.py` | 1,608 | `579442a17eb11a2636a52cff0789caa42ba689d9274b4bbd60ef1e5b8ec94c10` |
| `simulator_source/src/boiler_pdm_sim/core/components/economizer.py` | 1,256 | `37e202eb9d97156e9c1ea750e53397144e455749179ed1a1371053185897b3fc` |
| `simulator_source/src/boiler_pdm_sim/core/components/evaporator.py` | 249 | `2ebef520636b0ce2957c8c4a3c2021d791e2f322012065fdacb4e2c814d8da86` |
| `simulator_source/src/boiler_pdm_sim/core/components/pump.py` | 212 | `87e2b24bc3dc609de170a70709a607313015d8a811db1e935af0c0ac8e4bfc8d` |
| `simulator_source/src/boiler_pdm_sim/core/components/superheater.py` | 830 | `af8aa3b20572d6a609e4b644c93a68843cb260ff0ddecdcd69b351747268f1ab` |
| `simulator_source/src/boiler_pdm_sim/core/components/valves.py` | 806 | `a3d916a0623312e8bf4f491d1b34a5ad8ba6a5ea46f26c0a6c28d6cbb6b09b50` |
| `simulator_source/src/boiler_pdm_sim/core/fmu_adapter.py` | 36,951 | `972f74ddc3586151e4c123533071514de2910245a6fb5909178b8fbffc0d8f65` |
| `simulator_source/src/boiler_pdm_sim/core/media.py` | 5,984 | `28426de19fd6f1b1d7d5c58e6e728c11755751a8d8eb367d41a82de846682ad0` |
| `simulator_source/src/boiler_pdm_sim/core/solver.py` | 3,621 | `22bcd4e933cd20479bd8508de0d1c3b3ea621729a0b2586ef9d589e34158a3ab` |
| `simulator_source/src/boiler_pdm_sim/core/state.py` | 1,040 | `3871647f1e14535465cd59055606b119fc41cdc57e9e051de996d526283abd0e` |
| `simulator_source/src/boiler_pdm_sim/core/thermo/__init__.py` | 203 | `81548fc0533e246f36184657fd5569d88012d406e077656cb14bbb4f9c263350` |
| `simulator_source/src/boiler_pdm_sim/core/thermo/if97.py` | 197 | `dd55c41f344b99e75c7e558547d0cfe4d65cc9a2bb94803461caf767e1ba5f67` |
| `simulator_source/src/boiler_pdm_sim/core/thermo/steam_props.py` | 291 | `05b6a81528438caa5d97a95aa52a1bc5631f7373b3749b16456f5286880f013c` |
| `simulator_source/src/boiler_pdm_sim/dataset/__init__.py` | 46 | `77c1db25f876cb285bca9f01014dded90bbed9ee20a82bc795666be657c26fec` |
| `simulator_source/src/boiler_pdm_sim/dataset/generator.py` | 290 | `8aa2dff39c8879ba2b911fb674283979b0fc1cc61a5c26751bc314a407a58eb3` |
| `simulator_source/src/boiler_pdm_sim/dataset/labeling.py` | 831 | `a4a4e1f1b45b08d5539f8409a9a65034b9d9ae70d71a1c39065cfd87e84458a1` |
| `simulator_source/src/boiler_pdm_sim/dataset/splits.py` | 366 | `15ad350ae750b3010db6e50deaf4b4467ec1cc89f736625d8a9c828158f2ea74` |
| `simulator_source/src/boiler_pdm_sim/dataset/writer.py` | 10,618 | `e751cc46d3cc96e60a6ae1918a2d94a6010f8d8fb5338b4f4072c5d1e5b30067` |
| `simulator_source/src/boiler_pdm_sim/degradation/__init__.py` | 34 | `a870086c45855bb82afd0fcdb565e39fc2b37c4e5e5e2b961eea3f1e2dbbb984` |
| `simulator_source/src/boiler_pdm_sim/degradation/base.py` | 291 | `e064ffb1ea6c7c6c39c9c963d14dfa88edb7120cd688da203214a272da4bd536` |
| `simulator_source/src/boiler_pdm_sim/degradation/burner_deg.py` | 786 | `bdef2e30efda12c3b5d75cd6935bfc420f7bcec97b7c5da0d450b5d2efa3570c` |
| `simulator_source/src/boiler_pdm_sim/degradation/fouling.py` | 1,992 | `af6f0618d5b24f678ce2f321ce2cae19017477ca99ff9c762bbcb2097ea709df` |
| `simulator_source/src/boiler_pdm_sim/degradation/pump_wear.py` | 483 | `291d9ab0e2ee37432a9a7d45a891be51f4bc3202010270a73e3d9f18778a6632` |
| `simulator_source/src/boiler_pdm_sim/degradation/scheduler.py` | 17,492 | `64e6f3b7c987cfd6df3f1064d0c523e8295a594acc950cabc78ec38a237a6c84` |
| `simulator_source/src/boiler_pdm_sim/degradation/sensor_faults.py` | 1,801 | `3edce2d2e8bb737f072b8a977229361618e9e11379f416a33a04657961f29de7` |
| `simulator_source/src/boiler_pdm_sim/degradation/tube_leak.py` | 289 | `2d3dc38fa1c987e44e1ef06d4e116f8d68079677a05ebbcb319b54a45aabdf79` |
| `simulator_source/src/boiler_pdm_sim/degradation/valve_stiction.py` | 372 | `2fea504d1236c5899bb79be306382ee306ecb42d8d8be788918e4c437b2ceb36` |
| `simulator_source/src/boiler_pdm_sim/interface/fmu.py` | 1,144 | `5fea2326cd51f9c0334410e62a7311e6017f89e3ceb81ac00e742e04d0790449` |
| `simulator_source/src/boiler_pdm_sim/pipeline/__init__.py` | 70 | `2fe71c3bfa291a110900d456a3b7a8686d3a183308287d662fda776f703d6b29` |
| `simulator_source/src/boiler_pdm_sim/pipeline/calibration.py` | 12,258 | `42632ae67f5802ad773adb12e494e3198775aee8426c5668ff955a09a7226eda` |
| `simulator_source/src/boiler_pdm_sim/pipeline/config_types.py` | 13,973 | `1f162fb76a270a5995e82d43721dc838f72002fdda8fd02e62a54959a7e80284` |
| `simulator_source/src/boiler_pdm_sim/pipeline/governance.py` | 11,916 | `0cace88a2cac5c6a4d3e80ae8234908e9e807e85532f4e0906e47c8679e2c04d` |
| `simulator_source/src/boiler_pdm_sim/pipeline/performance.py` | 6,066 | `8f246f449fe5d84ffb8814dd5ed2e0160d85cda4a8be119c0a8143cb73c75441` |
| `simulator_source/src/boiler_pdm_sim/pipeline/postprocess.py` | 5,574 | `287ccb066d5d84df459f2a69ed4af7dc972a28fa4e61c4e650ec6135d07ed475` |
| `simulator_source/src/boiler_pdm_sim/pipeline/run_to_file.py` | 7,777 | `18c3a83b1ac740ad291a2a2172bbe7e87d3abe80b6010b98afb1e925d08e5489` |
| `simulator_source/src/boiler_pdm_sim/pipeline/runtime.py` | 6,567 | `c1852e22d965b4a340b88e20d7bc2b53925c105e1698edc72be76b6ddc1bd3ac` |
| `simulator_source/src/boiler_pdm_sim/pipeline/step_loop.py` | 15,136 | `f32200e2dad06d36e79fd8c03525636c0f8254cd341068cc457064b60b4b25a4` |
| `simulator_source/src/boiler_pdm_sim/props/__init__.py` | 915 | `3059f85147d407255259d17f9474e0c22a117ff5d698838805e5d1914f975a30` |
| `simulator_source/src/boiler_pdm_sim/props/fuels.py` | 2,063 | `9f8a61995b24d9a7b1ac075ea0c087380d1a0048b02a0cdde6e668b3c3afa91f` |
| `simulator_source/src/boiler_pdm_sim/props/gas.py` | 3,919 | `9d29cea4668695236d0b0e407ee814f4e1e5a3eaacf127a2862bf37f192e17bf` |
| `simulator_source/src/boiler_pdm_sim/props/if97.py` | 5,734 | `a6e58169036d6d93c342ff2fd17406aac6a3b96f9eccb47daf00d1566f746fb3` |
| `simulator_source/src/boiler_pdm_sim/research/__init__.py` | 806 | `dba4cd353f7c5e1bde1847a2fb50cb91f110f060d2d9698ee9dfeaab5e17b031` |
| `simulator_source/src/boiler_pdm_sim/research/baseline.py` | 3,183 | `98e027d954dabb7c9e991ec933b524fcecdb986c7593790640c5a305a7953709` |
| `simulator_source/src/boiler_pdm_sim/research/benchmark.py` | 1,781 | `0039468512b27ff2f578fc7bb057309063d771bbe3e125cab64f9fed293b9656` |
| `simulator_source/src/boiler_pdm_sim/research/calibration.py` | 3,206 | `58726a7f56bd97953dc6b6072a6077cd9dddbc2e10b5f79c1a377829fc19e921` |
| `simulator_source/src/boiler_pdm_sim/research/features.py` | 1,598 | `728cf667caf8f3c1697bf93181f7c140165d7ed7ba45b7d0c4f8e467f3d74bc7` |
| `simulator_source/src/boiler_pdm_sim/research/identifiability.py` | 3,789 | `acac480ee2cbeb294fec0677ad3939c34b5be0103f4418a1a5de582e5f8871f4` |
| `simulator_source/src/boiler_pdm_sim/research/sensitivity.py` | 3,495 | `8051c79177a0d5d1c38bd3c72242b566f096bec66704d969c4ed2a659b39cd0c` |
| `simulator_source/src/boiler_pdm_sim/safety/__init__.py` | 1,658 | `ec7b449eb9a780f0080ef5c8b85a3afb5562f4383e94f956cdb61d235587840c` |
| `simulator_source/src/boiler_pdm_sim/safety/alarms.py` | 3,627 | `06e58f303d28df089506eb4bfe11dfc42d1f8edaa9e0b72e3e11e3d19c59e8a2` |
| `simulator_source/src/boiler_pdm_sim/safety/trips.py` | 4,249 | `bdb7addb15bcc53d08f9543516258450af4bb53bcab78a72f5af4f0aa67d83df` |
| `simulator_source/src/boiler_pdm_sim/scenarios/__init__.py` | 39 | `b035546efbede42740f56854297b884ac403d31344326e57f2e86322b8f3eef1` |
| `simulator_source/src/boiler_pdm_sim/scenarios/profile.py` | 4,157 | `e2b0beb2d0d68e39be34659d49a7b1a9d68e90241140d4b5767ce739d89b8352` |
| `simulator_source/src/boiler_pdm_sim/scenarios/randomization.py` | 3,776 | `8b59c93249cf6fc6cf710d0c3d455f9b9c2b5b8eca5d77ef53a908104f3c7457` |
| `simulator_source/src/boiler_pdm_sim/scenarios/scenario.py` | 573 | `74da5b68ece01a4e844bdbfcd4ab6a81c697ac795f44c831f6dfa3423b9a98ad` |
| `simulator_source/src/boiler_pdm_sim/schema.py` | 14,101 | `bb7d69912c50bf5a9d4c0d8aaa25487a90fad3bcc6bd367a26c13f3772885734` |
| `simulator_source/src/boiler_pdm_sim/sensors/__init__.py` | 210 | `e9adaa98416e332d3dde8c957fa9a5a79ccce8039fff46a02a4bfa3ce69ac210` |
| `simulator_source/src/boiler_pdm_sim/sensors/conditioner.py` | 7,438 | `efa054c0e3fb6950e6aa668bb8f2af0a4373c4a9ad689a0b48ea1ddcc64bfc7d` |
| `simulator_source/src/boiler_pdm_sim/sensors/dropout.py` | 161 | `992471acae56479ee4ae6a66b9c3af2c390e105658d23b4b74364a6aa375c63c` |
| `simulator_source/src/boiler_pdm_sim/sensors/drum_level_dp.py` | 8,570 | `ecd3011961b1b0e37f3f61add31f47b915e60d26cc5e70d7af1e6beafa21f2fa` |
| `simulator_source/src/boiler_pdm_sim/sensors/noise.py` | 177 | `18ac1f7cb2c5e021142af34e209780bde3a1a6e896dbd4440d048341c26a4b7a` |
| `simulator_source/src/boiler_pdm_sim/sensors/sensor_model.py` | 13,058 | `b29002dc54f9c5c8e1e1b16f87316021d49acdc5e8f6ed41a374266a2ed05ad0` |
| `simulator_source/src/boiler_pdm_sim/simulator.py` | 50,121 | `51433e13f3b1af0dc48fe742dfff4725aba6bdf9cb41a6f647baedfe3257c42b` |
| `simulator_source/src/boiler_pdm_sim/validation/__init__.py` | 697 | `52a7f932a46a27695f935b3aad4ce7bf02ef4bf502d0aef3a39d72e03d1f092a` |
| `simulator_source/src/boiler_pdm_sim/validation/control_mode_transition.py` | 1,068 | `0cb2b06b770068477d71adc63588b51cdaba244ea7a9693348105da34869b49e` |
| `simulator_source/src/boiler_pdm_sim/validation/fault_observability.py` | 1,347 | `8702aa1debfb8743f6f8eabcad9d17f90ab151d82cb23b2d9952672ab29e846d` |
| `simulator_source/src/boiler_pdm_sim/validation/invariants.py` | 307 | `c28e5d9e1dffdcc96cc44b0dc89f707e5878ebf76517fbb61bd2696fd19aa5ea` |
| `simulator_source/src/boiler_pdm_sim/validation/level_instrumentation.py` | 1,457 | `3889dcee833c1353ca7b221d4388c923267e9c7205d4047af0ea88dc80bc66a9` |
| `simulator_source/src/boiler_pdm_sim/validation/phase6.py` | 5,239 | `17a4c1e7620e67429968aac816f7a98d4bad69ffa04033ab7c1339348d622d41` |
| `simulator_source/src/boiler_pdm_sim/validation/regression.py` | 6,647 | `cf7ccbd8776009f2feb1e0b457786f15c586558f8f8d267a854f1019fed0e599` |
| `simulator_source/src/boiler_pdm_sim/validation/steady_state_map.py` | 1,744 | `25fe213600bca67e8c908fa060e3a38c377c508a6d575dbcc20269269ca2b4dc` |
| `simulator_source/src/boiler_pdm_sim/validation/step_response.py` | 8,349 | `48c238c5fe51a244dd6ceeab48fe143b73685bc7cddfbfe19d2633540b4c8ed2` |
| `simulator_source/tests/fixtures/dummy_boiler_fmu.py` | 7,280 | `e337ca40c6ed923cb3a1d727becb3c9a0c3d30df4984ac210f21069e47b74bf7` |
| `simulator_source/tests/test_ab4_24h_gate.py` | 3,081 | `3d81471eb395e016f13659180fa342215786e5ad15ac04fec94a5da18ff8a201` |
| `simulator_source/tests/test_ab4_anchoring.py` | 3,812 | `cab14965d584e65afb75885532e52622441e761d1063359854b0617011369592` |
| `simulator_source/tests/test_ab4_backend.py` | 6,208 | `6095f48e6b169924c5bab60fac136e3bcad75e46c4c40319a3e21ad6f871f886` |
| `simulator_source/tests/test_ab4_cross_model.py` | 3,066 | `32ea5fafbba3e2c779bfb08e948a5360fe2181a2dd835330979d2ace8eee4f1a` |
| `simulator_source/tests/test_ab4_drum_model.py` | 5,214 | `24cf2e24a22f3ce00d83f1ef21a7241e5c924fe64db89cde19a270257f1c9deb` |
| `simulator_source/tests/test_ab4_furnace.py` | 3,417 | `b6c63dace9d93cbc16bc8a28d909b83e7d66cb687550f3fbae41d738e55a45a3` |
| `simulator_source/tests/test_ab4_geometry.py` | 2,673 | `3933e6f1e75cfb4f172cdfb0ce19c8ad9c68068665de4974046bfc3b64a64844` |
| `simulator_source/tests/test_ab4_lines.py` | 4,581 | `0e513dc63d6ea3e08d15062f9f460eb5ebb6d124b534fe9f7cea2a6478cd30be` |
| `simulator_source/tests/test_ab4_obs_closed_loop.py` | 3,070 | `43c2f97bb2d283758b3403f90521d5bccb29ba041a76f719718581b631bbd1af` |
| `simulator_source/tests/test_ab4_pipeline.py` | 2,905 | `ccdba4a391f7d7d1374e2934cea8ed4c188477a90a5f4e47808378418a2fe1b5` |
| `simulator_source/tests/test_backend_protocol.py` | 10,389 | `2450f6c5e43f6d0a1c60879aa1dd678fea28420da617e069443077a2225e72cb` |
| `simulator_source/tests/test_compatibility_modules.py` | 2,482 | `bc1d80630a949a17634d0fbb86d990e1bcc132542dc045fd714f73e8accce375` |
| `simulator_source/tests/test_control_mode_transition.py` | 1,455 | `09b0e88df66aa75314b9f803333f606975eddf6bdbddbb861309be446c321772` |
| `simulator_source/tests/test_core_fmu_parity.py` | 5,066 | `3f4dba57ec241eb1d5ea45d65385af436426f7b761b9229d133f86deb831ed09` |
| `simulator_source/tests/test_dae_closure.py` | 2,588 | `6eb533ae2bd82438ed0cdb7c7e0427c31d830165c031bb807dd1b1e39b38384b` |
| `simulator_source/tests/test_fault_injection.py` | 1,579 | `2c7eddf25550a2d42308010aa927937e654b27770cf3c883f17ce6ca8fa1469c` |
| `simulator_source/tests/test_fault_observability.py` | 837 | `06ee71a12a05022b4e513a6c16fd45225f78d4979aec1986c944143d50d6e9f6` |
| `simulator_source/tests/test_fix_candidate_regressions.py` | 7,805 | `b7d3860209a0c2734d5bf6edf717d1be5ed102ddbb437d6df58b8ffc0b0784a1` |
| `simulator_source/tests/test_fix_candidate_review2.py` | 9,572 | `de27af39f61c121160bb331f469858b3648e3b5bfa559225e05e72f8e0c8d578` |
| `simulator_source/tests/test_fix_candidate_review3.py` | 3,514 | `f3f2a8897f943f2a2bedc1bc3199c8c3b883227820546a1c56d5374ee88766fb` |
| `simulator_source/tests/test_fix_candidate_transfer.py` | 3,135 | `034e8d7647d7beeecc5adce62dda16c9bf3ce7806f2d308a291174653b086989` |
| `simulator_source/tests/test_fmu_contract.py` | 4,594 | `ea9ffc794541e7540618a17802bce4876c61a1c7dff059d0bb53cb34bb1d43d2` |
| `simulator_source/tests/test_fmu_e2e.py` | 7,210 | `54b4b713cd18db1870efcb3d43b5d074acfc67cf0f979cf7883226c5a3a8c608` |
| `simulator_source/tests/test_governance_and_calibration_contracts.py` | 6,639 | `328af97eb2648d0a4a68cd9c9eaacc36c13c23ef36d373a202c672725631fe35` |
| `simulator_source/tests/test_governance_policy_contracts.py` | 2,883 | `f2049b1d7c7b2bd891d82c1c9f1bf601763a1cdcadf4545ab8ea412f4400ef85` |
| `simulator_source/tests/test_identifiability_contracts.py` | 2,481 | `8c539d2e1db23791ef1560bd08e806a5eedc0481824d5cf2ad4ad5b8d04abf99` |
| `simulator_source/tests/test_label_and_bottleneck_contracts.py` | 3,356 | `89dd9334759ff363cc3b9d98b29583e9c7662e793ee7137e16b2c23189754dde` |
| `simulator_source/tests/test_level_instrumentation.py` | 3,428 | `7f84e9f3580eef33c05af4f38eaf8864ffcb39395cca1b83bb2c94e9469f5b0c` |
| `simulator_source/tests/test_manifest_integrity.py` | 3,091 | `ee00118da2b4b8a7675fc9bf9689a1b6179b0c139c9d14b729acf28e03290bb8` |
| `simulator_source/tests/test_mass_energy_balance.py` | 1,196 | `63618125d0e5e877b48c50e48b3d8a8ad8fd0ac25259fbac20fb5f3ac7d4eafc` |
| `simulator_source/tests/test_multirate_and_process_safety.py` | 2,614 | `d6c0eca73ad059ef15d06a06e33c67d7c9e88fd2faae52d856f338439dad6e32` |
| `simulator_source/tests/test_pipeline_contracts.py` | 8,963 | `ec28235bce065700cbe847f59c06047bd2d4467b380230b28bdaf50ed81906ab` |
| `simulator_source/tests/test_props_fuels_gas.py` | 2,489 | `1635a46ee7870774ea6c957ffda3ac1935564f717dba50509953243abf5af8ef` |
| `simulator_source/tests/test_props_if97.py` | 4,466 | `943b842f688fe1b6fcd0b70ce7c711450f34085f87a19a3f90375bf5427d0619` |
| `simulator_source/tests/test_real_fmu_e2e.py` | 4,122 | `c54d3736fed272ff2dd305ef2d19e00e8a454be133266280b4fb661a049c8a6b` |
| `simulator_source/tests/test_real_fmu_parity.py` | 4,175 | `14af86b135e27ff3a14c8cbbdd35e9a35717f7f545d541d934b3f9c4c3a6ef7a` |
| `simulator_source/tests/test_reproducibility.py` | 535 | `567b9b547919169e83743e027f131738963baffb0f1365e9172c197c29e917ef` |
| `simulator_source/tests/test_safety_hard_stop.py` | 2,394 | `364522f951db38c14dcf05dfb1b19ee4e9978b95ba0f9bd0223c0b8f002cdc0b` |
| `simulator_source/tests/test_schema_event_grammar.py` | 1,263 | `2d99066f38d2d070878efbd691d63ef8627ac29b139afa2add04cab093b7f2bd` |
| `simulator_source/tests/test_shrink_swell.py` | 1,384 | `57ea3299c542ff17976e2ed62dae2ace516fd5d1ed0f5c13fc3e7390257d933e` |
| `simulator_source/tests/test_simulator_run_to_file_smoke.py` | 2,890 | `1363ff15d4c5a7a4e34b994bf6c82af96c44eab311c8d2efda4b0ecf7e5fd2c9` |
| `simulator_source/tests/test_validation_battery.py` | 2,777 | `7e3fee7695f3869f718e1786dbec26b276ff870b07c149da2ee4cc60f3206e23` |
| `simulator_source/tests/test_workspace_structure.py` | 379 | `960714c1f1b3f7c8526d140dce9adac637114f2cd3a075c52f07d2ac2efa4770` |

</details>
