# Independent synthetic test oracles

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

These fixtures contain no historical events. Expected values are stated independently of the implementation and test scientific behavior only on the specified inputs.

| Fixture | Expected result and derivation |
|---|---|
| Raw lines at `(23,56)` and `(29,66)`, with a malformed line between | Two retained records because all rectangle edges are inclusive; physical line 3 is quarantined. An altered report slot fails sidecar reconciliation. |
| Two equal `ISC/mb=4.0` slots with ISC origin | Both survive the proxy and type filter; largest values tie, so slot 1 wins and the tie review reason is present. |
| ISC mb versus direct GCMT MW | The direct-Mw pool takes precedence. For NEIC Mww versus Mwc, Mww wins within that agency's documented methods. |
| Fallback `mb` versus `Ms` or `mB` | Exact lowercase `mb` has priority. `mB` is not treated as lowercase `mb`. GCMT and HRVD have equal agency rank; the larger value wins. An exact origin-author match precedes agency ranking and can trigger a proxy-change review reason. |
| `[4.0, 4.1, 4.1, 4.2]` | Incremental bins `[1,2,1]`, cumulative `[4,3,1]`; MAXC 4.1 and adjusted 4.3. At Mc 4.0 the mean is 4.1, so `b=10 log10(2)` and `a=log10(4)+40 log10(2)`. Predicted cumulative counts `[4,2,1]` give GFT `100(1−1/8)=87.5%`. At Mc 4.1, predicted `[3,0.75]` versus observed `[3,1]` gives `93.75%`: first 90% crossing 4.1 and no 95% crossing. |
| Two magnitudes `[4.1,4.1]` at Mc 4.0 | Every resample has the same mean; both bootstrap endpoints are `10 log10(2)` and sample standard deviation is zero. This does not test nonconstant bootstrap quantiles. |
| Eight 4.0, four 4.1, two 4.2 and one 4.3 | At Mc 4.0 the mean excess is `11/150`; the predicted cumulative counts are `15(11/26)^j`, against `[15,7,3,1]`. The resulting GFT exceeds 95%, so both first crossings are 4.0. |
| Depths 10.001 fixed and 10.129 with blank DEPFIX | Primary median 10.065 rounds to 10.06 under Python rounding; Type-7 quartiles 10.033 and 10.097 round to 10.03 and 10.10. Sensitivity excludes only the first, giving median 10.13. |
| P events in January, March (`se`) and April; P−SE events January and April | Common interval spans the first January event to the April event; monthly P counts are `[1,0,1,1]` and P−SE `[1,0,0,1]`. |
| One selected and one unselected ISC mb in two retained synthetic events | Availability 2, selected 1, not selected 1; changing historical annual total from 2 to 3 must fail reconciliation. |
| Output path `allowed/../escape`, symlink escape, existing run, failed JSON serialization | Reject escapes/existing runs. Serialization failure creates no published run and records a separate failure marker when possible. |

Additional cases cover malformed headers, duplicate destination protection, bad hashes, absent dependencies, event exclusion, nonfinite magnitudes and deterministic bootstrap. The fixture suite does not cover every historical selection branch, full W33 joins or nonconstant bootstrap intervals; those are unresolved test gaps.
