# Measure cost per verified task

A smaller tool response is useful evidence about that response. It cannot establish a reduction in account usage by itself.

## Run a fair comparison

1. Pick representative tasks and write down what must be correct before trying an optimisation. Include a missing fact, a failure and a case where the answer spans files.
2. Freeze the input files, model, effort settings, permissions and required checks. Record whether a run starts fresh or continues an existing session.
3. Run the current method and one alternative. Where possible repeat both, alternate the order and record cache conditions.
4. Count the entire task, including planning, tool results, failed attempts, corrections, delegated work and follow-up questions. Use provider totals when available. Avoid counting the same usage twice.
5. Check factual claims against the original sources. Compare tests, coverage, missed exceptions and unsupported claims. Reject a change that loses required evidence or skips verification.
6. Select a candidate on development tasks. Check it once on separate examples before changing defaults.

## Compare complete workflows

Keep instruction overhead, setup, failed attempts and retries in the comparison. Separate solve-rate attribution (largely model capability) from cost and reliability attribution (heavily driven by harness and loop design) so tuning targets the right layer. Neither local notes nor text-length counters measure provider subscription usage automatically.

## Scorecard

| Measurement | Current method | Candidate |
|---|---|---|
| Tasks attempted / verified | | |
| Consistent passes (3 of 3 repeats) | | |
| Required checks passed / total | | |
| Missed exceptions or unsupported claims | | |
| User follow-ups / model calls | | |
| Fresh input / cached input / output tokens | | |
| Tool and external compute charges | | |
| Total cost / verified tasks | | |
| Time to verified result | | |

Mark unavailable figures **unknown**. Do not assume `temperature=0` guarantees repeatable results—measure variance across repeat runs. If cached tokens are included in total input, subtract them before pricing fresh input. Use the provider's actual units and rates. If no task passes, report failure instead of dividing by zero.

## Example of an honest claim

Suppose four separate reports total 800 tokens and a combined report uses 500. Both account for all files and preserve every exception. The report text shrank by 37.5%. The effect on total session cost remains unknown until input, caching, generated work and retries are measured.

If only a local tokenizer is available, name the encoding and the exact text counted. Label the result as an estimate of text volume. Avoid presenting a hypothetical uncached replay as measured savings.
