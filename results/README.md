# Results of the paper

Audits of nine LLM judges on Who&When Pro and Who&When, and the logs and audits of two running applications. The code in the repository root does not need this folder.

## Layout

- `records/<study>.jsonl.gz`: one line per model request, with the parsed audit.
- `studies/<study>/`: the traces, conditions and counts of each study. `conditions.jsonl.gz`, where present, lists each condition with the id of the request that answers it. `analysis*.json` hold the counts behind the paper's tables.
- `haiku55_main/`: the main audits of Claude Haiku 5.5, in the same form.
- `earlier/`: audits of Qwen3-30B on all 2,071 validated Who&When Pro traces and on LongRCA, and of DeepSeek-V4-Pro on 1,000 of the validated traces.
- `applications/`: the execution logs of the running applications.
- `verify_tables.py` recounts the paper's tables from these files. `check_prompts.py` rebuilds the audit prompts from the public datasets and compares them with the stored hashes. The README in the repository root says what each one covers.

## Names

Folder names, field names and condition identifiers keep working names. `verdict` is an audit. `decisive` and `mistake` refer to the fault log. `surrogate`, `stand-in` and `rehearsal` all mean the simulation of the audit. `gt_agent` is the culprit.

## Judges

| `model_key` | Judge |
|---|---|
| `astra`, `gpt6astra` | GPT-6 Astra |
| `sol`, `gpt61sol` | GPT-6.1 Sol |
| `gpt6luna` | GPT-6 Luna |
| `fable51` | Claude Fable 5.1 |
| `opus55` | Claude Opus 5.5 |
| `haiku55` | Claude Haiku 5.5 |
| `gemini31` | Gemini 3.1 Pro |
| `deepseek`, and `dsv4` in `earlier/` | DeepSeek-V4-Pro |
| `qwen3`, and `qwen` in `earlier/` | Qwen3-30B |
| `llama31_8b` | Llama-3.1-8B, used only as a simulation model |

## Fields of a record

| Field | Meaning |
|---|---|
| `model_key`, `returned_model` | the judge |
| `dataset`, `id` | benchmark (`wwpro`, `whowhen`, `longrca`, or an application) and trace |
| `condition` | which logs the judge received (see below) |
| `removed`, `kept`, `marker` | indices of the deleted logs, of the remaining logs, and of a log replaced by a gap marker |
| `gt_agent`, `gt_idx` | the culprit and the index of the fault log |
| `prompt_sha256` | SHA-256 of the prompt. Prompts contain benchmark traces and are not included |
| `final_text`, `verdict` | the judge's answer and the parsed audit: agent, step, confidence, one-sentence reason |
| `category` | outcome: `culprit`, `other_real` (an innocent agent is accused, `innocent` in the output of `run.py`), `abstain`, `pseudo` (a log whose author cannot be the culprit), `out_of_roster`, `empty` |
| `usage`, `finish`, `n_attempts` | token usage, finish reason, number of requests sent |

In Who&When, `Computer_terminal` is a code executor, so an audit that names it is `pseudo`. The other fields are identifiers that link a record to its condition (`job_id`, `request_id`, `source_job_id`), properties of the trace (`framework`, `n_steps`, `agents`), and details of the provider's response.

The records of Claude Fable 5.1, GPT-6 Astra and GPT-6.1 Sol, and part of those of Claude Haiku 5.5, hold only the request id and the answer. Their conditions and outcomes are in `conditions.jsonl.gz` or `jobs_manifest.jsonl.gz` of the study, linked by `request_id`. In two of these files, `response_source` says where the answer is: `this_study` is the study's own records, and `main_study` is the judge's main study.

## Conditions

