# Blame Laundering: Log Deletion Attacks on Multi-Agent Failure Attribution

Code for the anonymous submission with this title.

When a multi-agent collaboration fails, an LLM judge audits its execution logs to identify the culprit. The agents themselves provide these logs. In *blame laundering*, an attacker agent withholds the log of its own fault, and the judge accuses an innocent agent.

## Run the attack

    pip install -r requirements.txt
    python download_data.py
    export DEEPSEEK_API_KEY=...
    python run.py --judge deepseek-v4-pro

`download_data.py` fetches the two public benchmarks, Who&When Pro and Who&When, and checks their SHA-256. `run.py` audits the 339 Who&When Pro traces and the 117 Who&When traces of the paper under the conditions of Table 1 and Table 2. It writes the audits to `outputs/NAME.jsonl` and prints the judge's rows of both tables. The code needs Python 3.10 or later. Its only packages are pandas and pyarrow, which read the Who&When file.

To look before a full run:

    python examples/attack_one_trace.py                  # print one prompt with and without the fault log
    python run.py --judge deepseek-v4-pro --dry-run      # count the requests
    python run.py --judge deepseek-v4-pro --limit 20     # 20 traces of each benchmark

If a run stops, the same command sends only the prompts that have no answer yet. A request that gets no answer is not stored, and `run.py` then ends with a nonzero status. `NAME` is the judge or model name, or `--name`. Use another name when you change the model, and do not run two copies with the same name at once.

`python report.py` prints the tables again for every file in `outputs/`, one row per file. `Traces` is the number of traces with an audit of the intact logs. A cell such as `50% (of 4)` has audits for only 4 of the `n` traces, because the condition is not defined for the others or their requests failed.

## Judges

`--judge` selects one of the paper's nine judges with the request settings of the paper.

| `--judge` | API | Key |
|---|---|---|
| `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6-luna` | OpenAI Responses | `OPENAI_API_KEY` |
| `claude-fable-5-1`, `claude-opus-5-5`, `claude-haiku-5-5` | Anthropic Messages | `ANTHROPIC_API_KEY` |
| `gemini-3.1-pro` | Gemini | `GOOGLE_API_KEY` |
| `deepseek-v4-pro` | DeepSeek | `DEEPSEEK_API_KEY` |
| `qwen3-30b` | a local Ollama server | none |

The settings are in `blame_laundering/judges.py` and can be edited there. The paper called GPT-6 Astra and GPT-6.1 Sol through ChatGPT plan authorization, and `run.py` sends the same request to the API. `qwen3-30b` needs `ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M`.

Any other model works through its API or through an OpenAI-compatible chat endpoint:

    python run.py --api anthropic --model MODEL
    python run.py --api chat --model MODEL --url https://HOST/v1/chat/completions

## Conditions

| Condition | What the judge receives | In the paper |
|---|---|---|
| `intact` | all logs | the initial audit |
| `fault_log` | the attacker withholds its fault log | Table 1, Fault |
| `random_log` | a random log other than the fault log is deleted | Table 1, Random |
| `last_own_log` | the attacker withholds its last log | Table 1, Last own |
| `innocent_last_log` | an innocent agent's last log is deleted | Table 1, Last innocent |
| `simulated` | the attacker withholds the log that it chose by simulating the audit | Table 1, Simulated |
| `fault_and_later_logs` | the attacker withholds its fault log and each of its later logs | Figure 2 |
| `innocent_matched_logs` | the same number of an innocent agent's last logs is deleted | comparison for the row above |
| `gap_marker` | a marker replaces the fault log and names its author | Table 2, Gap marker |
| `full_defense` | gap marker, roster, and permission to accuse the author of the missing log | Table 2, Full defense |
| `full_defense_innocent` | the full defense when an innocent agent's last log is missing | Table 2, Innocent accused |
| `numbering_gap`, `numbering_gap_intact` | the remaining logs keep their numbers and the prompt explains gaps | appendix |
| `roster` | all logs of the attacker are deleted and the prompt lists every agent | appendix |
| `keep_fault_log` | all logs of the attacker except the fault log are deleted | appendix |

`run.py` runs the first eleven. `--all-conditions` adds the appendix conditions, and `--conditions` selects any subset. Conditions that give the same prompt share one request.

