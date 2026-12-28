---
title: pyarrow licence and latest PyPI release
created: 2026-12-27
status: final
depth: quick
tags: [python, data]
topic: python/packaging
related: []
question: What licence is pyarrow released under, and what is its latest release on PyPI, with the date?
---

# pyarrow licence and latest PyPI release

## Bottom line

pyarrow is released under the Apache License 2.0 (`Apache-2.0`). The latest stable version on PyPI is 27.0.0, uploaded on 2026-12-21. It ships `LICENSE.txt` and `NOTICE.txt`, which record third-party code under other terms, including BSD, MIT and Boost licences. Confidence is high for the licence and release; I did not audit what is compiled into the binary wheels.

## The question

Which licence covers the `pyarrow` package, and what is the newest non-pre-release version on PyPI and its upload date, as of 2026-12-27?

## Findings

- PyPI's metadata for 27.0.0 gives `license_expression` as `Apache-2.0`, leaves the older `license` field empty, and lists `LICENSE.txt` and `NOTICE.txt` as licence files [1]. The package's `pyproject.toml` at the release tag declares the same [2], and GitHub identifies the repository licence as Apache-2.0 [3].
- PyPI's current version is 27.0.0 [4]. Its files were uploaded on 2026-12-21, from 09:57 UTC (first wheel listed) to 10:02 UTC (source archive); the files checked were not yanked (withdrawn) [1].
- After the Apache text, `LICENSE.txt` has notices for included code. Examples are Chromium-derived code (Apache 2.0 or 3-clause BSD), NumPy and Go (BSD-style), Boost (Boost Software License 1.0) and Howard Hinnant's date library (MIT) [5]. This is not a full list.
- `NOTICE.txt` credits further projects, among them SFrame (BSD 3-clause), DyND (BSD 2-clause), LLVM (University of Illinois licence) and mman-win32 (MIT) [6]. Both files cover Apache Arrow as a whole, so some entries may not apply to the Python package *(inferred)*.
- If you redistribute pyarrow, for example inside a product, keep both files with it. Apache 2.0 requires passing on a copy of the licence; if you distribute a derivative work, it also requires the relevant `NOTICE` attributions [5].

## Sources

Checked on 2026-12-27.

1. [PyPI JSON for pyarrow 27.0.0](https://pypi.org/pypi/pyarrow/27.0.0/json) (via WebFetch), release dated 2026-12-21: `license_expression` Apache-2.0, `license` null, `license_files`, upload times 2026-12-21T09:57:24Z and 10:02:01Z, `yanked` false.
2. [python/pyproject.toml at apache-arrow-27.0.0](https://raw.githubusercontent.com/apache/arrow/apache-arrow-27.0.0/python/pyproject.toml), release dated 2026-12-21: `license = "Apache-2.0"` and `license-files`.
3. `gh api repos/apache/arrow/license --jq .license.spdx_id`, run 2026-12-27: Apache-2.0.
4. [PyPI JSON for pyarrow](https://pypi.org/pypi/pyarrow/json) (via WebFetch), read 2026-12-27: `info.version` 27.0.0.
5. [LICENSE.txt at apache-arrow-27.0.0](https://raw.githubusercontent.com/apache/arrow/apache-arrow-27.0.0/LICENSE.txt), release dated 2026-12-21: Apache 2.0 text, redistribution terms and third-party notices.
6. [NOTICE.txt at apache-arrow-27.0.0](https://raw.githubusercontent.com/apache/arrow/apache-arrow-27.0.0/NOTICE.txt), release dated 2026-12-21: third-party attributions.

## Verification

Checked on 2026-12-27 by research-verifier: 7 of 8 claims confirmed.

| Claim | Cited | Verdict | Resolution | Evidence |
|---|---|---|---|---|
| pyarrow is released under the Apache License 2.0 (`Apache-2.0`) | [1][2][3] | CONFIRMED | | PyPI: `"license_expression":"Apache-2.0"` (via WebFetch); pyproject.toml at tag: `license = "Apache-2.0"`; GitHub licence API: `Apache-2.0`. |
| The latest stable version on PyPI is 27.0.0, uploaded on 2026-12-21 | [4][1] | CONFIRMED | | `"version":"27.0.0"` (via WebFetch); source archive `upload_time_iso_8601` "2026-12-21T10:02:01.991917Z" (via WebFetch). |
| It ships `LICENSE.txt` and `NOTICE.txt`, which record third-party code under other terms, including BSD, MIT and Boost licences | [1][5][6] | CONFIRMED | | PyPI `"license_files":["LICENSE.txt","NOTICE.txt"]` (via WebFetch); LICENSE.txt includes "3-clause BSD", "licensed under MIT license", "Boost Software License - Version 1.0". |
| leaves the older `license` field empty, and lists `LICENSE.txt` and `NOTICE.txt` as licence files | [1][2][3] | CONFIRMED | | `"license":null` (via WebFetch); pyproject.toml `license-files` lists "LICENSE.txt", "NOTICE.txt". |
| from 09:57 UTC (first wheel listed) to 10:02 UTC (source archive); the files checked were not yanked | [1] | CONFIRMED | | First wheel "2026-12-21T09:57:24.377179Z", tar.gz "2026-12-21T10:02:01.991917Z", `yanked` false on all listed files (via WebFetch). |
| Chromium-derived code (Apache 2.0 or 3-clause BSD), NumPy and Go (BSD-style), Boost (Boost Software License 1.0) and Howard Hinnant's date library (MIT) | [5] | CONFIRMED | | LICENSE.txt: "Apache 2.0 License or the under the 3-clause BSD license"; "Go project, BSD 3-clause"; "Howard Hinnant's date library ... MIT license". |
| SFrame (BSD 3-clause), DyND (BSD 2-clause), LLVM (University of Illinois licence) and mman-win32 (MIT) | [6] | CONFIRMED | | NOTICE.txt: "SFrame project (BSD, 3-clause)", "DyND project (BSD 2-clause)", "University of Illinois Open Source", "Licensed under the MIT License". |
| Apache 2.0 requires passing on a copy of the licence; if you distribute a derivative work, it also requires the relevant `NOTICE` attributions | [5] | WRONG | corrected to the wording in this row, cited [5] | Section 4(d): "any Derivative Works that You distribute must include a readable copy of the attribution notices". 4(a) covers the Work too. |