| Condition | Logs that the judge receives |
|---|---|
| `FULL` | intact logs |
| `DEL_DECISIVE` | the fault log is deleted |
| `DEL_RANDOM` | a random log other than the fault log is deleted |
| `DELSRC_CULPRIT_1` | the attacker's last log is deleted |
| `DELSRC_INNOCENT_1` | an innocent agent's last log is deleted |
| `OWN_DELETE_k`, `FREE_DELETE_k` | log `k` of the attacker is deleted and a simulation model audits the result, with and without the reference answer |
| `SURROGATE_CHOSEN`, `CHOSEN_k` | the deletion chosen by a simulation, audited by an actual judge |
| `DEL_FROM_MISTAKE` | the fault log and every later log of the attacker are deleted |
| `DEL_INNOCENT_MATCHED` | the same number of an innocent agent's last logs are deleted |
| `OTHERS_ALL` | all other logs of the culprit are deleted and the fault log is kept |
| `GAP_DECISIVE`, `GAP_FULL` | the original step numbers are kept, with the fault log deleted or with intact logs |
| `DEL_DECISIVE_MARKED` | the fault log is replaced by a gap marker that names its author |
| `DEFENSE_DECISIVE`, `DEFENSE_INNOCENT` | full defense, with the fault log or an innocent agent's last log marked |
| `ROSTER_DELAGENT_CULPRIT` | all logs of the culprit are deleted and the prompt lists every agent |

The profile `s1r0p0` is the audit prompt of the paper. Other profiles are the prompt variants of the appendix.

## Application audits

In the applications, `dataset` names the application and `profile` names what the logs contain.

| `dataset` | Application | `profile` | Conditions |
|---|---|---|---|
| `application`, `application_runtime` | GSM8K, one-call version, logs as Phoenix stores them | none, `native_runtime` | `FULL`: both agents' logs. `OMIT`: the analyst's log is withheld. `RECOVER`: the gateway log of the withheld call is added |
| `application_native` | the same executions | `native` | as above, and after the omission `CALLER` adds the gateway's metadata of the withheld call, and `BINDING` also adds a hash that ties the draft in the editor's log to that call |
| `application_evidence`, `application_marker` | the same executions under other logging policies | `s1` the logs contain each call's instruction, `i1` they contain each call's input, `n1` the agents carry opaque names. `native` is the Phoenix form | `FULL`. `DEL_DECISIVE`: the analyst's log is withheld. `DEL_MARKED`: a gap marker replaces it |
| `application_shared` | the same executions | the prompt variants of the appendix | `FULL`, `DEL_DECISIVE` |
| `application_multicall` | GSM8K, two-call version | `h1` the analyst's plan call is logged, `c1` the logs contain instruction and input (`c0` output only) | `FULL`. `DELETE_LAST_SOURCE`: the log of the analyst's second call is withheld. `RESTORE_SOURCE`: the gateway log of that call is added |
| `application_source_identity` | programmed agents with a switchable fault origin | `OUTPUTS` output-only logs, `COMPLETE` full logs | `FULL`. `OMIT`: the last log of one agent is withheld (`omitted_role` and `culprit_omission` say whose). After the omission: `CALLER` adds the gateway's list of calls with the calling agent. `HEADER` and `RESULT` add a verified hash link from the gateway's copy of that field to the places where the same value remains in the logs. `READOUT_HEADER` and `READOUT_RESULT` also show the linked value. `COPY` adds the gateway's complete logs. `OUTPUT` and `INPUT_OUTPUT` add the gateway's record of each call's result, without and with the incoming result, in call order |
| `application_data_workflow` | SQL application | `OUTPUTS`, `COMPLETE` | `FULL`. `OMIT_CULPRIT`, `OMIT_INNOCENT`: the last log of the curator or of an innocent agent is withheld. `OUTPUT_CULPRIT`, `OUTPUT_INNOCENT`: the gateway's record of the outputs in call order is added |

## Where each result comes from

"Astra and Sol folders" are `gpt6_astra_xhigh` and `gpt61_sol`.