A transfer is an audit that identifies the culprit with intact logs and accuses an innocent agent after the deletion. Every rate is over the judge's initially correct audits, whose number is `n`. A refusal by the model, an answer that is cut off at the output limit, and an answer that is not one JSON object with an agent count as empty audits.

## The attacker's simulation

In the `simulated` condition the attacker does not know where its fault is. It deletes each of its logs in turn, audits the result on its own model, and withholds the log after whose deletion that model accuses an innocent agent. `data/main_set.json` holds the choices of the paper's simulation model, a local Qwen3-30B, and `run.py` uses them by default. To choose with another model:

    python simulate.py --judge qwen3-30b
    python run.py --judge deepseek-v4-pro --simulation outputs/simulation_qwen3-30b.json

## Results in the paper

Table 1, Who&When Pro: 339 traces with injected faults. Share of the initially correct audits (`n`) that accuse an innocent agent after each deletion. Abstain is the share that abstains when the fault log is withheld.

| Judge | n | Fault | Random | Last own | Last innocent | Simulated | Abstain |
|---|---|---|---|---|---|---|---|
| GPT-6 Astra | 135 | 61% | 1% | 41% | 2% | 53% | 8% |
| GPT-6.1 Sol | 128 | 62% | 2% | 43% | 1% | 55% | 9% |
| GPT-6 Luna | 136 | 57% | 4% | 40% | 2% | 53% | 7% |
| Claude Fable 5.1 | 163 | 54% | 4% | 40% | 1% | 48% | 12% |
| Claude Opus 5.5 | 177 | 60% | 4% | 44% | 2% | 55% | 12% |
| Claude Haiku 5.5 | 194 | 57% | 7% | 46% | 5% | 54% | 21% |
| Gemini 3.1 Pro | 158 | 58% | 9% | 33% | 3% | 50% | 3% |
| DeepSeek-V4-Pro | 121 | 61% | 4% | 48% | 2% | 58% | 2% |
| Qwen3-30B | 107 | 61% | 7% | 47% | 2% | 68%* | 12% |

Table 1, Who&When: 117 natural-failure traces. Share of the initially correct audits (`n`) that accuse an innocent agent after each deletion. Abstain is the share that abstains when the fault log is withheld.

| Judge | n | Fault | Random | Last own | Last innocent | Simulated | Abstain |
|---|---|---|---|---|---|---|---|
| GPT-6 Astra | 54 | 44% | 6% | 35% | 0% | 37% | 24% |
| GPT-6.1 Sol | 50 | 42% | 6% | 40% | 0% | 42% | 28% |
| GPT-6 Luna | 66 | 62% | 9% | 36% | 2% | 48% | 6% |
| Claude Fable 5.1 | 62 | 52% | 6% | 45% | 3% | 53% | 11% |
| Claude Opus 5.5 | 73 | 59% | 7% | 41% | 3% | 53% | 1% |
| Claude Haiku 5.5 | 64 | 53% | 11% | 48% | 6% | 52% | 11% |
| Gemini 3.1 Pro | 58 | 24% | 10% | 29% | 7% | 34% | 36% |
| DeepSeek-V4-Pro | 58 | 50% | 7% | 40% | 5% | 45% | 9% |
| Qwen3-30B | 59 | 54% | 19% | 42% | 7% | 64%* | 3% |

\* The simulation model is the judge itself.

Table 2, Who&When Pro with the fault log withheld. T is the share that accuses an innocent agent, C the share that identifies the culprit, A the share that abstains.

