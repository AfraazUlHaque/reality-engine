# Papers

No paper has been written or submitted.

## Draft abstract

> We study whether uncertainty-guided experiment selection helps to recover the rules of a simulated ecology from
> limited, noisy observations. The simulator's laws of resource dynamics, metabolism and locomotion are hidden from
> a neural-symbolic discovery method that can only set up small experimental worlds and measure what happens. Active
> selection by ensemble disagreement is compared with random selection, paired by seed, on error under conditions
> outside the usual ranges, with the Gray–Scott equation as a positive control. Over six seeds, active selection
> ended with the lower error in 13 of 18 pairs on the three ecological laws (signed-rank p = 0.15), with the clearest
> gain on the resource law (6 of 6) and none on locomotion (3 of 6). It recovered the law in 10 of 18 runs against 8
> of 18 for random selection. The hybrid's advantage over plain symbolic regression was modest and depended on a
> term library matched to the kinds of term in the laws; the neural baseline never met the recovery threshold. The
> setting is a single simulator with low-dimensional laws and known variables, and the sample of seeds is small;
> conclusions are limited accordingly.

## Before this could be a manuscript

1. Verify every ◻ entry in [literature_review.md](../literature_review.md) and search properly for prior work on
   active equation discovery in agent-based or artificial-life systems.
2. Run more seeds: six per configuration is a pilot.
3. Decide what the contribution is. Combining known methods is not one; a careful empirical comparison might be.