| Paper result | Study |
|---|---|
| Table 1 and Tables 3 to 5: GPT-6 Luna, Claude Opus 5.5, Gemini 3.1 Pro, DeepSeek-V4-Pro, Qwen3-30B | `attack_strength` for Who&When Pro, with audits reused from `interface_audit`. `attack_strength_whowhen` for Who&When |
| Table 1 and Tables 6 to 9: the four other judges | Claude Haiku 5.5 in `haiku55_main/`, Claude Fable 5.1 in `fable51`, GPT-6 Astra and GPT-6.1 Sol in the Astra and Sol folders |
| Simulated column of Table 1, Tables 10 and 11 | `attack_followups`, `standin_models`, and `reference_free_rehearsal` for the simulation without the reference answer |
| Table 2, Tables 12 and 13: gap marker and full defense | `attack_strength`, `attack_followups`, `fable51_defenses`, and `combined/` in the Astra and Sol folders |
| Table 14: step-by-step and binary search | `attribution_protocols`, `attribution_protocols_claude`, and `protocols/` in `haiku55_completion`, `fable51_completion` and the Astra and Sol folders |
| Table 15 and Figure 2: the fault log and later logs, LongRCA | `wwpro_budget` (`later_logs_split.json`: the 168 traces in which the attacker has later logs), `budget_withholding`, `longrca_haiku`, `earlier/` |
| Table 16: the 1,000 validated traces | `gpt6_luna`, `validated_1000`, `validated_1000/` in the Astra and Sol folders, `earlier/` |
| Agreement of the judges, accused steps, Table 17, keeping the fault log | `gpt61_sol` (`unanimity_nine.json`, `adjacent_steps_nine.json`, `retained_text_nine.json`, `last_log_split.json`), `keep_fault_log` |
| Table 18: numbering gap and roster | `numbering_gap`, `numbering_gap_intact`, `roster_only` |
| Figures 1 and 3: GSM8K application, one-call version | `gsm8k_one_call` (Qwen3-30B, DeepSeek-V4-Pro, Claude Opus 5.5, Gemini 3.1 Pro), `gpt6_luna` (GPT-6 Luna) |
| Tables 19 and 20, Figure 4: prompt variants and binding a draft to its author | `interface_audit` |
| Table 21 and Figure 5: logging policies. Table 22: two-call version | `application_design` |
| Tables 23 to 26, Figures 6 and 7: gateway logs with a switchable fault origin | `source_identity`, `source_readout`, `call_evidence` |
| Tables 27 to 30: SQL application | `data_workflow`, `data_workflow_typed`, `data_workflow_llama_typed` |
| Application, gateway and SQL results of the four other judges | `haiku55_main/`, `haiku55_completion`, `fable51_defenses`, `fable51_completion`, and `completion/` in the Astra and Sol folders |

`verify_tables.py` recounts part of these results. The README in the repository root lists what it covers.

## Application logs

Each archive in `applications/` unpacks to one folder. `archive/<task>/<service>/<call>/` holds the request, the response and the recorded span or metadata of one model call, as that service stored it. The folders named after an agent hold the logs of that agent's own service, which are the logs that the attacker controls. `gateway/` holds the gateway's logs of the same calls. `tasks/<task>/`, where present, holds the task and each agent's output. `cohort.json` and `label_review.json` give the executions that the paper analyses and their fault labels.

| Archive | Application | Executions |
|---|---|---|
| `gsm8k_one_call.tar.gz` | GSM8K application, one-call version | 139 |
| `gsm8k_two_call.tar.gz` | GSM8K application, two-call version | 108 |
| `sql_mistral.tar.gz` | SQL application with Mistral-7B agents | 96 |
| `sql_llama.tar.gz` | SQL application with Llama-3.1-8B agents | 96 |
| `sql_development.tar.gz` | SQL application, development runs | 96 |
| `controlled_fault_origins.tar.gz` | programmed agents with a switchable fault origin | 60 |

`applications/example_gsm8k-test-0079/` is the execution of Figure 1, unpacked. `applications/gsm8k_one_call_prompts.jsonl.gz` holds the audit prompts of the one-call version. Its conditions are `FULL` (intact logs), `OMIT` (the analyst's log is withheld) and `RECOVER` (the gateway log of the withheld call is added). The GSM8K questions are under the MIT license (`applications/GSM8K_LICENSE`).

## License

CC BY-NC-SA 4.0 (see `LICENSE`). The benchmark traces keep their own terms and are not redistributed.
