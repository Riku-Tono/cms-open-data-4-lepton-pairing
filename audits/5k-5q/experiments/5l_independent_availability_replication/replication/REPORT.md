# Independent-file replication of kind-2 / error-0 availability

## Scope

- Raw events processed: 1000 from the pre-fixed second AODSIM file.
- Input file: 02A8CA7F-52D9-E211-9260-1CC1DE1D1F80.root (same CERN Open Data H-to-ZZ dataset, different file).
- Same-flavour eligible events: 121 (4e 62, 4mu 59).
- No selected EventID overlaps with the original fixed 101.

## Result

- Original electron rate: 10/168 = 5.9524%; Wilson 95% [3.2650%, 10.6091%].
- Independent electron rate: 6/248 = 2.4194%; Wilson 95% [1.1134%, 5.1768%].
- Original affected-4e-event rate: 10/42 = 23.8095%; Wilson 95% [13.4810%, 38.5275%].
- Independent affected-4e-event rate: 6/62 = 9.6774%; Wilson 95% [4.5112%, 19.5488%].
- Independent kind=2 with nonzero candidate-P4 error: 0 electrons.
- Independent kind=2 with ecalDrivenSeed=true: 0 electrons.

## Comparison and limitations

- The two-sided Fisher exact tests gave p=0.073965 per electron and p=0.0582609 per event. Failure to reject equality does not establish equal rates.
- A different file from the same H→ZZ signal simulation tests replication on separate events.
- Generalization to other processes, detector conditions or real data remains untested.
- We report both rates because electrons cluster within 4e events.
