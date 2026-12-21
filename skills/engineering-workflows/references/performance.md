# Measure the actual bottleneck

Choose the outcome the user feels, such as time to first usable result, slow interaction latency, peak memory or total build time. Record the hardware, workload, power mode and cache state. Separate cold starts and repeat runs. Avoid stress tests on a live low-memory machine.

Use lightweight counters before traces. Identify whether the delay is computation, queueing, reads, writes, swapping or a remote wait. Correlate timestamps across the boundary. A busy process can be waiting on another process. Event-triggered samples cannot estimate the percentage of all time frozen.

Compare the same work under the same conditions. Before expensive batch, API or GPU runs, validate correctness and quality on one cheap unit (1 row, 1 sample or 1 frame) first, and cache stages by content hash (`SHA-256` of inputs, code and config) so single-variable retries skip unchanged steps. Change one factor, alternate order where practical, repeat and report the range or median with sample count. Include startup cost, correctness and resource regressions. If results are noisy or inconclusive, keep the baseline. Never extrapolate a helper microbenchmark to whole-system speed.

Use the normal project environment for timing. For long agent sessions, keep static instructions and tool schemas at the start of the prompt, push timestamps and volatile inputs to the end, and exclude volatile tool outputs from cached prefix blocks. For added telemetry, define the precise question, collect the smallest useful signal, cap retention and redact identifiers. Verify that diagnostics themselves do not dominate disk or CPU. Remove only instrumentation created for the experiment when appropriate.
