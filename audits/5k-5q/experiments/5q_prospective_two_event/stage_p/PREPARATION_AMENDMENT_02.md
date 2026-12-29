# PREPARATION AMENDMENT 02

## Scope and status

This amendment creates the v3 derived preparation directory. The v1 and v2 prospective preparation directories remain unchanged as audit evidence.

- Stage P executed: **no**
- Exact-score evaluations: **0**
- Targets generated: **0**
- Result files generated: **0**
- Approval artifact present or created: **no**
- Candidate change: **none**
- Candidate-order change: **none**
- Step-size change: **none** (`h=0.25`, `h/2=0.125`)
- Evaluation-order or cap change: **none**
- Scientific analysis-rule change: **none**
- README change: **none**

The fixed candidates remain `1:120:35923` (4e) and `1:120:35961` (4mu), in that order. The v2 runtime-isolation correction remains valid and is retained.

## Reason for amendment

The v2 static runtime-import and forbidden-reference audit files were not themselves SHA-sealed by both the Stage P contract and input manifest. This amendment adds content validation and SHA verification of those two evidence files to preflight, adds them to the input and post-execution artifact manifests, and makes no scientific or numerical change.

## v2 provenance

- v2 runner SHA-256: `FFC109FB488294855210248D6BDD98C9895A2FEE28D0A900C2106E94ABFED3C8`
- v2 kernel SHA-256: `857B32BC743A8638692FB01690C33B86C0B52A8D95FBC58172C7EE934B1C2005`
- v2 contract SHA-256: `484E40B266E05E5C697C172BA1F8863DC7B9E5015EDF47FB6814ADBE171722C8`
- v2 input manifest SHA-256: `860A654C94CE0B14BA18E2DBF3FE52D21233A987660FEF6BB413A2D0EB88E134`

Both `PREPARATION_AMENDMENT_01.md` and this amendment are sealed as distinct input-manifest roles in v3. No file in v1 or v2 is modified by this amendment.