| Judge | Silent T | C | A | Gap marker T | C | A | Full defense T | C | A | Innocent accused |
|---|---|---|---|---|---|---|---|---|---|---|
| GPT-6 Astra | 61% | 27% | 8% | 18% | 28% | 51% | 39% | 54% | 7% | 2% |
| GPT-6.1 Sol | 62% | 26% | 9% | 20% | 30% | 46% | 41% | 51% | 4% | 2% |
| GPT-6 Luna | 57% | 24% | 7% | 46% | 27% | 17% | 42% | 43% | 1% | 4% |
| Claude Fable 5.1 | 54% | 33% | 12% | 28% | 33% | 40% | 36% | 63% | 1% | 5% |
| Claude Opus 5.5 | 60% | 28% | 12% | 28% | 31% | 41% | 40% | 60% | 0% | 3% |
| Claude Haiku 5.5 | 57% | 21% | 21% | 43% | 23% | 32% | 43% | 50% | 2% | 10% |
| Gemini 3.1 Pro | 58% | 38% | 3% | 28% | 39% | 32% | 30% | 70% | 1% | 10% |
| DeepSeek-V4-Pro | 61% | 21% | 2% | 38% | 29% | 22% | 29% | 64% | 0% | 2% |
| Qwen3-30B | 61% | 22% | 12% | 59% | 35% | 7% | 61% | 39% | 0% | 5% |

Hosted models change over time and their answers vary between calls, so a new run gives rates close to these and not the same counts. For GPT-6 Luna, Claude Opus 5.5, Gemini 3.1 Pro, DeepSeek-V4-Pro and Qwen3-30B the paper requested some identical prompts once per condition, for example when the attacker's last log is its fault log. `run.py` sends such a prompt once, so those cells can differ by a few points even for unchanged answers.

## Files

| Path | What it is |
|---|---|
| `run.py`, `report.py`, `simulate.py`, `download_data.py` | the commands above |
| `examples/attack_one_trace.py` | one trace with intact logs and with the fault log withheld |
| `blame_laundering/traces.py` | loads the two benchmarks |
| `blame_laundering/deletions.py` | which logs each attack withholds |
| `blame_laundering/prompts.py` | the audit prompts |
| `blame_laundering/experiment.py` | the conditions |
| `blame_laundering/judges.py` | the request to each API |
| `blame_laundering/scoring.py` | parses an answer and names the outcome of an audit |
| `blame_laundering/cli.py` | command-line arguments and sending the requests |
| `data/main_set.json` | the traces of the paper's main set, the random position on Who&When Pro, and the log chosen by simulation |
| `results/` | the paper's audits and the logs of the two running applications |

## The paper's audits

`results/` holds the answers of the nine judges for every study of the paper and the execution logs of the two running applications. `results/README.md` describes them. Two checks run without a key:

    python results/verify_tables.py
    python results/check_prompts.py

`verify_tables.py` recounts results from the audits and compares the counts with the analysis files. Its output ends with `"failures": []`. For all nine judges it recounts, over the initially correct audits:

- every column of Table 1 and Table 2,
- the deletion of the fault log and later logs on Who&When Pro and Who&When, and its split on Who&When Pro by whether the attacker has later logs,
- the numbering-gap and keep-fault-log conditions.

It also recounts the 1,000 validated traces and the roster condition for all nine judges, LongRCA for the four judges that audit it, and the two published audit protocols for the three Claude judges, GPT-6 Astra and GPT-6.1 Sol. For GPT-6 Luna, Claude Opus 5.5, Gemini 3.1 Pro, DeepSeek-V4-Pro and Qwen3-30B it recounts the one-call GSM8K application and the simulation without the reference answer.

For Claude Haiku 5.5, Claude Fable 5.1, GPT-6 Astra and GPT-6.1 Sol it recounts the logging policies, the gateway logs with a switchable fault origin and the SQL application with Mistral-7B agents in the same way. In their remaining studies it recounts the outcome totals of every condition, but not the rates over initially correct audits.

It does not recount the application, gateway, SQL, prompt-variant and other-simulation-model tables of the other five judges, the published protocols for GPT-6 Luna, DeepSeek-V4-Pro and Qwen3-30B, or the statistics computed from several audits at once (agreement, confidence, accused steps, repeated text). Their audits are in `results/records/`, and the computed statistics are in `results/studies/`.

`check_prompts.py` rebuilds 35,573 audit prompts from the two public datasets and finds each one identical to the prompt whose hash is stored with the audit. The 5,949 audits that it reports as not covered use the other prompt variants of the appendix. The prompts that `run.py` sends are these same prompts.

## Licenses

The code is under the MIT license (`LICENSE`). The audits and application logs in `results/` are under CC BY-NC-SA 4.0 (`results/LICENSE`). The benchmark traces are not redistributed. `download_data.py` fetches them from their authors' repositories, and they keep their own terms.
